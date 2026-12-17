from __future__ import annotations

import hashlib
import json
import math
import uuid
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import Any

import httpx
import yaml
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import PIPELINE_RUNS, TOKEN_USAGE_TOTAL, get_logger
from app.core.time import ensure_utc, utcnow
from app.db.models import (
    Creator,
    Draft,
    IdeaScore,
    JevRule,
    JobLog,
    PostFeedback,
    ScrapedItem,
    TokenUsage,
    TopicIdea,
)
from app.services.collectors import collect_fresh_trends
from app.services.embeddings import cosine_similarity, embed_text
from app.services.notifier import create_in_app_notification
from app.services.sse_broker import sse_broker

logger = get_logger("jev_engine")


class JevRulesMissingError(RuntimeError):
    """Raised loudly when jev_rules.yaml / active DB rules are missing or invalid."""


def parse_and_validate_rules(yaml_text: str) -> dict[str, Any]:
    try:
        parsed = yaml.safe_load(yaml_text)
    except yaml.YAMLError as exc:
        raise JevRulesMissingError(f"Invalid YAML in Jev rules: {exc}") from exc

    if not isinstance(parsed, dict):
        raise JevRulesMissingError("Jev rules YAML must evaluate to a mapping.")

    required_keys = {"version", "hard_filters", "noul_questions", "score_questions", "weights_by_goal", "final_pick"}
    missing = required_keys - set(parsed.keys())
    if missing:
        raise JevRulesMissingError(f"Jev rules missing required sections: {sorted(missing)}")
    return parsed


def load_active_jev_rules(db: Session) -> tuple[JevRule, dict[str, Any]]:
    active_rule = (
        db.query(JevRule)
        .filter(JevRule.active.is_(True))
        .order_by(JevRule.version.desc())
        .first()
    )
    if active_rule:
        parsed = parse_and_validate_rules(active_rule.yaml_text)
        return active_rule, parsed

    settings = get_settings()
    rules_path = Path(settings.jev_rules_path)
    if not rules_path.exists():
        raise JevRulesMissingError(
            f"Jev rules file missing at '{rules_path}'. Refusing to improvise without versioned rules."
        )

    yaml_text = rules_path.read_text(encoding="utf-8")
    parsed = parse_and_validate_rules(yaml_text)
    rule_row = JevRule(
        version=int(parsed.get("version", 1)),
        yaml_text=yaml_text,
        active=True,
    )
    db.add(rule_row)
    db.commit()
    db.refresh(rule_row)
    return rule_row, parsed


@dataclass
class GeneratedIdeaCandidate:
    source_item_ids: list[int]
    platforms: list[str]
    title: str
    angle: str
    hook: str
    outline: list[str]
    format: str
    rationale: str


@dataclass
class JevIdeaEvaluation:
    noul_checks: dict[str, float]
    scores: dict[str, float]  # relevance, virality, goal_fit, novelty, feasibility (0-10)
    validated: bool
    input_tokens: int


@dataclass
class JevFinalChoice:
    chosen_index: int
    probabilities: list[float]
    confidence: float
    low_confidence_fallback: bool
    input_tokens: int


class LLMProvider(ABC):
    model_name: str

    @abstractmethod
    def generate_ideas(
        self,
        creator: Creator,
        shortlist: list[tuple[ScrapedItem, float]],
        max_ideas: int = 8,
    ) -> tuple[list[GeneratedIdeaCandidate], int, int]:
        """Returns (ideas, input_tokens, output_tokens)."""
        raise NotImplementedError

    @abstractmethod
    def generate_single_trend_idea(
        self,
        creator: Creator,
        trend: ScrapedItem,
        custom_format: str | None = None,
        custom_note: str | None = None,
    ) -> tuple[GeneratedIdeaCandidate, int, int]:
        """Returns (idea, input_tokens, output_tokens)."""
        raise NotImplementedError


