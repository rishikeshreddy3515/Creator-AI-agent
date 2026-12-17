from __future__ import annotations

import os
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

# Configure isolated test environment BEFORE importing app (overrides local .env safely)
TEST_DB_PATH = Path(__file__).parent / "test_creator_agent.db"
if TEST_DB_PATH.exists():
    TEST_DB_PATH.unlink()

os.environ["APP_ENV"] = "test"
os.environ["DATABASE_URL"] = f"sqlite+pysqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["REDIS_URL"] = ""
os.environ["SEED_DEMO_ON_STARTUP"] = "false"
os.environ["LLM_PROVIDER"] = "local"
os.environ["JEV_PROVIDER"] = "local"
os.environ["NOTIFIER_PROVIDER"] = "log"
os.environ["YOUTUBE_API_KEY"] = ""
os.environ["X_BEARER_TOKEN"] = ""

from app.core.config import get_settings  # noqa: E402
from app.db.models import Creator, DealReminder  # noqa: E402
from app.db.session import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.collectors import YouTubeCollector  # noqa: E402
from app.services.deals_service import process_due_reminders  # noqa: E402
from app.services.jev_engine import JevRulesMissingError, parse_and_validate_rules  # noqa: E402

get_settings.cache_clear()


@pytest.fixture(scope="module")
def client():
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


def test_health_and_metrics(client: TestClient):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    m = client.get("/metrics")
    assert m.status_code == 200
    assert "creator_agent_http_requests_total" in m.text


def test_register_onboard_and_6day_filter(client: TestClient):
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": "alex@creatorstudio.dev", "password": "StrongPassword123", "display_name": "Alex"},
    )
    assert reg.status_code == 201
    tokens = reg.json()
    assert tokens["onboarded"] is False

    # Refresh token rotation works and old refresh token is revoked
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert ref.status_code == 200
    new_tokens = ref.json()
    headers = {"Authorization": f"Bearer {new_tokens['access_token']}"}

    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert replay.status_code == 401

    # Persona onboarding questions + submit
    qs = client.get("/api/v1/persona/questions/next", headers=headers)
    assert qs.status_code == 200
    assert qs.json()["total_count"] == 7

    sub = client.post(
        "/api/v1/persona/answers",
        headers=headers,
        json={
            "confirm": True,
            "answers": [
                {"question_key": "niche", "answer_text": "Tech & AI Workflows"},
                {"question_key": "audience", "answer_text": "Indie creators and engineers"},
                {"question_key": "tone", "answer_text": "Practical and punchy"},
                {"question_key": "goal", "answer_text": "fame"},
                {"question_key": "platforms", "answer_text": "youtube, tiktok, x"},
                {"question_key": "languages", "answer_text": "English"},
                {"question_key": "topics_to_avoid", "answer_text": "crypto pumps"},
            ],
        },
    )
    assert sub.status_code == 200
    assert sub.json()["generated_topics_count"] > 0

    # Strict 6-day freshness filter check on Trends
    trends = client.get("/api/v1/trends?days=6", headers=headers)
    assert trends.status_code == 200
    items = trends.json()
    assert len(items) > 0
    for it in items:
        assert it["age_days"] <= 6.05
        assert "Should Be Dropped" not in it["title"]
        assert "Must be excluded" not in it["title"]

    # Top 10 & full ranked list (descending, no hard cutoff)
    top10 = client.get("/api/v1/topics/top?limit=10", headers=headers)
    assert top10.status_code == 200
    top_items = top10.json()["items"]
    assert 1 <= len(top_items) <= 10
    scores = [t["score"]["total"] for t in top_items]
    assert scores == sorted(scores, reverse=True)
    assert any(t["is_final_pick"] for t in top_items)
    assert sum(1 for t in top_items if t["is_jev_top5"]) == min(5, len(top_items))

    # Create idea from a 6-day viral trend (uses beginner shooting script)
    first_trend_id = items[0]["id"]
    spin = client.post(
        f"/api/v1/trends/{first_trend_id}/idea",
        headers=headers,
        json={"format": "Short", "custom_note": "Keep steps super simple for beginners"},
    )
    assert spin.status_code == 201
    spin_data = spin.json()
    assert len(spin_data["outline"]) >= 4
    assert "Say:" in spin_data["outline"][0]

    # Token usage logged
    tok = client.get("/api/v1/tokens/usage", headers=headers)
    assert tok.status_code == 200
    assert tok.json()["creator_tokens_today"] > 0


