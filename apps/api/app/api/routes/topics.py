from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.api.deps import get_current_creator
from app.core.config import get_settings
from app.core.security import decode_token
from app.core.time import ensure_utc, utcnow
from app.db.models import (
    Creator,
    Draft,
    IdeaScore,
    JevRule,
    PlatformSource,
    PostFeedback,
    ScrapedItem,
    TokenUsage,
    TopicIdea,
)
from app.db.session import get_db
from app.schemas.topics import (
    CreateIdeaFromTrendRequest,
    IdeaScoreOut,
    JevRulesOut,
    JevRulesUpdateRequest,
    PerformanceSummaryOut,
    PostFeedbackCreate,
    PostFeedbackOut,
    RunPipelineResponse,
    TokenUsageSummaryOut,
    TopicActionResponse,
    TopicDetailOut,
    TopicItemOut,
    TopicsListResponse,
    TrendItemOut,
)
from app.services.jev_engine import (
    JevRulesMissingError,
    create_idea_from_trend,
    get_tokens_used_today,
    load_active_jev_rules,
    parse_and_validate_rules,
    recompute_feedback_weights,
    run_creator_pipeline,
)
from app.services.sse_broker import sse_broker

router = APIRouter(tags=["topics-and-trends"])


def _serialize_trend(item: ScrapedItem) -> TrendItemOut:
    now = utcnow()
    pub = ensure_utc(item.published_at) or now
    age_days = max(0.0, round((now - pub).total_seconds() / 86400.0, 2))
    eng = item.likes + item.comments + item.shares
    eng_rate = round((eng / max(1, item.views)) * 100.0, 2)
    return TrendItemOut(
        id=item.id,
        platform=item.platform,
        external_id=item.external_id,
        url=item.url,
        title=item.title,
        creator_handle=item.creator_handle,
        niche=item.niche,
        views=item.views,
        likes=item.likes,
        comments=item.comments,
        shares=item.shares,
        velocity=item.velocity,
        engagement_rate=eng_rate,
        age_days=age_days,
        published_at=pub,
        scraped_at=ensure_utc(item.scraped_at) or now,
        region=item.region,
    )


def _serialize_topic(draft: Draft) -> TopicItemOut:
    idea = draft.idea
    score = idea.score
    if not score:
        score_out = IdeaScoreOut(
            relevance=0.0,
            virality=0.0,
            goal_fit=0.0,
            novelty=0.0,
            feasibility=0.0,
            total=0.0,
            validated=False,
            noul_checks={},
            jev_choice_prob=0.0,
            jev_confidence=0.0,
            low_confidence_fallback=False,
            rule_version=draft.rule_version,
            scored_at=draft.generated_at,
        )
    else:
        score_out = IdeaScoreOut(
            relevance=score.relevance,
            virality=score.virality,
            goal_fit=score.goal_fit,
            novelty=score.novelty,
            feasibility=score.feasibility,
            total=score.total,
            validated=score.validated,
            noul_checks=dict(score.noul_checks or {}),
            jev_choice_prob=score.jev_choice_prob,
            jev_confidence=score.jev_confidence,
            low_confidence_fallback=score.low_confidence_fallback,
            rule_version=score.rule_version,
            scored_at=score.scored_at,
        )

    return TopicItemOut(
        id=draft.id,
        idea_id=idea.id,
        rank=draft.rank,
        status=draft.status,
        is_jev_top5=draft.is_jev_top5,
        is_final_pick=draft.is_final_pick,
        rule_version=draft.rule_version,
        why_picked=draft.why_picked,
        batch_id=draft.batch_id,
        generated_at=draft.generated_at,
        title=idea.title,
        angle=idea.angle,
        hook=idea.hook,
        outline=list(idea.outline or []),
        format=idea.format,
        platforms=list(idea.platforms or []),
        rationale=idea.rationale,
        source_count=len(idea.source_item_ids or []),
        score=score_out,
    )


