from __future__ import annotations

import secrets
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_client_ip,
    hash_password,
    hash_token,
    rate_limiter,
    verify_password,
)
from app.core.time import ensure_utc, utcnow
from app.db.models import Creator, PasswordResetToken, RefreshToken, User
from app.db.session import get_db
from app.schemas.auth import (
    AuthConfigOut,
    AuthTokensResponse,
    AuthUserOut,
    ForgotPasswordRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
)
from app.services.notifier import get_notifier
from app.services.seed import ensure_demo_workspace

router = APIRouter(prefix="/auth", tags=["auth"])


def _issue_tokens(db: Session, user: User) -> AuthTokensResponse:
    access_token = create_access_token(user.id, user.email)
    refresh_token, expires_at = create_refresh_token(user.id)

    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_token(refresh_token),
            expires_at=expires_at,
            revoked=False,
        )
    )
    db.commit()

    creator = db.query(Creator).filter(Creator.user_id == user.id).first()
    onboarded = bool(creator and creator.onboarded_at is not None)

    return AuthTokensResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=AuthUserOut(id=user.id, email=user.email, created_at=user.created_at),
        onboarded=onboarded,
    )


@router.get("/config", response_model=AuthConfigOut)
def get_auth_config():
    settings = get_settings()
    return AuthConfigOut(demo_enabled=settings.app_env.lower() != "production")


@router.post("/register", response_model=AuthTokensResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    rate_limiter.check(f"auth:{get_client_ip(request)}")
    email = payload.email.lower().strip()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email is already registered")

    user = User(email=email, password_hash=hash_password(payload.password))
    db.add(user)
    db.flush()

    creator = Creator(
        user_id=user.id,
        display_name=payload.display_name.strip() or email.split("@")[0],
        platforms=["youtube", "tiktok", "x"],
        languages=["English"],
    )
    db.add(creator)
    db.commit()
    db.refresh(user)
    return _issue_tokens(db, user)


@router.post("/login", response_model=AuthTokensResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    rate_limiter.check(f"auth:{get_client_ip(request)}")
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    return _issue_tokens(db, user)


@router.post("/demo", response_model=AuthTokensResponse)
def demo_login(db: Session = Depends(get_db)):
    settings = get_settings()
    if settings.app_env.lower() == "production":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Demo workspace is disabled in production.",
        )
    user = ensure_demo_workspace(db)
    return _issue_tokens(db, user)


@router.post("/refresh", response_model=AuthTokensResponse)
def refresh_tokens(payload: RefreshRequest, db: Session = Depends(get_db)):
    decoded = decode_token(payload.refresh_token, expected_type="refresh")
    tok_hash = hash_token(payload.refresh_token)
    rt = db.query(RefreshToken).filter(RefreshToken.token_hash == tok_hash).first()

    if not rt or rt.revoked:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token has been revoked")

    exp = ensure_utc(rt.expires_at)
    if exp and exp < utcnow():
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token expired")

    # Rotate refresh token
    rt.revoked = True
    user = db.get(User, int(decoded["sub"]))
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return _issue_tokens(db, user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(payload: RefreshRequest, db: Session = Depends(get_db)):
    tok_hash = hash_token(payload.refresh_token)
    rt = db.query(RefreshToken).filter(RefreshToken.token_hash == tok_hash).first()
    if rt:
        rt.revoked = True
        db.commit()
    return None


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, request: Request, db: Session = Depends(get_db)):
    rate_limiter.check(f"reset:{get_client_ip(request)}", limit=15)
    email = payload.email.lower().strip()
    user = db.query(User).filter(User.email == email).first()
    if user:
        settings = get_settings()
        raw_token = secrets.token_urlsafe(32)
        db.query(PasswordResetToken).filter(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.used.is_(False),
        ).update({PasswordResetToken.used: True})
        db.add(
            PasswordResetToken(
                user_id=user.id,
                token_hash=hash_token(raw_token),
                expires_at=utcnow() + timedelta(minutes=30),
                used=False,
            )
        )
        db.commit()

        reset_url = f"{settings.app_url.rstrip('/')}/reset-password?token={raw_token}"
        get_notifier().send_email(
            email,
            "Creator Trend Agent — Reset Your Password",
            (
                "We received a password reset request for your Creator Agent account.\n\n"
                f"Reset your password using this link (valid for 30 minutes):\n{reset_url}\n\n"
                "If you did not request this, you can safely ignore this email."
            ),
        )
    return {"message": "If an account exists for that email, a reset link has been dispatched."}


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)):
    rate_limiter.check(f"reset_confirm:{get_client_ip(request)}", limit=20)
    tok_hash = hash_token(payload.token)
    row = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == tok_hash).first()
    if not row or row.used:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or already used reset token")

    exp = ensure_utc(row.expires_at)
    if not exp or exp < utcnow():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Reset token has expired")

    user = db.get(User, row.user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    user.password_hash = hash_password(payload.new_password)
    row.used = True
    db.query(RefreshToken).filter(
        RefreshToken.user_id == user.id,
        RefreshToken.revoked.is_(False),
    ).update({RefreshToken.revoked: True})
    db.commit()
    return {"message": "Password updated successfully. You can now log in."}