def test_jev_rules_validation_and_feedback_loop(client: TestClient):
    with pytest.raises(JevRulesMissingError):
        parse_and_validate_rules("version: 1\nhard_filters: []")

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "alex@creatorstudio.dev", "password": "StrongPassword123"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Accept a topic and log high performance feedback
    topics = client.get("/api/v1/topics?page_size=20", headers=headers).json()["items"]
    target = topics[2]
    acc = client.post(f"/api/v1/topics/{target['id']}/accept", headers=headers)
    assert acc.status_code == 200
    assert acc.json()["status"] == "accepted"

    fb = client.post(
        f"/api/v1/drafts/{target['id']}/feedback",
        headers=headers,
        json={
            "posted_url": "https://youtube.com/watch?v=test123",
            "views": 250000,
            "likes": 18000,
            "comments": 950,
            "shares": 3200,
            "watch_time_pct": 74.5,
        },
    )
    assert fb.status_code == 201

    perf = client.get("/api/v1/performance/summary", headers=headers).json()
    assert perf["total_posted"] >= 1
    assert perf["feedback_weights"]["sample_count"] >= 1

    # Update Jev rules -> increments rule version and re-scores
    curr_rules = client.get("/api/v1/jev/rules", headers=headers).json()
    updated_yaml = curr_rules["yaml_text"].replace("min_confidence: 0.50", "min_confidence: 0.45")
    upd = client.put("/api/v1/jev/rules", headers=headers, json={"yaml_text": updated_yaml})
    assert upd.status_code == 200
    assert upd.json()["version"] == curr_rules["version"] + 1