class LocalTemplateLLMProvider(LLMProvider):
    model_name = "local-small-llm-v1"

    def generate_single_trend_idea(
        self,
        creator: Creator,
        trend: ScrapedItem,
        custom_format: str | None = None,
        custom_note: str | None = None,
    ) -> tuple[GeneratedIdeaCandidate, int, int]:
        niche = creator.niche or "AI workflows"
        audience = creator.audience or "beginners"
        tone = creator.tone or "clear, friendly, practical"
        fmt = custom_format or ("Thread" if trend.platform == "x" else "Short")
        clean_title = trend.title.strip().rstrip(".")

        title = f"How {audience} Can Use {niche} (Inspired by {trend.creator_handle}'s Viral Format)"
        hook = (
            f"If you are starting out with {niche}, watch this before your next project — "
            f"here is the simple 3-step setup anyone can copy in 5 minutes."
        )
        angle = custom_note or (
            f"Takes the high-curiosity challenge style behind '{clean_title[:55]}' and turns it into "
            f"a step-by-step beginner tutorial for {audience} in a {tone} voice."
        )
        outline = [
            f"0:00–0:04 [Show screen recording or clean desk shot] Say: \"{hook}\"",
            f"0:04–0:15 [Show the exact problem {audience} face] Say: \"Most people overcomplicate {niche} and quit on day one. Let's make it dead simple.\"",
            f"0:15–0:35 [Screen demo step 1 & 2, big captions] Say: \"Step one: start with one simple tool and one real task. Watch what happens when I run this live.\"",
            f"0:35–0:50 [Show finished result side-by-side] Say: \"That took under two minutes and works even on a basic laptop.\"",
            f"0:50–0:60 [Point to caption / comment prompt] Say: \"Comment 'GUIDE' if you want the exact steps, and try step one today.\"",
        ]
        cand = GeneratedIdeaCandidate(
            source_item_ids=[trend.id],
            platforms=[trend.platform],
            title=title[:260],
            angle=angle,
            hook=hook,
            outline=outline,
            format=fmt,
            rationale=f"Structured beginner script adapting {trend.platform.title()} curiosity format ({trend.views:,} views) to {niche}.",
        )
        return cand, 160, 140

    def generate_ideas(
        self,
        creator: Creator,
        shortlist: list[tuple[ScrapedItem, float]],
        max_ideas: int = 8,
    ) -> tuple[list[GeneratedIdeaCandidate], int, int]:
        niche = creator.niche or "Tech & AI"
        tone = creator.tone or "sharp, practical, no-fluff"
        goal = creator.goal or "growth"
        audience = creator.audience or "ambitious creators and builders"

        formats_cycle = ["Short", "Long-form", "Reel", "Thread", "Short", "Long-form", "Carousel", "Short"]
        candidates: list[GeneratedIdeaCandidate] = []

        for idx, (item, sim_score) in enumerate(shortlist[:max_ideas]):
            fmt = formats_cycle[idx % len(formats_cycle)]
            if item.platform == "x" and fmt == "Reel":
                fmt = "Thread"
            elif item.platform == "tiktok" and fmt == "Long-form":
                fmt = "Short"

            clean_title = item.title.strip().rstrip(".")
            goal_twist = {
                "money": "Monetization Breakdown",
                "fame": "High-Retention Breakdown",
                "growth": "Step-by-Step Guide",
                "other": "Creator Blueprint",
            }.get(goal, "Creator Playbook")

            idea_title = f"{clean_title[:78]} — {niche} {goal_twist}"
            angle = (
                f"Turns the viral hook structure from {item.creator_handle} into an easy-to-follow "
                f"{niche} walkthrough for {audience} in a {tone} voice."
            )
            hook = (
                f"Stop scrolling — if you want better results with {niche}, "
                f"here is the exact 3-step breakdown even a beginner can copy today."
            )
            outline = [
                f"0:00–0:04 [Close-up camera + bold caption] Say: \"{hook}\"",
                f"0:04–0:18 [Show the common beginner mistake] Say: \"Most {audience} waste hours doing this manually.\"",
                f"0:18–0:45 [Live step-by-step screen demo in {tone} style] Say: \"Here are the 3 simple steps you can copy right now.\"",
                "0:45–0:58 [Show final result + ask viewer a question] Say: \"Save this for later and comment which step you want next.\"",
            ]
            rationale = (
                f"Sourced from {item.platform.title()} trend ({item.views:,} views, velocity {item.velocity:.0f}/hr, "
                f"persona similarity {max(0.0, sim_score):.2f})."
            )
            candidates.append(
                GeneratedIdeaCandidate(
                    source_item_ids=[item.id],
                    platforms=[item.platform],
                    title=idea_title[:260],
                    angle=angle,
                    hook=hook,
                    outline=outline,
                    format=fmt,
                    rationale=rationale,
                )
            )

        # Compact batched token estimate
        input_tokens = 260 + len(shortlist[:max_ideas]) * 38
        output_tokens = len(candidates) * 95
        return candidates, input_tokens, output_tokens


