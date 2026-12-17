from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import ACTIVE_TRENDS_GAUGE, PIPELINE_RUNS, get_logger
from app.core.time import ensure_utc, utcnow
from app.db.models import JobLog, PlatformSource, ScrapedItem
from app.services.embeddings import embed_text

logger = get_logger("collectors")


@dataclass
class RawTrendCandidate:
    platform: str
    external_id: str
    url: str
    title: str
    creator_handle: str
    niche: str
    views: int
    likes: int
    comments: int
    shares: int
    published_at: datetime
    region: str
    raw: dict[str, Any]


class PlatformQuotaTracker:
    """Tracks daily API quota per platform in PostgreSQL/SQLite."""

    @staticmethod
    def ensure_source(db: Session, platform: str, collector_class: str, enabled: bool, daily_limit: int) -> PlatformSource:
        src = db.query(PlatformSource).filter(PlatformSource.platform == platform).first()
        today = utcnow().date()
        if not src:
            src = PlatformSource(
                platform=platform,
                collector_class=collector_class,
                enabled=enabled,
                quota_used_today=0,
                quota_daily_limit=daily_limit,
                quota_reset_date=today,
            )
            db.add(src)
            db.flush()
        else:
            if src.quota_reset_date < today:
                src.quota_used_today = 0
                src.quota_reset_date = today
        return src

    @staticmethod
    def consume(db: Session, src: PlatformSource, cost: int) -> bool:
        today = utcnow().date()
        if src.quota_reset_date < today:
            src.quota_used_today = 0
            src.quota_reset_date = today
        if src.quota_used_today + cost > src.quota_daily_limit:
            return False
        src.quota_used_today += cost
        src.last_run_at = utcnow()
        return True


class Collector(ABC):
    platform: str
    quota_cost_per_run: int = 10

    @abstractmethod
    def fetch_candidates(self) -> list[RawTrendCandidate]:
        raise NotImplementedError


def _seeded_youtube_candidates(now: datetime) -> list[RawTrendCandidate]:
    return [
        RawTrendCandidate(
            platform="youtube",
            external_id="yt_vid_ai_workflow_01",
            url="https://youtube.com/watch?v=yt_vid_ai_workflow_01",
            title="I Replaced My Editing Team With Local AI Agents for 7 Days (Real Cost Breakdown)",
            creator_handle="@DevonBuilds",
            niche="Tech & AI",
            views=842000,
            likes=54200,
            comments=3190,
            shares=8900,
            published_at=now - timedelta(hours=18),
            region="US",
            raw={"category": "Science & Technology", "duration_sec": 745},
        ),
        RawTrendCandidate(
            platform="youtube",
            external_id="yt_vid_sponsor_pricing_02",
            url="https://youtube.com/watch?v=yt_vid_sponsor_pricing_02",
            title="Why Brands Pay Micro-Creators 3x More When You Pitch Usage Rights Like This",
            creator_handle="@AriaScale",
            niche="Creator Economy",
            views=394000,
            likes=29800,
            comments=2140,
            shares=6400,
            published_at=now - timedelta(days=1, hours=14),
            region="US",
            raw={"category": "Education", "duration_sec": 620},
        ),
        RawTrendCandidate(
            platform="youtube",
            external_id="yt_vid_camera_desk_03",
            url="https://youtube.com/watch?v=yt_vid_camera_desk_03",
            title="The $390 Solo Studio Setup That Looks Like a Netflix Documentary",
            creator_handle="@NikhilFrames",
            niche="Tech & AI",
            views=618000,
            likes=48900,
            comments=1850,
            shares=7200,
            published_at=now - timedelta(days=2, hours=8),
            region="IN",
            raw={"category": "Howto & Style", "duration_sec": 540},
        ),
        RawTrendCandidate(
            platform="youtube",
            external_id="yt_vid_short_retention_04",
            url="https://youtube.com/watch?v=yt_vid_short_retention_04",
            title="Stop Starting Videos With 'Hey Guys' — The 2.5-Second Retention Fix",
            creator_handle="@CutCraftLab",
            niche="Creator Economy",
            views=1120000,
            likes=91000,
            comments=4100,
            shares=14200,
            published_at=now - timedelta(days=3, hours=5),
            region="US",
            raw={"category": "Education", "duration_sec": 58},
        ),
        RawTrendCandidate(
            platform="youtube",
            external_id="yt_vid_voice_clone_05",
            url="https://youtube.com/watch?v=yt_vid_voice_clone_05",
            title="Testing 5 Open-Source Video Tools That Run Offline on a Laptop",
            creator_handle="@ByteBench",
            niche="Tech & AI",
            views=505000,
            likes=33400,
            comments=2420,
            shares=5100,
            published_at=now - timedelta(days=4, hours=11),
            region="GB",
            raw={"category": "Science & Technology", "duration_sec": 890},
        ),
        RawTrendCandidate(
            platform="youtube",
            external_id="yt_vid_finance_gst_06",
            url="https://youtube.com/watch?v=yt_vid_finance_gst_06",
            title="How Indian Tech Creators Invoice International & Local Brand Deals Cleanly",
            creator_handle="@FinCreatorHQ",
            niche="Creator Economy",
            views=286000,
            likes=19200,
            comments=1680,
            shares=4800,
            published_at=now - timedelta(days=5, hours=3),
            region="IN",
            raw={"category": "Education", "duration_sec": 680},
        ),
        # Deliberately > 6 days old to verify strict ingest freshness drop
        RawTrendCandidate(
            platform="youtube",
            external_id="yt_vid_stale_07",
            url="https://youtube.com/watch?v=yt_vid_stale_07",
            title="Old Algorithm Trend From 9 Days Ago (Should Be Dropped)",
            creator_handle="@OldNewsChannel",
            niche="Tech & AI",
            views=980000,
            likes=45000,
            comments=2000,
            shares=1900,
            published_at=now - timedelta(days=9),
            region="US",
            raw={"category": "Education", "duration_sec": 410},
        ),
    ]