def test_deals_40_day_terms_reminders_and_reports(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    sent_emails: list[tuple[str, str]] = []

    class _StubNotifier:
        def send_email(self, to_email: str, subject: str, _body: str) -> bool:
            sent_emails.append((to_email, subject))
            return True

    monkeypatch.setattr("app.services.deals_service.get_notifier", lambda: _StubNotifier())

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "alex@creatorstudio.dev", "password": "StrongPassword123"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Disable creator email alerts first -> brand emails still send, creator emails skipped
    upd = client.put("/api/v1/creator", headers=headers, json={"email_alerts_enabled": False})
    assert upd.status_code == 200

    inv_date = date(2026, 10, 1)
    deal_res = client.post(
        "/api/v1/deals",
        headers=headers,
        json={
            "new_brand": {
                "name": "Acme Cloud",
                "contact_name": "Nina",
                "contact_email": "ap@acme.example",
                "agency_name": "StarTalent",
                "agency_number": "+91 99000 11223",
                "category": "SaaS",
            },
            "title": "Q4 Launch Integration",
            "price_amount": 100000,
            "currency": "INR",
            "gst_percent": 18,
            "payment_terms_days": 40,
            "invoice_date": inv_date.isoformat(),
            "status": "invoiced",
        },
    )
    assert deal_res.status_code == 201
    deal = deal_res.json()
    assert deal["gst_amount"] == 18000.0
    assert deal["total_amount"] == 118000.0
    assert deal["due_date"] == (inv_date + timedelta(days=40)).isoformat()
    assert len(deal["reminders"]) == 8  # 4 milestones x (creator + brand)

    # Simulate reminder sweep on due date
    with SessionLocal() as db:
        due_dt = datetime(2026, 11, 10, 10, 0, tzinfo=timezone.utc)
        res = process_due_reminders(db, now=due_dt)
        assert res["sent_reminders"] >= 6
        assert all(to_email != "alex@creatorstudio.dev" for to_email, _ in sent_emails)
        assert any(to_email == "ap@acme.example" for to_email, _ in sent_emails)

        sent_rows = db.query(DealReminder).filter(DealReminder.deal_id == deal["id"], DealReminder.sent_at.isnot(None)).all()
        assert len(sent_rows) >= 6

    # Re-enable creator email alerts
    client.put("/api/v1/creator", headers=headers, json={"email_alerts_enabled": True})

    # Record full payment -> marks deal paid
    pay_res = client.post(
        f"/api/v1/deals/{deal['id']}/payments",
        headers=headers,
        json={"amount": 118000, "received_at": "2026-11-09", "method": "Wire"},
    )
    assert pay_res.status_code == 201
    assert pay_res.json()["status"] == "paid"

    # Revenue report & insights
    rep = client.get("/api/v1/reports/revenue?period=quarter", headers=headers)
    assert rep.status_code == 200
    assert rep.json()["total_revenue"] == 118000.0

    ins = client.get("/api/v1/reports/insights", headers=headers)
    assert ins.status_code == 200
    assert ins.json()["best_quarter"]["label"] == "Q4 2026"
    assert ins.json()["top_drivers"][0]["brand"] == "Acme Cloud"

    csv_res = client.get("/api/v1/reports/export.csv", headers=headers)
    assert csv_res.status_code == 200
    assert "Acme Cloud" in csv_res.text


def test_production_auth_guard_password_reset_and_collector(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    # Non-production allows demo flag
    cfg = client.get("/api/v1/auth/config")
    assert cfg.status_code == 200
    assert cfg.json()["demo_enabled"] is True

    # Production blocks /auth/demo and omits seeded collector fallback
    monkeypatch.setenv("APP_ENV", "production")
    get_settings.cache_clear()
    try:
        cfg_prod = client.get("/api/v1/auth/config")
        assert cfg_prod.status_code == 200
        assert cfg_prod.json()["demo_enabled"] is False

        demo_prod = client.post("/api/v1/auth/demo")
        assert demo_prod.status_code == 403

        assert YouTubeCollector().fetch_candidates() == []
    finally:
        monkeypatch.setenv("APP_ENV", "test")
        get_settings.cache_clear()

    # Password reset end-to-end
    dispatched: list[str] = []

    class _CaptureNotifier:
        def send_email(self, _to: str, _subject: str, body: str) -> bool:
            dispatched.append(body)
            return True

    monkeypatch.setattr("app.api.routes.auth.get_notifier", lambda: _CaptureNotifier())

    login_before = client.post(
        "/api/v1/auth/login",
        json={"email": "alex@creatorstudio.dev", "password": "StrongPassword123"},
    )
    assert login_before.status_code == 200
    old_refresh = login_before.json()["refresh_token"]

    forgot = client.post("/api/v1/auth/forgot-password", json={"email": "alex@creatorstudio.dev"})
    assert forgot.status_code == 200
    assert len(dispatched) == 1
    match = re.search(r"token=([A-Za-z0-9_-]+)", dispatched[0])
    assert match is not None
    reset_token = match.group(1)

    reset = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "NewStrongPassword456"},
    )
    assert reset.status_code == 200

    # Token cannot be reused; old password & old refresh token are invalidated
    reuse = client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "AnotherPassword789"},
    )
    assert reuse.status_code == 400
    assert client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh}).status_code == 401
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "alex@creatorstudio.dev", "password": "StrongPassword123"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "alex@creatorstudio.dev", "password": "NewStrongPassword456"},
        ).status_code
        == 200
    )

    # Cron tick requires matching CRON_SECRET bearer header
    assert client.post("/api/v1/internal/cron-tick").status_code == 401
    monkeypatch.setenv("CRON_SECRET", "test-cron-secret-12345")
    get_settings.cache_clear()
    try:
        assert client.post("/api/v1/internal/cron-tick", headers={"Authorization": "Bearer wrong"}).status_code == 401
        cron_ok = client.post(
            "/api/v1/internal/cron-tick",
            headers={"Authorization": "Bearer test-cron-secret-12345"},
        )
        assert cron_ok.status_code == 200
        assert cron_ok.json()["status"] == "ok"
    finally:
        monkeypatch.delenv("CRON_SECRET", raising=False)
        get_settings.cache_clear()
