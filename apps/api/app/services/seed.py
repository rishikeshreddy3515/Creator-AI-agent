from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.core.time import utcnow
from app.db.models import (
    Brand,
    Creator,
    Deal,
    Draft,
    Payment,
    PersonaAnswer,
    PostFeedback,
    User,
)
from app.services.deals_service import compute_deal_amounts, compute_due_date, schedule_default_reminders
from app.services.embeddings import embed_text
from app.services.jev_engine import (
    load_active_jev_rules,
    recompute_feedback_weights,
    run_creator_pipeline,
)
from app.services.notifier import create_in_app_notification

DEMO_EMAIL = "maya@studio-creator.dev"
DEMO_PASSWORD = "DemoCreator123!"


def ensure_demo_workspace(db: Session) -> User:
    """Seeds Jev rules, demo creator persona, 6-day viral trends, top-10 topics, brand deals & reports."""
    load_active_jev_rules(db)

    user = db.query(User).filter(User.email == DEMO_EMAIL).first()
    if user and user.creator and user.creator.drafts:
        return user

    if not user:
        user = User(email=DEMO_EMAIL, password_hash=hash_password(DEMO_PASSWORD))
        db.add(user)
        db.flush()

    now = utcnow()
    creator = user.creator
    if not creator:
        creator = Creator(
            user_id=user.id,
            display_name="Maya Kapoor",
            niche="AI Workflows & Creator Tech",
            audience="Solo creators, indie builders, and technical video editors",
            tone="Sharp, practical, transparent numbers, zero hype",
            goal="money",
            languages=["English", "Hindi"],
            platforms=["youtube", "tiktok", "x"],
            topics_to_avoid=["crypto pumps", "clickbait drama", "dropshipping"],
            persona_json={
                "niche": "AI Workflows & Creator Tech",
                "audience": "Solo creators, indie builders, and technical video editors",
                "tone": "Sharp, practical, transparent numbers, zero hype",
                "goal": "money",
                "languages": ["English", "Hindi"],
                "platforms": ["youtube", "tiktok", "x"],
                "topics_to_avoid": ["crypto pumps", "clickbait drama", "dropshipping"],
                "preferred_formats": ["Short", "Long-form", "Thread"],
            },
            persona_embedding=embed_text(
                "AI Workflows & Creator Tech Solo creators builders video editors sharp practical money brand deals"
            ),
            agent_status="running",
            email_digest_timing="daily_morning",
            onboarded_at=now - timedelta(days=12),
        )
        db.add(creator)
        db.flush()

        answers = [
            ("niche", creator.niche),
            ("audience", creator.audience),
            ("tone", creator.tone),
            ("goal", creator.goal),
            ("platforms", ", ".join(creator.platforms)),
            ("languages", ", ".join(creator.languages)),
            ("topics_to_avoid", ", ".join(creator.topics_to_avoid)),
        ]
        for qk, ans in answers:
            db.add(PersonaAnswer(creator_id=creator.id, question_key=qk, answer_text=ans))
        db.flush()

    # Run full Trend Collection + Shortlist + LLM Idea Generation + Jev Scoring + Final Pick
    run_creator_pipeline(db, creator, force_collect=True)

    # Mark top 3 drafts as accepted/posted and seed realistic performance feedback
    drafts = (
        db.query(Draft)
        .filter(Draft.creator_id == creator.id)
        .order_by(Draft.rank.asc())
        .all()
    )
    if len(drafts) >= 3 and not any(d.feedbacks for d in drafts):
        drafts[0].status = "posted"
        drafts[1].status = "accepted"
        drafts[2].status = "posted"

        db.add(
            PostFeedback(
                draft_id=drafts[0].id,
                posted_url="https://youtube.com/watch?v=demo_posted_1",
                views=148200,
                likes=9400,
                comments=412,
                shares=1890,
                watch_time_pct=68.4,
                reported_at=now - timedelta(days=3),
            )
        )
        db.add(
            PostFeedback(
                draft_id=drafts[2].id,
                posted_url="https://youtube.com/watch?v=demo_posted_2",
                views=96400,
                likes=6120,
                comments=285,
                shares=940,
                watch_time_pct=61.2,
                reported_at=now - timedelta(days=1),
            )
        )
        db.flush()
        recompute_feedback_weights(db, creator)

    # Seed Brands & Multi-Month Brand Deals (covering paid, due soon, overdue, and seasonal dip!)
    if not creator.brands:
        brands_data = [
            Brand(
                creator_id=creator.id,
                name="Raycast Labs",
                contact_name="Elena Rostova",
                contact_email="partnerships@raycast.example",
                agency_name="CreatorBridge Talent",
                agency_number="+91 98201 44110",
                category="Developer Tools",
            ),
            Brand(
                creator_id=creator.id,
                name="Descript Studio",
                contact_name="Marcus Vance",
                contact_email="sponsorships@descript.example",
                agency_name="Northstar Media Ops",
                agency_number="+1 415 555 0192",
                category="Creator SaaS",
            ),
            Brand(
                creator_id=creator.id,
                name="Rode Microphones",
                contact_name="Priya Nair",
                contact_email="apac-creators@rode.example",
                agency_name="Direct Brand",
                agency_number="+91 98112 77021",
                category="Audio Gear",
            ),
            Brand(
                creator_id=creator.id,
                name="Linear App",
                contact_name="Soren Lindqvist",
                contact_email="marketing@linear.example",
                agency_name="CreatorBridge Talent",
                agency_number="+91 98201 44110",
                category="B2B SaaS",
            ),
        ]
        for b in brands_data:
            db.add(b)
        db.flush()

        today = now.date()
        seeded_deals = [
            # Q3 strong quarter + earlier dip month so Reports show drivers & dips clearly
            (
                brands_data[0],
                "Q3 AI Launcher Integration + Dedicated Deep Dive",
                180000.0,
                18.0,
                30,
                today.replace(day=10) - timedelta(days=120),
                "paid",
                "Full YouTube integration + 60s Short cutdown.",
            ),
            (
                brands_data[1],
                "Multi-Episode AI Editing Workflow Series",
                240000.0,
                18.0,
                40,
                today.replace(day=14) - timedelta(days=95),
                "paid",
                "Best performing Q3 sponsorship bundle with usage rights.",
            ),
            (
                brands_data[2],
                "Wireless Mic Outdoor Audio Test Short",
                75000.0,
                18.0,
                30,
                today.replace(day=12) - timedelta(days=65),
                "paid",
                "Seasonal dip month lighter deal.",
            ),
            # Due soon deal (invoiced, due in 4 days)
            (
                brands_data[3],
                "Solo Builder Roadmap & Issue Triage Walkthrough",
                145000.0,
                18.0,
                40,
                today - timedelta(days=36),
                "invoiced",
                "Net-40 terms negotiated with agency.",
            ),
            # Overdue deal (due 5 days ago)
            (
                brands_data[0],
                "Local AI Extensions Pack Sponsored Segment",
                110000.0,
                18.0,
                30,
                today - timedelta(days=35),
                "overdue",
                "Invoice sent to agency; awaiting wire confirmation.",
            ),
        ]

        for brand, title, price, gst_pct, terms_days, inv_date, status, notes in seeded_deals:
            p_amt, g_amt, t_amt = compute_deal_amounts(price, gst_pct)
            due = compute_due_date(inv_date, terms_days)
            deal = Deal(
                creator_id=creator.id,
                brand_id=brand.id,
                title=title,
                agency_name=brand.agency_name,
                agency_number=brand.agency_number,
                price_amount=p_amt,
                currency="INR",
                gst_percent=gst_pct,
                gst_amount=g_amt,
                total_amount=t_amt,
                payment_terms_days=terms_days,
                invoice_date=inv_date,
                due_date=due,
                status=status,
                notes=notes,
            )
            db.add(deal)
            db.flush()
            if status == "paid":
                db.add(
                    Payment(
                        deal_id=deal.id,
                        amount=t_amt,
                        received_at=due - timedelta(days=2),
                        method="NEFT / Bank Transfer",
                        notes="Settled in full",
                    )
                )
            else:
                schedule_default_reminders(db, deal)

        create_in_app_notification(
            db,
            creator_id=creator.id,
            kind="payment_due_soon",
            title="Payment due in 4 days: Linear App walkthrough",
            body="INR 171,100.00 (incl. 18% GST) due soon under Net-40 terms.",
            link="/deals",
        )
        create_in_app_notification(
            db,
            creator_id=creator.id,
            kind="payment_overdue",
            title="Overdue payment: Raycast Labs segment",
            body="INR 129,800.00 is 5 days past due date. Automated follow-ups active.",
            link="/deals",
        )

    db.commit()
    return user
