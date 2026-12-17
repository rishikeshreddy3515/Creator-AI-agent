from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_creator
from app.core.time import utcnow
from app.db.models import Creator, PersonaAnswer
from app.db.session import get_db
from app.schemas.creator import (
    CreatorOut,
    CreatorUpdate,
    PersonaAnswersSubmit,
    PersonaQuestion,
    PersonaQuestionsResponse,
    PersonaSubmitResponse,
)
from app.services.embeddings import embed_text
from app.services.jev_engine import run_creator_pipeline

router = APIRouter(tags=["creator"])

PERSONA_QUESTION_BANK: list[dict] = [
    {
        "key": "niche",
        "prompt": "What is your main content niche?",
        "helper": "Be specific — e.g., 'AI workflows for solo builders' or 'Personal finance for freelancers'.",
        "input_type": "text",
        "options": [],
    },
    {
        "key": "audience",
        "prompt": "Who is your core audience?",
        "helper": "Describe their skill level, job, or ambition so hooks resonate immediately.",
        "input_type": "text",
        "options": [],
    },
    {
        "key": "tone",
        "prompt": "How should your videos sound and feel?",
        "helper": "Pick or write your editorial voice (e.g., 'Sharp, data-backed, zero-hype').",
        "input_type": "text",
        "options": [],
    },
    {
        "key": "goal",
        "prompt": "What is your #1 goal for the next 6 months?",
        "helper": "Jev adapts scoring weights automatically based on this goal.",
        "input_type": "single_select",
        "options": ["money", "fame", "growth", "other"],
    },
    {
        "key": "platforms",
        "prompt": "Which platforms do you publish on?",
        "helper": "Only viral trends from the last 6 days on selected platforms are shortlisted.",
        "input_type": "multi_select",
        "options": ["youtube", "tiktok", "x"],
    },
    {
        "key": "languages",
        "prompt": "Which languages do you create in?",
        "helper": "Comma-separated or select languages (e.g., English, Hindi, Spanish).",
        "input_type": "tags",
        "options": ["English", "Hindi", "Spanish", "French"],
    },
    {
        "key": "topics_to_avoid",
        "prompt": "Are there any topics or angles you never want to touch?",
        "helper": "Jev enforces these as hard filters before scoring.",
        "input_type": "tags",
        "options": ["crypto pumps", "clickbait drama", "politics", "dropshipping"],
    },
]


def _serialize_creator(c: Creator) -> CreatorOut:
    return CreatorOut(
        id=c.id,
        user_id=c.user_id,
        display_name=c.display_name,
        niche=c.niche,
        audience=c.audience,
        tone=c.tone,
        goal=c.goal,
        languages=list(c.languages or []),
        platforms=list(c.platforms or []),
        topics_to_avoid=list(c.topics_to_avoid or []),
        persona_json=dict(c.persona_json or {}),
        feedback_weights_json=dict(c.feedback_weights_json or {}),
        agent_status=c.agent_status,
        email_digest_timing=c.email_digest_timing,
        email_alerts_enabled=c.email_alerts_enabled,
        last_agent_run_at=c.last_agent_run_at,
        onboarded_at=c.onboarded_at,
    )


def _sync_persona_fields(creator: Creator, answers_map: dict[str, str]) -> None:
    if "niche" in answers_map:
        creator.niche = answers_map["niche"].strip()
    if "audience" in answers_map:
        creator.audience = answers_map["audience"].strip()
    if "tone" in answers_map:
        creator.tone = answers_map["tone"].strip()
    if "goal" in answers_map:
        val = answers_map["goal"].strip().lower()
        creator.goal = val if val in {"money", "fame", "growth", "other"} else "growth"
    if "platforms" in answers_map:
        creator.platforms = [p.strip().lower() for p in answers_map["platforms"].split(",") if p.strip()]
    if "languages" in answers_map:
        creator.languages = [l.strip() for l in answers_map["languages"].split(",") if l.strip()]
    if "topics_to_avoid" in answers_map:
        creator.topics_to_avoid = [t.strip() for t in answers_map["topics_to_avoid"].split(",") if t.strip()]

    creator.persona_json = {
        "niche": creator.niche,
        "audience": creator.audience,
        "tone": creator.tone,
        "goal": creator.goal,
        "platforms": creator.platforms,
        "languages": creator.languages,
        "topics_to_avoid": creator.topics_to_avoid,
    }
    creator.persona_embedding = embed_text(
        f"{creator.niche} {creator.audience} {creator.tone} {creator.goal} {' '.join(creator.platforms)}"
    )