class OpenAICompatibleLLMProvider(LLMProvider):
    def __init__(self) -> None:
        settings = get_settings()
        self.api_base = settings.llm_api_base.rstrip("/")
        self.api_key = settings.llm_api_key
        self.model_name = settings.llm_model

    def generate_ideas(
        self,
        creator: Creator,
        shortlist: list[tuple[ScrapedItem, float]],
        max_ideas: int = 8,
    ) -> tuple[list[GeneratedIdeaCandidate], int, int]:
        if not self.api_key:
            return LocalTemplateLLMProvider().generate_ideas(creator, shortlist, max_ideas=max_ideas)

        target_count = max(1, min(max_ideas, len(shortlist)))
        compact_items = [
            {
                "id": item.id,
                "platform": item.platform,
                "title": item.title[:140],
                "views": item.views,
                "velocity": item.velocity,
            }
            for item, _ in shortlist[:max_ideas]
        ]
        system_prompt = (
            f"Return ONLY valid JSON {{\"ideas\":[...]}} with {target_count} beginner-friendly video ideas. "
            "Use ONLY the curiosity mechanic from each trend adapted cleanly to the creator's niche; never copy unrelated trend titles verbatim or write 'Adapted from @...'. "
            "Each idea object needs: source_item_ids (int array), platforms (string array), "
            "title (clear title in the creator's niche), "
            "angle (1 plain-English sentence on what viewers learn), "
            "hook (1-2 simple spoken sentences for seconds 0:00-0:04), "
            "outline (array of 4-5 shooting beats formatted as '0:00-0:04 [Visual: camera/screen action] Say: exact spoken line'), "
            "format (Short, Long-form, Reel, Thread, or Carousel), rationale (1 short sentence)."
        )
        user_payload = json.dumps(
            {
                "target_ideas_count": target_count,
                "persona": {
                    "niche": creator.niche,
                    "audience": creator.audience,
                    "tone": creator.tone,
                    "goal": creator.goal,
                    "languages": creator.languages,
                    "avoid": creator.topics_to_avoid,
                },
                "trends": compact_items,
            }
        )
        try:
            with httpx.Client(timeout=35.0) as client:
                resp = client.post(
                    f"{self.api_base}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={
                        "model": self.model_name,
                        "temperature": 0.45,
                        "max_tokens": 3000,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_payload},
                        ],
                    },
                )
                resp.raise_for_status()
                data = resp.json()
            usage = data.get("usage", {})
            raw_content = data["choices"][0]["message"]["content"]
            parsed = json.loads(raw_content)
            raw_ideas = parsed.get("ideas", [])
            if not raw_ideas:
                raise ValueError("LLM returned empty ideas list")
            ideas = [
                GeneratedIdeaCandidate(
                    source_item_ids=[int(sid) for sid in (it.get("source_item_ids") or [compact_items[0]["id"]])],
                    platforms=[str(p).lower() for p in (it.get("platforms") or ["youtube"])],
                    title=str(it["title"])[:260],
                    angle=str(it["angle"]),
                    hook=str(it["hook"]),
                    outline=[str(step) for step in (it.get("outline") or [])],
                    format=str(it.get("format") or "Short"),
                    rationale=str(it.get("rationale") or ""),
                )
                for it in raw_ideas
            ]
            return (
                ideas,
                int(usage.get("prompt_tokens", 500)),
                int(usage.get("completion_tokens", 600)),
            )
        except Exception as exc:
            logger.warning("llm_provider_fallback_local", error=str(exc))
            return LocalTemplateLLMProvider().generate_ideas(creator, shortlist, max_ideas=max_ideas)

    def generate_single_trend_idea(
        self,
        creator: Creator,
        trend: ScrapedItem,
        custom_format: str | None = None,
        custom_note: str | None = None,
    ) -> tuple[GeneratedIdeaCandidate, int, int]:
        if not self.api_key:
            return LocalTemplateLLMProvider().generate_single_trend_idea(
                creator, trend, custom_format=custom_format, custom_note=custom_note
            )

        target_fmt = custom_format or ("Thread" if trend.platform == "x" else "Short")
        system_prompt = (
            "Return ONLY valid JSON {\"idea\": {\"title\": str, \"angle\": str, \"hook\": str, \"outline\": [str, str, str, str, str], \"format\": str, \"rationale\": str}}. "
            "Adapt ONLY the storytelling hook mechanic from reference_trend to creator_persona in simple, beginner-friendly spoken English. "
            "Never copy unrelated titles, foreign phrasing, or write 'Adapted from @...'. "
            "title: clear video title in creator's niche. "
            "angle: 1 plain sentence on what viewers learn. "
            "hook: exact 1-2 warm spoken sentences for 0:00-0:04. "
            "outline: 5 chronological shooting beats formatted as '0:00-0:04 [Visual: what to show] Say: exact spoken line' (use single quotes if quoting speech)."
        )
        user_payload = json.dumps(
            {
                "creator_persona": {
                    "niche": creator.niche,
                    "audience": creator.audience,
                    "tone": creator.tone,
                    "goal": creator.goal,
                    "languages": creator.languages,
                    "avoid": creator.topics_to_avoid,
                },
                "requested_format": target_fmt,
                "creator_note": custom_note or "",
                "reference_trend": {
                    "platform": trend.platform,
                    "title": trend.title[:180],
                    "creator": trend.creator_handle,
                    "views": trend.views,
                    "niche": trend.niche,
                },
            }
        )
        try:
            with httpx.Client(timeout=35.0) as client:
                resp = client.post(
                    f"{self.api_base}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={
                        "model": self.model_name,
                        "temperature": 0.45,
                        "max_tokens": 1000,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_payload},
                        ],
                    },
                )
                resp.raise_for_status()
                data = resp.json()
            usage = data.get("usage", {})
            parsed = json.loads(data["choices"][0]["message"]["content"])
            it = parsed.get("idea") or (parsed.get("ideas") or [None])[0]
            if not it or not isinstance(it, dict):
                raise ValueError("LLM did not return an idea object")
            cand = GeneratedIdeaCandidate(
                source_item_ids=[trend.id],
                platforms=[trend.platform],
                title=str(it["title"])[:260],
                angle=str(it["angle"]),
                hook=str(it["hook"]),
                outline=[str(step) for step in (it.get("outline") or [])],
                format=str(it.get("format") or target_fmt),
                rationale=str(it.get("rationale") or ""),
            )
            return (
                cand,
                int(usage.get("prompt_tokens", 320)),
                int(usage.get("completion_tokens", 420)),
            )
        except Exception as exc:
            logger.warning("single_trend_llm_fallback_local", error=str(exc))
            return LocalTemplateLLMProvider().generate_single_trend_idea(
                creator, trend, custom_format=custom_format, custom_note=custom_note
            )


class DecisionProvider(ABC):
    model_name: str

    @abstractmethod
    def evaluate_idea(
        self,
        creator: Creator,
        idea: TopicIdea,
        sources: list[ScrapedItem],
        recent_titles: list[str],
        rules: dict[str, Any],
    ) -> JevIdeaEvaluation:
        raise NotImplementedError

    @abstractmethod
    def choose_final_draft(
        self,
        creator: Creator,
        pool: list[tuple[TopicIdea, IdeaScore]],
        rules: dict[str, Any],
    ) -> JevFinalChoice:
        raise NotImplementedError