def _seeded_tiktok_candidates(now: datetime) -> list[RawTrendCandidate]:
    return [
        RawTrendCandidate(
            platform="tiktok",
            external_id="tt_vid_hook_split_01",
            url="https://tiktok.com/@editpulse/video/tt_vid_hook_split_01",
            title="3-second split-screen hook comparing cheap vs flagship mic with live waveform",
            creator_handle="@editpulse",
            niche="Tech & AI",
            views=1450000,
            likes=184000,
            comments=5200,
            shares=29100,
            published_at=now - timedelta(hours=11),
            region="US",
            raw={"format": "Short", "sound": "original_studio_beat"},
        ),
        RawTrendCandidate(
            platform="tiktok",
            external_id="tt_vid_brand_ratecard_02",
            url="https://tiktok.com/@creatorledger/video/tt_vid_brand_ratecard_02",
            title="POV: Brand asks for 'quick reel + whitelisting' so you open the rate card calculator",
            creator_handle="@creatorledger",
            niche="Creator Economy",
            views=730000,
            likes=88000,
            comments=3100,
            shares=17400,
            published_at=now - timedelta(days=1, hours=6),
            region="US",
            raw={"format": "Short"},
        ),
        RawTrendCandidate(
            platform="tiktok",
            external_id="tt_vid_ai_broll_03",
            url="https://tiktok.com/@frameloop/video/tt_vid_ai_broll_03",
            title="Turn one voice memo into a pacing-locked B-roll storyboard in 90 seconds",
            creator_handle="@frameloop",
            niche="Tech & AI",
            views=965000,
            likes=112000,
            comments=2950,
            shares=21300,
            published_at=now - timedelta(days=2, hours=19),
            region="CA",
            raw={"format": "Short"},
        ),
        RawTrendCandidate(
            platform="tiktok",
            external_id="tt_vid_desk_reset_04",
            url="https://tiktok.com/@minimalrig/video/tt_vid_desk_reset_04",
            title="Why vertical creators are ditching RGB lights for one warm key light",
            creator_handle="@minimalrig",
            niche="Lifestyle",
            views=520000,
            likes=61000,
            comments=1420,
            shares=7900,
            published_at=now - timedelta(days=4, hours=4),
            region="GB",
            raw={"format": "Short"},
        ),
        RawTrendCandidate(
            platform="tiktok",
            external_id="tt_vid_stale_05",
            url="https://tiktok.com/@staleclip/video/tt_vid_stale_05",
            title="Eight-day-old viral sound test (Must be excluded by 6-day filter)",
            creator_handle="@staleclip",
            niche="Tech & AI",
            views=2100000,
            likes=190000,
            comments=4000,
            shares=15000,
            published_at=now - timedelta(days=8),
            region="US",
            raw={"format": "Short"},
        ),
    ]