@router.get("/creator", response_model=CreatorOut)
def get_creator(creator: Creator = Depends(get_current_creator)):
    return _serialize_creator(creator)


@router.put("/creator", response_model=CreatorOut)
def update_creator(
    payload: CreatorUpdate,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    data = payload.model_dump(exclude_unset=True)
    for field, val in data.items():
        setattr(creator, field, val)

    creator.persona_json = {
        "niche": creator.niche,
        "audience": creator.audience,
        "tone": creator.tone,
        "goal": creator.goal,
        "platforms": creator.platforms,
        "languages": creator.languages,
        "topics_to_avoid": creator.topics_to_avoid,
    }
    creator.persona_embedding = embed_text(
        f"{creator.niche} {creator.audience} {creator.tone} {creator.goal} {' '.join(creator.platforms or [])}"
    )
    db.commit()
    db.refresh(creator)
    return _serialize_creator(creator)


@router.get("/persona/questions/next", response_model=PersonaQuestionsResponse)
def get_persona_questions(
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    existing = {
        row.question_key: row.answer_text
        for row in db.query(PersonaAnswer).filter(PersonaAnswer.creator_id == creator.id).all()
    }
    # Fill defaults from creator fields if answers table empty
    if not existing and creator.niche:
        existing["niche"] = creator.niche
        existing["audience"] = creator.audience
        existing["tone"] = creator.tone
        existing["goal"] = creator.goal
        existing["platforms"] = ", ".join(creator.platforms or [])
        existing["languages"] = ", ".join(creator.languages or [])
        existing["topics_to_avoid"] = ", ".join(creator.topics_to_avoid or [])

    total = len(PERSONA_QUESTION_BANK)
    questions: list[PersonaQuestion] = []
    next_q: PersonaQuestion | None = None
    completed = 0

    for idx, qdef in enumerate(PERSONA_QUESTION_BANK, start=1):
        curr = existing.get(qdef["key"], "")
        if curr.strip():
            completed += 1
        pq = PersonaQuestion(
            key=qdef["key"],
            step=idx,
            total_steps=total,
            prompt=qdef["prompt"],
            helper=qdef["helper"],
            input_type=qdef["input_type"],
            options=qdef["options"],
            current_answer=curr,
        )
        questions.append(pq)
        if next_q is None and not curr.strip():
            next_q = pq

    return PersonaQuestionsResponse(
        questions=questions,
        next_question=next_q,
        completed_count=completed,
        total_count=total,
    )


@router.post("/persona/answers", response_model=PersonaSubmitResponse)
def submit_persona_answers(
    payload: PersonaAnswersSubmit,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    answers_map: dict[str, str] = {}
    for item in payload.answers:
        row = (
            db.query(PersonaAnswer)
            .filter(
                PersonaAnswer.creator_id == creator.id,
                PersonaAnswer.question_key == item.question_key,
            )
            .first()
        )
        if row:
            row.answer_text = item.answer_text
        else:
            db.add(
                PersonaAnswer(
                    creator_id=creator.id,
                    question_key=item.question_key,
                    answer_text=item.answer_text,
                )
            )
        answers_map[item.question_key] = item.answer_text

    _sync_persona_fields(creator, answers_map)

    if payload.persona_overrides:
        for k, v in payload.persona_overrides.model_dump(exclude_unset=True).items():
            setattr(creator, k, v)
        creator.persona_json = {
            "niche": creator.niche,
            "audience": creator.audience,
            "tone": creator.tone,
            "goal": creator.goal,
            "platforms": creator.platforms,
            "languages": creator.languages,
            "topics_to_avoid": creator.topics_to_avoid,
        }
        creator.persona_embedding = embed_text(
            f"{creator.niche} {creator.audience} {creator.tone} {creator.goal} {' '.join(creator.platforms or [])}"
        )

    generated = 0
    if payload.confirm:
        creator.onboarded_at = creator.onboarded_at or utcnow()
        db.commit()
        stats = run_creator_pipeline(db, creator, force_collect=True)
        generated = int(stats.get("scored_count", 0))
    else:
        db.commit()

    db.refresh(creator)
    return PersonaSubmitResponse(creator=_serialize_creator(creator), generated_topics_count=generated)