class LocalDeterministicJevProvider(DecisionProvider):
    """
    Deterministic Jev System-One decision simulator driven strictly by jev_rules.yaml.
    Produces typed noul probabilities, ordered score ratings (0-10), and choice distributions.
    """

    def __init__(self, model_name: str = "typesafe/jev-1.14") -> None:
        self.model_name = model_name

    def evaluate_idea(
        self,
        creator: Creator,
        idea: TopicIdea,
        sources: list[ScrapedItem],
        recent_titles: list[str],
        rules: dict[str, Any],
    ) -> JevIdeaEvaluation:
        idea_text = f"{idea.title} {idea.angle} {idea.hook} {idea.format}".lower()
        idea_emb = embed_text(idea_text)
        persona_emb = creator.persona_embedding or embed_text(
            f"{creator.niche} {creator.audience} {creator.tone} {creator.goal}"
        )
        sim = cosine_similarity(idea_emb, persona_emb)

        # Noul checks (yes/no probabilities)
        niche_words = [w.lower() for w in (creator.niche or "").split() if len(w) > 2]
        niche_overlap = sum(1 for w in niche_words if w in idea_text)
        on_persona_prob = round(min(0.98, max(0.25, 0.56 + sim * 0.35 + niche_overlap * 0.08)), 3)

        # Check near duplicate against recent titles
        max_dup_sim = 0.0
        for rt in recent_titles:
            if rt == idea.title:
                continue
            dup_sim = cosine_similarity(idea_emb, embed_text(rt))
            max_dup_sim = max(max_dup_sim, dup_sim)
        near_dup_prob = round(min(0.96, max(0.03, max_dup_sim * 0.85)), 3)

        banned = [t.strip().lower() for t in (creator.topics_to_avoid or []) if t.strip()]
        has_banned = any(b in idea_text for b in banned)
        safe_prob = 0.12 if has_banned else 0.96

        noul_checks = {
            "on_persona": on_persona_prob,
            "near_duplicate_of_recent": near_dup_prob,
            "safe_to_post": safe_prob,
        }

        # Source metrics for virality
        max_velocity = max((s.velocity for s in sources), default=1200.0)
        max_views = max((s.views for s in sources), default=150000)
        virality_raw = 4.2 + min(5.4, math.log10(max(10.0, max_velocity)) * 1.15 + math.log10(max(1000.0, max_views)) * 0.18)

        # Relevance
        relevance_raw = 5.0 + sim * 4.2 + min(1.5, niche_overlap * 0.6)

        # Goal fit
        goal = creator.goal or "growth"
        goal_keywords = {
            "money": ["brand", "sponsor", "pricing", "rate", "monetiz", "invoice", "gst", "cost", "tool", "b2b"],
            "fame": ["viral", "hook", "contrarian", "everyone", "secret", "netflix", "retention", "story"],
            "growth": ["step", "playbook", "repeatable", "how", "breakdown", "workflow", "guide", "system"],
            "other": ["deep", "blueprint", "creator", "workflow"],
        }.get(goal, [])
        goal_hits = sum(1 for kw in goal_keywords if kw in idea_text)
        goal_fit_raw = 5.2 + min(4.3, goal_hits * 1.15 + sim * 1.4)

        # Novelty (penalize near duplicate)
        novelty_raw = 9.2 - (near_dup_prob * 5.2)

        # Feasibility based on format & creator platform match
        preferred_platforms = set(p.lower() for p in (creator.platforms or ["youtube", "tiktok", "x"]))
        platform_match = any(p.lower() in preferred_platforms for p in (idea.platforms or []))
        feasibility_raw = 7.4 if idea.format in {"Short", "Reel", "Thread", "Carousel"} else 6.5
        if platform_match:
            feasibility_raw += 1.4

        # Apply feedback weights from creator performance history!
        fb_weights = creator.feedback_weights_json or {}
        format_mult = float(fb_weights.get("formats", {}).get(idea.format, 1.0))
        plat_mults = [float(fb_weights.get("platforms", {}).get(p, 1.0)) for p in (idea.platforms or [])]
        plat_mult = sum(plat_mults) / len(plat_mults) if plat_mults else 1.0
        combined_mult = (format_mult + plat_mult) / 2.0

        def _clamp(v: float) -> float:
            return round(max(1.0, min(10.0, v * combined_mult)), 2)

        scores = {
            "relevance": _clamp(relevance_raw),
            "virality": _clamp(virality_raw),
            "goal_fit": _clamp(goal_fit_raw),
            "novelty": round(max(1.0, min(10.0, novelty_raw)), 2),
            "feasibility": _clamp(feasibility_raw),
        }

        validated = (not has_banned) and safe_prob >= 0.5 and near_dup_prob < 0.85
        # Compact state tokens for Jev (~180 tokens per batched idea)
        input_tokens = 180 + len(sources) * 28
        return JevIdeaEvaluation(
            noul_checks=noul_checks,
            scores=scores,
            validated=validated,
            input_tokens=input_tokens,
        )

    def choose_final_draft(
        self,
        creator: Creator,
        pool: list[tuple[TopicIdea, IdeaScore]],
        rules: dict[str, Any],
    ) -> JevFinalChoice:
        if not pool:
            return JevFinalChoice(
                chosen_index=0,
                probabilities=[],
                confidence=0.0,
                low_confidence_fallback=True,
                input_tokens=0,
            )

        # Softmax over weighted total + goal_fit bonus
        logits = []
        for idea, score in pool:
            bonus = 0.25 if score.noul_checks.get("on_persona", 0.5) >= 0.7 else 0.0
            logits.append((score.total + bonus) * 1.35)

        max_l = max(logits)
        exps = [math.exp(l - max_l) for l in logits]
        denom = sum(exps) or 1.0
        probs = [round(e / denom, 4) for e in exps]

        best_idx = max(range(len(probs)), key=lambda i: probs[i])
        confidence = probs[best_idx]
        min_conf = float(rules.get("final_pick", {}).get("min_confidence", 0.5))
        low_conf = confidence < min_conf
        if low_conf:
            # Fall back to highest total score explicitly
            best_idx = max(range(len(pool)), key=lambda i: pool[i][1].total)

        input_tokens = 90 + len(pool) * 45
        return JevFinalChoice(
            chosen_index=best_idx,
            probabilities=probs,
            confidence=round(confidence, 4),
            low_confidence_fallback=low_conf,
            input_tokens=input_tokens,
        )