def _seeded_x_candidates(now: datetime) -> list[RawTrendCandidate]:
    return [
        RawTrendCandidate(
            platform="x",
            external_id="x_post_decision_models_01",
            url="https://x.com/builderbrief/status/x_post_decision_models_01",
            title="Why decision models beat giant chat LLMs for daily ranking pipelines (70ms latency, tiny cost)",
            creator_handle="@builderbrief",
            niche="Tech & AI",
            views=412000,
            likes=14900,
            comments=890,
            shares=3420,
            published_at=now - timedelta(hours=7),
            region="US",
            raw={"type": "Thread"},
        ),
        RawTrendCandidate(
            platform="x",
            external_id="x_post_net40_terms_02",
            url="https://x.com/sponsordesk/status/x_post_net40_terms_02",
            title="Creator cash-flow reality check: 62% of delayed brand invoices are Net-40+ without auto-reminders",
            creator_handle="@sponsordesk",
            niche="Creator Economy",
            views=318000,
            likes=11200,
            comments=740,
            shares=2890,
            published_at=now - timedelta(days=1, hours=20),
            region="US",
            raw={"type": "Thread"},
        ),
        RawTrendCandidate(
            platform="x",
            external_id="x_post_script_teardown_03",
            url="https://x.com/hookarchive/status/x_post_script_teardown_03",
            title="Teardown of 12 viral tech explainers: the exact 4-beat opening line they all shared this week",
            creator_handle="@hookarchive",
            niche="Tech & AI",
            views=589000,
            likes=22400,
            comments=1120,
            shares=5610,
            published_at=now - timedelta(days=3, hours=2),
            region="US",
            raw={"type": "Thread"},
        ),
        RawTrendCandidate(
            platform="x",
            external_id="x_post_indiatech_04",
            url="https://x.com/blrfounders/status/x_post_indiatech_04",
            title="B2B SaaS tools are quietly shifting budget from paid search to mid-sized technical creators",
            creator_handle="@blrfounders",
            niche="Creator Economy",
            views=245000,
            likes=9300,
            comments=530,
            shares=1980,
            published_at=now - timedelta(days=5, hours=12),
            region="IN",
            raw={"type": "Thread"},
        ),
    ]


class YouTubeCollector(Collector):
    platform = "youtube"
    quota_cost_per_run = 25

    def fetch_candidates(self) -> list[RawTrendCandidate]:
        settings = get_settings()
        now = utcnow()
        is_prod = settings.app_env.lower() == "production"
        if not settings.youtube_api_key:
            if is_prod:
                logger.warning("youtube_api_key_missing_in_production")
                return []
            return _seeded_youtube_candidates(now)

        # Official YouTube Data API v3: videos.list?chart=mostPopular
        url = "https://www.googleapis.com/youtube/v3/videos"
        params = {
            "part": "snippet,statistics",
            "chart": "mostPopular",
            "regionCode": "US",
            "maxResults": 25,
            "key": settings.youtube_api_key,
        }
        try:
            with httpx.Client(timeout=12.0) as client:
                resp = client.get(url, params=params)
                resp.raise_for_status()
                payload = resp.json()
            results: list[RawTrendCandidate] = []
            for item in payload.get("items", []):
                snip = item.get("snippet", {})
                stats = item.get("statistics", {})
                pub_str = snip.get("publishedAt")
                pub_dt = datetime.fromisoformat(pub_str.replace("Z", "+00:00")) if pub_str else now
                results.append(
                    RawTrendCandidate(
                        platform="youtube",
                        external_id=item["id"],
                        url=f"https://www.youtube.com/watch?v={item['id']}",
                        title=snip.get("title", "Untitled"),
                        creator_handle=f"@{snip.get('channelTitle', 'creator').replace(' ', '')}",
                        niche=snip.get("categoryId", "Tech & AI"),
                        views=int(stats.get("viewCount", 0)),
                        likes=int(stats.get("likeCount", 0)),
                        comments=int(stats.get("commentCount", 0)),
                        shares=0,
                        published_at=pub_dt,
                        region="US",
                        raw=item,
                    )
                )
            return results
        except Exception as exc:
            if is_prod:
                logger.error("youtube_api_failed_in_production", error=str(exc))
                raise
            logger.warning("youtube_api_fallback_to_seeded", error=str(exc))
            return _seeded_youtube_candidates(now)