@router.get("/topics/top", response_model=TopicsListResponse)
def get_top_topics(
    limit: int = Query(default=10, ge=1, le=50),
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    rule_row, _ = load_active_jev_rules(db)
    drafts = (
        db.query(Draft)
        .join(TopicIdea, Draft.idea_id == TopicIdea.id)
        .join(IdeaScore, IdeaScore.idea_id == TopicIdea.id)
        .filter(Draft.creator_id == creator.id, Draft.status != "rejected")
        .order_by(IdeaScore.total.desc(), Draft.generated_at.desc())
        .limit(limit)
        .all()
    )
    items = [_serialize_topic(d) for d in drafts]
    return TopicsListResponse(
        items=items,
        total=len(items),
        page=1,
        page_size=limit,
        last_updated_at=creator.last_agent_run_at,
        agent_status=creator.agent_status,
        active_rule_version=rule_row.version,
    )


@router.get("/topics", response_model=TopicsListResponse)
def list_topics(
    sort: str = Query(default="score_desc"),
    platform: str | None = Query(default=None),
    format: str | None = Query(default=None),
    min_score: float = Query(default=0.0, ge=0.0, le=10.0),
    max_score: float = Query(default=10.0, ge=0.0, le=10.0),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    """Full ranked list of ALL scored ideas (no hard score cutoff)."""
    settings = get_settings()
    effective_min = max(min_score, settings.min_score_display)
    rule_row, _ = load_active_jev_rules(db)

    query = (
        db.query(Draft)
        .join(TopicIdea, Draft.idea_id == TopicIdea.id)
        .join(IdeaScore, IdeaScore.idea_id == TopicIdea.id)
        .filter(
            Draft.creator_id == creator.id,
            IdeaScore.total >= effective_min,
            IdeaScore.total <= max_score,
        )
    )
    if sort == "newest":
        query = query.order_by(Draft.generated_at.desc(), IdeaScore.total.desc())
    else:
        query = query.order_by(IdeaScore.total.desc(), Draft.generated_at.desc())

    all_matching = query.all()
    if platform:
        p_low = platform.lower()
        all_matching = [d for d in all_matching if p_low in [p.lower() for p in (d.idea.platforms or [])]]
    if format:
        f_low = format.lower()
        all_matching = [d for d in all_matching if d.idea.format.lower() == f_low]

    total = len(all_matching)
    start = (page - 1) * page_size
    paged = all_matching[start : start + page_size]

    return TopicsListResponse(
        items=[_serialize_topic(d) for d in paged],
        total=total,
        page=page,
        page_size=page_size,
        last_updated_at=creator.last_agent_run_at,
        agent_status=creator.agent_status,
        active_rule_version=rule_row.version,
    )


@router.post("/topics/run", response_model=RunPipelineResponse)
def trigger_pipeline_run(
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    try:
        stats = run_creator_pipeline(db, creator, force_collect=True)
        return RunPipelineResponse(**stats)
    except JevRulesMissingError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc


@router.get("/topics/{draft_id}", response_model=TopicDetailOut)
def get_topic_detail(
    draft_id: int,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    draft = (
        db.query(Draft)
        .filter(Draft.id == draft_id, Draft.creator_id == creator.id)
        .first()
    )
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")

    base = _serialize_topic(draft)
    source_ids = list(draft.idea.source_item_ids or [])
    cutoff = utcnow() - timedelta(days=get_settings().freshness_max_age_days)
    sources = []
    if source_ids:
        rows = (
            db.query(ScrapedItem)
            .filter(ScrapedItem.id.in_(source_ids), ScrapedItem.published_at >= cutoff)
            .all()
        )
        sources = [_serialize_trend(r) for r in rows]
    return TopicDetailOut(**base.model_dump(), sources=sources)


def _set_draft_status(db: Session, creator: Creator, draft_id: int, new_status: str) -> TopicActionResponse:
    draft = db.query(Draft).filter(Draft.id == draft_id, Draft.creator_id == creator.id).first()
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Topic not found")
    draft.status = new_status
    db.commit()
    return TopicActionResponse(id=draft.id, status=draft.status)


@router.post("/topics/{draft_id}/accept", response_model=TopicActionResponse)
def accept_topic(draft_id: int, creator: Creator = Depends(get_current_creator), db: Session = Depends(get_db)):
    return _set_draft_status(db, creator, draft_id, "accepted")


@router.post("/topics/{draft_id}/reject", response_model=TopicActionResponse)
def reject_topic(draft_id: int, creator: Creator = Depends(get_current_creator), db: Session = Depends(get_db)):
    return _set_draft_status(db, creator, draft_id, "rejected")


@router.post("/topics/{draft_id}/save", response_model=TopicActionResponse)
def save_topic(draft_id: int, creator: Creator = Depends(get_current_creator), db: Session = Depends(get_db)):
    return _set_draft_status(db, creator, draft_id, "saved")


@router.post("/topics/{draft_id}/posted", response_model=TopicActionResponse)
def mark_topic_posted(draft_id: int, creator: Creator = Depends(get_current_creator), db: Session = Depends(get_db)):
    return _set_draft_status(db, creator, draft_id, "posted")


@router.get("/stream/topics")
async def stream_topics(
    request: Request,
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """Server-Sent Events stream for real-time topic updates."""
    auth_token = token
    if not auth_token:
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            auth_token = auth_header[7:]
    if not auth_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing token for SSE stream")

    payload = decode_token(auth_token, expected_type="access")
    creator = db.query(Creator).filter(Creator.user_id == int(payload["sub"])).first()
    if not creator:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Creator not found")

    creator_id = creator.id
    queue = sse_broker.subscribe(creator_id)

    async def event_gen():
        try:
            yield f"event: connected\ndata: {json.dumps({'creator_id': creator_id, 'status': creator.agent_status})}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    msg = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield f"event: {msg['event']}\ndata: {json.dumps(msg['data'])}\n\n"
                except asyncio.TimeoutError:
                    yield f"event: heartbeat\ndata: {json.dumps({'ts': utcnow().isoformat()})}\n\n"
        finally:
            sse_broker.unsubscribe(creator_id, queue)

    return StreamingResponse(event_gen(), media_type="text/event-stream")


@router.get("/trends", response_model=list[TrendItemOut])
def list_trends(
    platform: str | None = Query(default=None),
    region: str | None = Query(default=None),
    niche: str | None = Query(default=None),
    days: int = Query(default=6, ge=1, le=6),
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    """Strict 6-day max freshness window for viral trends."""
    effective_days = min(days, get_settings().freshness_max_age_days)
    cutoff = utcnow() - timedelta(days=effective_days)
    q = db.query(ScrapedItem).filter(ScrapedItem.published_at >= cutoff)
    if platform:
        q = q.filter(ScrapedItem.platform == platform.lower())
    if region:
        q = q.filter(ScrapedItem.region == region.upper())
    if niche:
        q = q.filter(ScrapedItem.niche.ilike(f"%{niche}%"))

    rows = q.order_by(ScrapedItem.velocity.desc()).limit(100).all()
    return [_serialize_trend(r) for r in rows]


@router.get("/trends/sources")
def list_platform_sources(
    _creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    rows = db.query(PlatformSource).order_by(PlatformSource.platform.asc()).all()
    return [
        {
            "platform": r.platform,
            "collector_class": r.collector_class,
            "enabled": r.enabled,
            "quota_used_today": r.quota_used_today,
            "quota_daily_limit": r.quota_daily_limit,
            "last_run_at": r.last_run_at,
        }
        for r in rows
    ]


@router.post("/trends/{trend_id}/idea", response_model=TopicItemOut, status_code=status.HTTP_201_CREATED)
def create_topic_from_trend(
    trend_id: int,
    payload: CreateIdeaFromTrendRequest,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    trend = db.get(ScrapedItem, trend_id)
    if not trend:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trend item not found")
    try:
        draft = create_idea_from_trend(
            db,
            creator=creator,
            trend=trend,
            custom_format=payload.format,
            custom_note=payload.custom_note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return _serialize_topic(draft)


@router.post("/drafts/{draft_id}/feedback", response_model=PostFeedbackOut, status_code=status.HTTP_201_CREATED)
def log_draft_feedback(
    draft_id: int,
    payload: PostFeedbackCreate,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    draft = db.query(Draft).filter(Draft.id == draft_id, Draft.creator_id == creator.id).first()
    if not draft:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Draft not found")

    draft.status = "posted"
    fb = PostFeedback(
        draft_id=draft.id,
        posted_url=payload.posted_url,
        views=payload.views,
        likes=payload.likes,
        comments=payload.comments,
        shares=payload.shares,
        watch_time_pct=payload.watch_time_pct,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)

    # Update feedback loop weights immediately so next scoring run adapts!
    recompute_feedback_weights(db, creator)

    return PostFeedbackOut(
        id=fb.id,
        draft_id=fb.draft_id,
        topic_title=draft.idea.title,
        topic_format=draft.idea.format,
        posted_url=fb.posted_url,
        views=fb.views,
        likes=fb.likes,
        comments=fb.comments,
        shares=fb.shares,
        watch_time_pct=fb.watch_time_pct,
        reported_at=fb.reported_at,
    )


@router.get("/performance/summary", response_model=PerformanceSummaryOut)
def get_performance_summary(
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    drafts = (
        db.query(Draft)
        .filter(Draft.creator_id == creator.id, Draft.status.in_(["accepted", "posted", "saved"]))
        .order_by(Draft.generated_at.desc())
        .all()
    )
    logs = (
        db.query(PostFeedback)
        .join(Draft, PostFeedback.draft_id == Draft.id)
        .filter(Draft.creator_id == creator.id)
        .order_by(PostFeedback.reported_at.desc())
        .all()
    )

    total_posted = len([d for d in drafts if d.status == "posted"])
    total_accepted = len([d for d in drafts if d.status == "accepted"])
    avg_views = round(sum(f.views for f in logs) / len(logs), 1) if logs else 0.0
    avg_watch = round(sum(f.watch_time_pct for f in logs) / len(logs), 1) if logs else 0.0

    by_format: dict[str, dict[str, Any]] = {}
    for f in logs:
        fmt = f.draft.idea.format
        b = by_format.setdefault(fmt, {"format": fmt, "posts": 0, "total_views": 0, "avg_watch_time_pct": 0.0})
        b["posts"] += 1
        b["total_views"] += f.views
        b["avg_watch_time_pct"] += f.watch_time_pct

    format_breakdown = []
    for fmt, data in by_format.items():
        format_breakdown.append(
            {
                "format": fmt,
                "posts": data["posts"],
                "avg_views": round(data["total_views"] / max(1, data["posts"]), 1),
                "avg_watch_time_pct": round(data["avg_watch_time_pct"] / max(1, data["posts"]), 1),
            }
        )
    format_breakdown.sort(key=lambda x: x["avg_views"], reverse=True)
    best_format = format_breakdown[0]["format"] if format_breakdown else None

    trend_series = [
        {
            "date": f.reported_at.date().isoformat(),
            "title": f.draft.idea.title[:48],
            "views": f.views,
            "watch_time_pct": f.watch_time_pct,
        }
        for f in reversed(logs)
    ]

    feedback_logs = [
        PostFeedbackOut(
            id=f.id,
            draft_id=f.draft_id,
            topic_title=f.draft.idea.title,
            topic_format=f.draft.idea.format,
            posted_url=f.posted_url,
            views=f.views,
            likes=f.likes,
            comments=f.comments,
            shares=f.shares,
            watch_time_pct=f.watch_time_pct,
            reported_at=f.reported_at,
        )
        for f in logs
    ]

    return PerformanceSummaryOut(
        total_posted=total_posted,
        total_accepted=total_accepted,
        avg_views=avg_views,
        avg_watch_time_pct=avg_watch,
        best_format=best_format,
        format_breakdown=format_breakdown,
        trend_series=trend_series,
        feedback_weights=dict(creator.feedback_weights_json or {}),
        recent_drafts=[_serialize_topic(d) for d in drafts[:20]],
        feedback_logs=feedback_logs,
    )


@router.get("/jev/rules", response_model=JevRulesOut)
def get_active_jev_rules(
    _creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    try:
        rule_row, parsed = load_active_jev_rules(db)
    except JevRulesMissingError as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(exc)) from exc
    return JevRulesOut(
        version=rule_row.version,
        yaml_text=rule_row.yaml_text,
        parsed=parsed,
        active=rule_row.active,
        created_at=rule_row.created_at,
    )


@router.put("/jev/rules", response_model=JevRulesOut)
def update_jev_rules(
    payload: JevRulesUpdateRequest,
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    try:
        parsed = parse_and_validate_rules(payload.yaml_text)
    except JevRulesMissingError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    max_ver = db.query(func.coalesce(func.max(JevRule.version), 0)).scalar() or 0
    next_ver = max(int(parsed.get("version", 0)), int(max_ver) + 1)
    parsed["version"] = next_ver
    updated_yaml = payload.yaml_text

    db.query(JevRule).update({JevRule.active: False})
    new_rule = JevRule(version=next_ver, yaml_text=updated_yaml, active=True)
    db.add(new_rule)
    db.commit()
    db.refresh(new_rule)

    # Immediately re-score with new rules so rule edits visibly drive new picks!
    run_creator_pipeline(db, creator, force_collect=False)

    return JevRulesOut(
        version=new_rule.version,
        yaml_text=new_rule.yaml_text,
        parsed=parsed,
        active=new_rule.active,
        created_at=new_rule.created_at,
    )


@router.get("/tokens/usage", response_model=TokenUsageSummaryOut)
def get_token_usage_summary(
    creator: Creator = Depends(get_current_creator),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    start_of_day = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    creator_tokens = get_tokens_used_today(db, creator.id)
    global_tokens = get_tokens_used_today(db, None)
    cost_today = (
        db.query(func.coalesce(func.sum(TokenUsage.cost_est), 0.0))
        .filter(TokenUsage.creator_id == creator.id, TokenUsage.created_at >= start_of_day)
        .scalar()
        or 0.0
    )
    logs = (
        db.query(TokenUsage)
        .filter(TokenUsage.creator_id == creator.id)
        .order_by(TokenUsage.created_at.desc())
        .limit(15)
        .all()
    )
    return TokenUsageSummaryOut(
        creator_tokens_today=creator_tokens,
        creator_daily_budget=settings.daily_token_budget_per_creator,
        global_tokens_today=global_tokens,
        global_daily_budget=settings.global_daily_token_budget,
        creator_cost_today_usd=round(float(cost_today), 6),
        recent_logs=[
            {
                "id": l.id,
                "job_name": l.job_name,
                "model": l.model,
                "input_tokens": l.input_tokens,
                "output_tokens": l.output_tokens,
                "cost_est": l.cost_est,
                "cached": l.cached,
                "created_at": l.created_at.isoformat(),
            }
            for l in logs
        ],
    )