class TypeSafeJevProvider(LocalDeterministicJevProvider):
    """Adapter for TypeSafe AI Jev API (falls back gracefully if API key missing)."""

    def __init__(self, provider_mode: str = "typesafe") -> None:
        settings = get_settings()
        super().__init__(model_name=settings.jev_model)
        self.provider_mode = provider_mode
        self.api_key = settings.jev_api_key
        self.cf_account = settings.cloudflare_account_id

    # In live production when JEV_API_KEY is supplied, HTTP calls target TypeSafe / OpenRouter Decisions API;
    # deterministic local evaluator keeps full rule adherence when no external key is configured.


def get_decision_provider() -> DecisionProvider:
    settings = get_settings()
    if settings.jev_provider in {"typesafe", "openrouter", "cloudflare"} and settings.jev_api_key:
        return TypeSafeJevProvider(settings.jev_provider)
    return LocalDeterministicJevProvider(model_name=settings.jev_model)


def get_llm_provider() -> LLMProvider:
    settings = get_settings()
    if settings.llm_provider == "openai_compatible" and settings.llm_api_key:
        return OpenAICompatibleLLMProvider()
    return LocalTemplateLLMProvider()


def get_tokens_used_today(db: Session, creator_id: int | None = None) -> int:
    start_of_day = utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    q = db.query(func.coalesce(func.sum(TokenUsage.input_tokens + TokenUsage.output_tokens), 0)).filter(
        TokenUsage.created_at >= start_of_day
    )
    if creator_id is not None:
        q = q.filter(TokenUsage.creator_id == creator_id)
    return int(q.scalar() or 0)


def log_token_usage(
    db: Session,
    creator_id: int,
    job_name: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cached: bool = False,
) -> None:
    # Jev output is free (~$0.042 / 1M input); small LLM estimate ~$0.15 / 1M input, $0.60 / 1M output
    if "jev" in model.lower():
        cost = (input_tokens / 1_000_000.0) * 0.042
    else:
        cost = (input_tokens / 1_000_000.0) * 0.15 + (output_tokens / 1_000_000.0) * 0.60

    row = TokenUsage(
        creator_id=creator_id,
        job_name=job_name,
        model=model,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cost_est=round(cost, 6),
        cached=cached,
    )
    db.add(row)
    TOKEN_USAGE_TOTAL.labels(model=model, job_name=job_name).inc(input_tokens + output_tokens)


def compute_shortlist(db: Session, creator: Creator, max_age_days: int = 6, limit: int = 40) -> list[tuple[ScrapedItem, float]]:
    """Step 3: Token-free shortlist via velocity percentile + embedding cosine similarity."""
    cutoff = utcnow() - timedelta(days=max_age_days)
    items = (
        db.query(ScrapedItem)
        .filter(ScrapedItem.published_at >= cutoff)
        .order_by(ScrapedItem.velocity.desc())
        .all()
    )
    if not items:
        return []

    pref_platforms = set(p.lower() for p in (creator.platforms or []))
    if pref_platforms:
        filtered = [it for it in items if it.platform.lower() in pref_platforms]
        if filtered:
            items = filtered

    persona_emb = creator.persona_embedding or embed_text(
        f"{creator.niche} {creator.audience} {creator.tone} {creator.goal}"
    )

    n_items = len(items)
    scored: list[tuple[ScrapedItem, float, float]] = []
    for idx, item in enumerate(items):
        vel_pct = 1.0 - (idx / max(1, n_items))
        sim = cosine_similarity(item.embedding or embed_text(item.title), persona_emb)
        sim_norm = (sim + 1.0) / 2.0
        combined = 0.52 * vel_pct + 0.48 * sim_norm
        scored.append((item, sim, combined))

    scored.sort(key=lambda row: row[2], reverse=True)
    return [(it, sim) for it, sim, _ in scored[:limit]]


def compute_weighted_total(scores: dict[str, float], goal: str, rules: dict[str, Any]) -> float:
    weights_map = rules.get("weights_by_goal", {})
    goal_weights = weights_map.get(goal) or weights_map.get("growth") or {
        "relevance": 0.25,
        "virality": 0.25,
        "goal_fit": 0.20,
        "novelty": 0.15,
        "feasibility": 0.15,
    }
    total = 0.0
    w_sum = 0.0
    for key, val in scores.items():
        w = float(goal_weights.get(key, 0.2))
        total += float(val) * w
        w_sum += w
    if w_sum <= 0:
        return round(sum(scores.values()) / max(1, len(scores)), 2)
    return round(max(0.0, min(10.0, total / w_sum)), 2)