class TikTokCollector(Collector):
    platform = "tiktok"
    quota_cost_per_run = 15

    def fetch_candidates(self) -> list[RawTrendCandidate]:
        settings = get_settings()
        now = utcnow()
        if settings.app_env.lower() == "production":
            logger.warning("tiktok_collector_disabled_in_production_until_oauth_implemented")
            return []
        if not settings.tiktok_client_key or not settings.tiktok_client_secret:
            return _seeded_tiktok_candidates(now)
        # Official TikTok Research/Display endpoint hook (requires approved access token flow)
        logger.info("tiktok_collector_seeded_until_oauth_approved")
        return _seeded_tiktok_candidates(now)


class XCollector(Collector):
    platform = "x"
    quota_cost_per_run = 20

    def fetch_candidates(self) -> list[RawTrendCandidate]:
        settings = get_settings()
        now = utcnow()
        is_prod = settings.app_env.lower() == "production"
        if not settings.x_bearer_token:
            if is_prod:
                logger.warning("x_bearer_token_missing_in_production")
                return []
            return _seeded_x_candidates(now)

        url = "https://api.x.com/2/tweets/search/recent"
        params = {
            "query": "(creator OR ai workflow OR sponsor OR filmmaking) lang:en -is:retweet",
            "max_results": 20,
            "tweet.fields": "created_at,public_metrics,author_id,lang",
        }
        headers = {"Authorization": f"Bearer {settings.x_bearer_token}"}
        try:
            with httpx.Client(timeout=12.0) as client:
                resp = client.get(url, params=params, headers=headers)
                resp.raise_for_status()
                payload = resp.json()
            results: list[RawTrendCandidate] = []
            for tw in payload.get("data", []):
                metrics = tw.get("public_metrics", {})
                created_str = tw.get("created_at")
                pub_dt = datetime.fromisoformat(created_str.replace("Z", "+00:00")) if created_str else now
                results.append(
                    RawTrendCandidate(
                        platform="x",
                        external_id=tw["id"],
                        url=f"https://x.com/i/web/status/{tw['id']}",
                        title=tw.get("text", "")[:240],
                        creator_handle=f"@user_{tw.get('author_id', 'x')}",
                        niche="Tech & AI",
                        views=int(metrics.get("impression_count", 0)),
                        likes=int(metrics.get("like_count", 0)),
                        comments=int(metrics.get("reply_count", 0)),
                        shares=int(metrics.get("retweet_count", 0)),
                        published_at=pub_dt,
                        region="US",
                        raw=tw,
                    )
                )
            return results
        except Exception as exc:
            if is_prod:
                logger.error("x_api_failed_in_production", error=str(exc))
                raise
            logger.warning("x_api_fallback_to_seeded", error=str(exc))
            return _seeded_x_candidates(now)


def get_registered_collectors() -> list[tuple[Collector, bool, int]]:
    settings = get_settings()
    return [
        (YouTubeCollector(), settings.enable_youtube_collector, settings.youtube_daily_quota),
        (TikTokCollector(), settings.enable_tiktok_collector, settings.tiktok_daily_quota),
        (XCollector(), settings.enable_x_collector, settings.x_daily_quota),
    ]


