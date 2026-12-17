# plans.md: Creator Trend Agent + Brand Deal Manager

Build instructions for a CLI coding agent. Build everything end to end on one Hostinger KVM4 VPS (verify specs; expected 4 vCPU, 16 GB RAM, NVMe). Read the whole file first, then build phase by phase. Run each phase's acceptance check before moving on.

## 0. How to use this file (for the builder)
Work one phase at a time (section 10). For each phase, read only sections 1 to 3 plus the sections that phase needs, build it, run its acceptance check, commit, and write 3 to 5 lines in `docs/progress.md`. Do not load the whole repo into context. Things a human must do (accounts, keys, DNS, rules, budgets) are in `manual-steps.md`: stop and ask for them instead of inventing values.

## 1. Product in one paragraph
A creator logs in and sees their top 10 video topics, ready to shoot. A 24/7 agent builds the creator's persona, scrapes what is going viral across platforms in the last 6 days only, scores ideas against the persona and goal (money, fame, etc.), and a decision model ("Jev") picks the final topic drafts. The creator reports how posted videos performed, and that feedback tunes the next round. Second feature: brand deal tracking with payment reminders and revenue analytics.

## 2. Fixed decisions (from the brief)
- Frontend: React. Host: Hostinger KVM4 VPS. Agent runs 24/7 with no interruptions.
- Only content from the last **6 days** counts. Drop anything older at ingest and again at scoring.
- Ideas get a score out of 10. **No hard cutoff.** The dashboard lists all scored ideas from highest to lowest; top 10 are shown first on login. An optional display filter `MIN_SCORE_DISPLAY` (default 0) exists for later.
- Scrape, then score, then Jev picks the **top 5** per run.
- **Official APIs only** at launch: YouTube Data API, TikTok (official API), X (Twitter) API. Each is a pluggable `Collector`; more platforms later.
- **Email-only** notifications for now. **One creator per account** (1:1 user to creator).
- **Token usage is a first-class constraint.** See section 6a.
- **Jev is the decision-maker.** Jev is TypeSafe AI's "System One" model. It does not write text. It judges a given state against typed questions and returns answers with probabilities: `choice` (pick one option), `score` (rate on ordered levels) and `noul` (yes/no probability). It is the decision layer for scoring, validating and picking; a normal LLM is used only to generate the candidate ideas. Reported latency is 70 to 500 ms; pricing is about $0.042 per million input tokens and free output (**verify on current docs**). The rules Jev acts on are discovered while building, so they live in a versioned rules file (section 6) and the job fails loudly if the file is missing; Jev never improvises. One final draft every 1 to 2 hours (`DRAFT_INTERVAL_HOURS`, default 2).

## 3. Chosen stack (builder may change with a written reason)
| Layer | Choice | Why |
|---|---|---|
| Frontend | React + Vite + TypeScript, TanStack Query, React Router | Required React; light and fast |
| API | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 + Alembic | Same language as scraping/ML work |
| DB | PostgreSQL 16 (+ pgvector, JSONB) | Relational deals + embeddings for persona/topic similarity |
| Queue/cache | Redis 7 + Celery (beat for schedules) | Reliable 24/7 recurring jobs and retries |
| Collectors | Official APIs: YouTube Data API v3, TikTok official API, X API (`httpx` + per-platform quota tracker) | Compliant and stable; no browser scraping |
| Decision layer | **Jev** (TypeSafe AI) through an adapter `DecisionProvider`. Call via TypeSafe's API, or OpenRouter's Decisions API (`typesafe/jev-1.14`), or Cloudflare Workers AI. Pick one in phase 4 from current docs and keep the others as fallbacks | Fast, cheap, typed outputs with probabilities |
| LLM (generation only) | `LLMProvider` adapter, small model via env var | Writes candidate ideas; not used for scoring |
| Realtime | Server-Sent Events from FastAPI | Simple live updates, no extra service |
| Proxy/TLS | Caddy (auto HTTPS) | One-file config |
| Runtime | Docker Compose, systemd to start on boot | One command deploy |
| Observability | structlog, Prometheus-style `/metrics`, Uptime check on `/health` | Know when the 24/7 loop stalls |

## 4. Repo layout
`/apps/web`, `/apps/api`, `/apps/worker`, `/packages/shared`, `/infra`, `/docs`