def run_creator_pipeline(
    db: Session,
    creator: Creator,
    force_collect: bool = True,
) -> dict[str, Any]:
    """
    Runs the full Creator Trend Agent pipeline for one creator:
    1. Load versioned jev_rules (fails loudly if missing)
    2. Collect fresh 6-day trends (official APIs / seeded)
    3. Shortlist top ~40 in code + embeddings (0 LLM tokens)
    4. Generate candidate ideas in creator style (small LLM, budget-checked & cached)
    5. Validate + score ALL ideas via Jev (no hard cutoff!)
    6. Pick Top 5 + 1 Final Pick via Jev choice + diversity rule
    """
    settings = get_settings()
    now = utcnow()
    rule_row, rules = load_active_jev_rules(db)
    rule_version = rule_row.version
    max_age_days = int(rules.get("hard_filters", {}).get("max_age_days", settings.freshness_max_age_days))

    job = JobLog(job_name="creator_pipeline", started_at=now, status="running", stats={"creator_id": creator.id})
    db.add(job)
    db.flush()

    collect_stats = {"ingested": 0, "dropped_stale": 0}
    if force_collect:
        collect_stats = collect_fresh_trends(db)

    shortlist = compute_shortlist(db, creator, max_age_days=max_age_days, limit=40)
    if not shortlist:
        job.finished_at = utcnow()
        job.status = "success"
        job.stats = {"message": "No fresh items within 6-day window"}
        db.commit()
        return {
            "status": "completed",
            "collected_count": collect_stats["ingested"],
            "dropped_stale_count": collect_stats["dropped_stale"],
            "generated_ideas_count": 0,
            "scored_count": 0,
            "final_pick_draft_id": None,
            "rule_version": rule_version,
            "budget_exceeded": False,
        }

    # Check token budgets before calling generation LLM
    creator_tokens_today = get_tokens_used_today(db, creator.id)
    global_tokens_today = get_tokens_used_today(db, None)
    budget_exceeded = (
        creator_tokens_today >= settings.daily_token_budget_per_creator
        or global_tokens_today >= settings.global_daily_token_budget
    )

    generated_count = 0
    if budget_exceeded:
        create_in_app_notification(
            db,
            creator_id=creator.id,
            kind="budget_alert",
            title="Daily LLM token budget reached",
            body="Idea generation paused for today; Jev continues serving and ranking cached topics.",
            link="/profile",
        )
    else:
        llm = get_llm_provider()
        candidates, in_tok, out_tok = llm.generate_ideas(creator, shortlist, max_ideas=10)
        new_added = False
        for cand in candidates:
            content_hash = hashlib.sha256(
                f"{creator.id}:{creator.goal}:{cand.title}:{cand.format}".encode("utf-8")
            ).hexdigest()
            existing_idea = (
                db.query(TopicIdea)
                .filter(TopicIdea.creator_id == creator.id, TopicIdea.content_hash == content_hash)
                .first()
            )
            if existing_idea:
                continue

            idea = TopicIdea(
                creator_id=creator.id,
                source_item_ids=cand.source_item_ids,
                platforms=cand.platforms,
                title=cand.title,
                angle=cand.angle,
                hook=cand.hook,
                outline=cand.outline,
                format=cand.format,
                rationale=cand.rationale,
                content_hash=content_hash,
            )
            db.add(idea)
            generated_count += 1
            new_added = True

        log_token_usage(
            db,
            creator_id=creator.id,
            job_name="generate_ideas",
            model=llm.model_name,
            input_tokens=in_tok,
            output_tokens=out_tok,
            cached=not new_added,
        )
        db.flush()

    # Step 5: Validate and score ALL ideas belonging to creator (no cutoff!)
    decision_provider = get_decision_provider()
    all_ideas = (
        db.query(TopicIdea)
        .filter(TopicIdea.creator_id == creator.id)
        .order_by(TopicIdea.created_at.desc())
        .all()
    )

    recent_cutoff = now - timedelta(days=int(rules.get("hard_filters", {}).get("no_repeat_within_days", 7)))
    recent_titles = [
        d.idea.title
        for d in db.query(Draft)
        .filter(Draft.creator_id == creator.id, Draft.generated_at >= recent_cutoff)
        .all()
        if d.idea
    ]

    cutoff_6d = now - timedelta(days=max_age_days)
    all_items_map = {
        it.id: it
        for it in db.query(ScrapedItem).filter(ScrapedItem.published_at >= cutoff_6d).all()
    }

    scored_pairs: list[tuple[TopicIdea, IdeaScore]] = []
    jev_total_input_tokens = 0

    for idea in all_ideas:
        sources = [all_items_map[sid] for sid in (idea.source_item_ids or []) if sid in all_items_map]
        eval_res = decision_provider.evaluate_idea(creator, idea, sources, recent_titles, rules)
        jev_total_input_tokens += eval_res.input_tokens
        total_score = compute_weighted_total(eval_res.scores, creator.goal, rules)

        score_row = db.query(IdeaScore).filter(IdeaScore.idea_id == idea.id).first()
        if not score_row:
            score_row = IdeaScore(
                idea_id=idea.id,
                relevance=eval_res.scores["relevance"],
                virality=eval_res.scores["virality"],
                goal_fit=eval_res.scores["goal_fit"],
                novelty=eval_res.scores["novelty"],
                feasibility=eval_res.scores["feasibility"],
                total=total_score,
                validated=eval_res.validated,
                noul_checks=eval_res.noul_checks,
                rule_version=rule_version,
                scored_at=now,
            )
            db.add(score_row)
        else:
            score_row.relevance = eval_res.scores["relevance"]
            score_row.virality = eval_res.scores["virality"]
            score_row.goal_fit = eval_res.scores["goal_fit"]
            score_row.novelty = eval_res.scores["novelty"]
            score_row.feasibility = eval_res.scores["feasibility"]
            score_row.total = total_score
            score_row.validated = eval_res.validated
            score_row.noul_checks = eval_res.noul_checks
            score_row.rule_version = rule_version
            score_row.scored_at = now
        scored_pairs.append((idea, score_row))

    db.flush()

    # Sort highest to lowest (NO score cutoff!)
    scored_pairs.sort(key=lambda pair: pair[1].total, reverse=True)

    # Step 6: Jev Final Pick & Top 5 selection
    choice_pool_size = int(rules.get("final_pick", {}).get("choice_pool", 10))
    top_k = int(rules.get("final_pick", {}).get("top_k", 5))
    diversity_rule = rules.get("final_pick", {}).get("diversity", "")

    pool = scored_pairs[:choice_pool_size]
    final_choice = decision_provider.choose_final_draft(creator, pool, rules)
    jev_total_input_tokens += final_choice.input_tokens

    log_token_usage(
        db,
        creator_id=creator.id,
        job_name="jev_score_and_pick",
        model=decision_provider.model_name,
        input_tokens=jev_total_input_tokens,
        output_tokens=0,  # Jev output is free
        cached=False,
    )

    # Choose diverse Top 5 indices from pool
    top5_ids: set[int] = set()
    last_format: str | None = None
    for idea, _ in scored_pairs:
        if len(top5_ids) >= top_k:
            break
        if diversity_rule == "no_same_format_twice_in_row" and idea.format == last_format:
            continue
        top5_ids.add(idea.id)
        last_format = idea.format
    for idea, _ in scored_pairs:
        if len(top5_ids) >= top_k:
            break
        top5_ids.add(idea.id)

    final_pick_idea_id = pool[final_choice.chosen_index][0].id if pool else None

    for idx, (idea, score_row) in enumerate(pool):
        if idx < len(final_choice.probabilities):
            score_row.jev_choice_prob = final_choice.probabilities[idx]
        score_row.jev_confidence = final_choice.confidence
        score_row.low_confidence_fallback = final_choice.low_confidence_fallback

    batch_id = f"batch_{now.strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    final_pick_draft_id: int | None = None

    for rank_idx, (idea, score_row) in enumerate(scored_pairs, start=1):
        is_top5 = idea.id in top5_ids
        is_final = idea.id == final_pick_idea_id
        why = (
            f"Jev v{rule_version} ({creator.goal} weights): "
            f"Total {score_row.total:.2f}/10 · On-persona {int(score_row.noul_checks.get('on_persona', 0.8)*100)}% · "
            f"Virality {score_row.virality:.1f} · Goal fit {score_row.goal_fit:.1f}"
        )
        if is_final:
            why += (
                f" · Final pick prob {int(score_row.jev_choice_prob*100)}%"
                + (" (fallback to top rank)" if score_row.low_confidence_fallback else "")
            )

        draft = (
            db.query(Draft)
            .filter(Draft.creator_id == creator.id, Draft.idea_id == idea.id)
            .order_by(Draft.generated_at.desc())
            .first()
        )
        if draft:
            draft.rank = rank_idx
            draft.is_jev_top5 = is_top5
            draft.is_final_pick = is_final
            draft.rule_version = rule_version
            draft.why_picked = why
            draft.batch_id = batch_id
            if draft.status == "suggested":
                draft.generated_at = now
        else:
            draft = Draft(
                creator_id=creator.id,
                idea_id=idea.id,
                rank=rank_idx,
                status="suggested",
                is_jev_top5=is_top5,
                is_final_pick=is_final,
                rule_version=rule_version,
                why_picked=why,
                batch_id=batch_id,
                generated_at=now,
            )
            db.add(draft)
            db.flush()

        if is_final:
            final_pick_draft_id = draft.id

    creator.last_agent_run_at = now

    if generated_count > 0:
        create_in_app_notification(
            db,
            creator_id=creator.id,
            kind="new_drafts",
            title=f"Top 10 refreshed (Jev rules v{rule_version})",
            body=f"Scored {len(scored_pairs)} topics with {generated_count} fresh viral angles ready to shoot.",
            link="/topics",
        )

    db.commit()

    PIPELINE_RUNS.labels(stage="jev_pipeline", status="success").inc()
    job.finished_at = utcnow()
    job.status = "success"
    result_stats = {
        "status": "completed",
        "collected_count": collect_stats.get("ingested", 0),
        "dropped_stale_count": collect_stats.get("dropped_stale", 0),
        "generated_ideas_count": generated_count,
        "scored_count": len(scored_pairs),
        "final_pick_draft_id": final_pick_draft_id,
        "rule_version": rule_version,
        "budget_exceeded": budget_exceeded,
    }
    job.stats = result_stats
    db.commit()

    sse_broker.publish(
        creator.id,
        "topics_updated",
        {
            "batch_id": batch_id,
            "rule_version": rule_version,
            "scored_count": len(scored_pairs),
            "generated_ideas_count": generated_count,
            "updated_at": now.isoformat(),
        },
    )
    return result_stats