def collect_fresh_trends(db: Session, platforms_filter: list[str] | None = None) -> dict[str, int]:
    """Run all enabled official collectors and enforce strict 6-day freshness window."""
    settings = get_settings()
    now = utcnow()
    cutoff = now - timedelta(days=settings.freshness_max_age_days)

    job = JobLog(job_name="collect_trends", started_at=now, status="running", stats={})
    db.add(job)
    db.flush()

    ingested = 0
    updated = 0
    dropped_stale = 0
    quota_skipped = 0
    collector_errors: dict[str, str] = {}

    try:
        for collector, default_enabled, daily_limit in get_registered_collectors():
            if platforms_filter and collector.platform not in platforms_filter:
                continue

            src = PlatformQuotaTracker.ensure_source(
                db,
                platform=collector.platform,
                collector_class=collector.__class__.__name__,
                enabled=default_enabled,
                daily_limit=daily_limit,
            )
            if not src.enabled:
                continue
            if not PlatformQuotaTracker.consume(db, src, collector.quota_cost_per_run):
                quota_skipped += 1
                logger.warning("collector_quota_exhausted", platform=collector.platform)
                continue

            try:
                candidates = collector.fetch_candidates()
            except Exception as exc:
                collector_errors[collector.platform] = str(exc)
                logger.error("collector_fetch_failed", platform=collector.platform, error=str(exc))
                continue

            for cand in candidates:
                pub_dt = ensure_utc(cand.published_at) or now
                if pub_dt < cutoff:
                    dropped_stale += 1
                    continue

                hours_since = max(1.0, (now - pub_dt).total_seconds() / 3600.0)
                engagement = cand.likes + (cand.comments * 2) + (cand.shares * 3)
                velocity = round(engagement / hours_since, 2)
                emb = embed_text(f"{cand.title} {cand.niche} {cand.platform} {cand.creator_handle}")

                existing = (
                    db.query(ScrapedItem)
                    .filter(
                        ScrapedItem.platform == cand.platform,
                        ScrapedItem.external_id == cand.external_id,
                    )
                    .first()
                )
                if existing:
                    existing.views = max(existing.views, cand.views)
                    existing.likes = max(existing.likes, cand.likes)
                    existing.comments = max(existing.comments, cand.comments)
                    existing.shares = max(existing.shares, cand.shares)
                    existing.velocity = velocity
                    existing.scraped_at = now
                    existing.embedding = emb
                    updated += 1
                else:
                    row = ScrapedItem(
                        platform=cand.platform,
                        external_id=cand.external_id,
                        url=cand.url,
                        title=cand.title,
                        creator_handle=cand.creator_handle,
                        niche=cand.niche,
                        views=cand.views,
                        likes=cand.likes,
                        comments=cand.comments,
                        shares=cand.shares,
                        velocity=velocity,
                        published_at=pub_dt,
                        scraped_at=now,
                        region=cand.region,
                        raw=cand.raw,
                        embedding=emb,
                    )
                    db.add(row)
                    ingested += 1

        # Purge any previously ingested rows that drifted past 6 days from scoring pool is done at query/scoring;
        # raw deletion happens after RAW_RETENTION_DAYS (14d).
        db.commit()

        fresh_count = db.query(ScrapedItem).filter(ScrapedItem.published_at >= cutoff).count()
        ACTIVE_TRENDS_GAUGE.set(fresh_count)
        PIPELINE_RUNS.labels(stage="collect", status="success").inc()

        stats = {
            "ingested": ingested,
            "updated": updated,
            "dropped_stale": dropped_stale,
            "quota_skipped": quota_skipped,
            "collector_errors": len(collector_errors),
            "fresh_total": fresh_count,
        }
        job.finished_at = utcnow()
        job.status = "success" if not collector_errors else "partial"
        job.stats = {**stats, "errors": collector_errors} if collector_errors else stats
        db.commit()
        return stats
    except Exception as exc:
        PIPELINE_RUNS.labels(stage="collect", status="failed").inc()
        job.finished_at = utcnow()
        job.status = "failed"
        job.stats = {"error": str(exc)}
        db.commit()
        raise


def purge_old_raw_items(db: Session) -> int:
    settings = get_settings()
    retention_cutoff = utcnow() - timedelta(days=settings.raw_retention_days)
    deleted = db.query(ScrapedItem).filter(ScrapedItem.published_at < retention_cutoff).delete()
    db.commit()
    return deleted