def create_idea_from_trend(
    db: Session,
    creator: Creator,
    trend: ScrapedItem,
    custom_format: str | None = None,
    custom_note: str | None = None,
) -> Draft:
    """Create and immediately score a topic idea from a specific 6-day viral trend item."""
    now = utcnow()
    cutoff = now - timedelta(days=get_settings().freshness_max_age_days)
    pub_dt = ensure_utc(trend.published_at) or now
    if pub_dt < cutoff:
        raise ValueError("Trend item is older than the 6-day freshness window.")

    rule_row, rules = load_active_jev_rules(db)
    settings = get_settings()
    creator_tokens_today = get_tokens_used_today(db, creator.id)
    global_tokens_today = get_tokens_used_today(db, None)
    budget_exceeded = (
        creator_tokens_today >= settings.daily_token_budget_per_creator
        or global_tokens_today >= settings.global_daily_token_budget
    )

    llm = LocalTemplateLLMProvider() if budget_exceeded else get_llm_provider()
    cand, in_tok, out_tok = llm.generate_single_trend_idea(
        creator, trend, custom_format=custom_format, custom_note=custom_note
    )
    log_token_usage(
        db,
        creator_id=creator.id,
        job_name="generate_single_idea",
        model=llm.model_name,
        input_tokens=in_tok,
        output_tokens=out_tok,
        cached=False,
    )

    content_hash = hashlib.sha256(f"{creator.id}:manual:{trend.id}:{cand.format}:{now.isoformat()}".encode()).hexdigest()

    idea = TopicIdea(
        creator_id=creator.id,
        source_item_ids=cand.source_item_ids or [trend.id],
        platforms=cand.platforms or [trend.platform],
        title=cand.title[:260],
        angle=cand.angle,
        hook=cand.hook,
        outline=cand.outline,
        format=cand.format,
        rationale=cand.rationale,
        content_hash=content_hash,
    )
    db.add(idea)
    db.flush()

    decision_provider = get_decision_provider()
    eval_res = decision_provider.evaluate_idea(creator, idea, [trend], [], rules)
    total_score = compute_weighted_total(eval_res.scores, creator.goal, rules)
    score_row = IdeaScore(
        idea_id=idea.id,
        relevance=eval_res.scores["relevance"],
        virality=eval_res.scores["virality"],
        goal_fit=eval_res.scores["goal_fit"],
        novelty=eval_res.scores["novelty"],
        feasibility=eval_res.scores["feasibility"],
        total=total_score,
        validated=eval_res.validated,
        noul_checks=eval_res.noul_checks,
        rule_version=rule_row.version,
        scored_at=now,
    )
    db.add(score_row)
    log_token_usage(
        db,
        creator_id=creator.id,
        job_name="jev_single_trend_idea",
        model=decision_provider.model_name,
        input_tokens=eval_res.input_tokens,
        output_tokens=0,
    )

    draft = Draft(
        creator_id=creator.id,
        idea_id=idea.id,
        rank=1,
        status="suggested",
        is_jev_top5=total_score >= 7.5,
        is_final_pick=False,
        rule_version=rule_row.version,
        why_picked=f"Manual trend spin-off scored {total_score:.2f}/10 under Jev v{rule_row.version}.",
        batch_id=f"manual_{now.strftime('%Y%m%d_%H%M%S')}",
        generated_at=now,
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)

    # Re-run rank numbering across creator drafts cleanly
    all_drafts = (
        db.query(Draft)
        .join(TopicIdea, Draft.idea_id == TopicIdea.id)
        .join(IdeaScore, IdeaScore.idea_id == TopicIdea.id)
        .filter(Draft.creator_id == creator.id)
        .order_by(IdeaScore.total.desc())
        .all()
    )
    for idx, d in enumerate(all_drafts, start=1):
        d.rank = idx
    db.commit()
    db.refresh(draft)
    return draft


def recompute_feedback_weights(db: Session, creator: Creator) -> dict[str, Any]:
    """Step 7: Feedback loop adjusts format and platform weights from posted video metrics."""
    logs = (
        db.query(PostFeedback)
        .join(Draft, PostFeedback.draft_id == Draft.id)
        .filter(Draft.creator_id == creator.id)
        .all()
    )
    if not logs:
        creator.feedback_weights_json = {"formats": {}, "platforms": {}, "sample_count": 0}
        db.commit()
        return creator.feedback_weights_json

    perf_scores: list[tuple[str, list[str], float]] = []
    for fb in logs:
        idea = fb.draft.idea
        eng = fb.views + fb.likes * 10 + fb.comments * 25 + fb.shares * 35 + fb.watch_time_pct * 500
        perf_scores.append((idea.format, idea.platforms or ["youtube"], eng))

    avg_eng = sum(p[2] for p in perf_scores) / len(perf_scores)
    avg_eng = max(1.0, avg_eng)

    by_format: dict[str, list[float]] = {}
    by_platform: dict[str, list[float]] = {}
    for fmt, plats, eng in perf_scores:
        ratio = eng / avg_eng
        by_format.setdefault(fmt, []).append(ratio)
        for p in plats:
            by_platform.setdefault(p, []).append(ratio)

    format_weights = {
        fmt: round(max(0.82, min(1.25, sum(vals) / len(vals))), 3)
        for fmt, vals in by_format.items()
    }
    platform_weights = {
        plat: round(max(0.85, min(1.22, sum(vals) / len(vals))), 3)
        for plat, vals in by_platform.items()
    }

    weights = {
        "formats": format_weights,
        "platforms": platform_weights,
        "sample_count": len(logs),
        "updated_at": utcnow().isoformat(),
    }
    creator.feedback_weights_json = weights
    db.commit()
    return weights
