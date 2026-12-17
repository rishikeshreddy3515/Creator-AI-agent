# Manual Steps (Human Operators Only)

Complete these steps outside the codebase before enabling production traffic or live paid APIs:

1. **Provision Hostinger KVM4 VPS & Domain**:
   - Verify specs (4 vCPU, 16 GB RAM, NVMe).
   - Point your domain DNS `A` record to the VPS IP and set up SSH key login (disable password SSH auth).
   - Configure UFW firewall to allow ports `22`, `80`, and `443` only.
2. **Acquire API Keys**:
   - **YouTube Data API v3**: Create a Google Cloud project, enable YouTube Data API v3, set daily quota alerts (`YOUTUBE_API_KEY`).
   - **TikTok Official API**: Apply early for Research/Display API access (`TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`); keep `ENABLE_TIKTOK_COLLECTOR=false` until approved.
   - **X (Twitter) API**: Choose tier supporting recent search/trending (`X_BEARER_TOKEN`); keep `ENABLE_X_COLLECTOR=false` until funded.
   - **Jev (TypeSafe AI)**: Verify current docs at `https://docs.typesafe.ai` and obtain `JEV_API_KEY` (or OpenRouter `typesafe/jev-1.14` / Cloudflare Workers AI key).
   - **Small Idea-Generation LLM**: Obtain key (`LLM_API_KEY`) and set `LLM_MODEL` (e.g., `gpt-4o-mini` or `claude-haiku` compatible endpoint).
3. **Transactional Email Setup**:
   - Configure SMTP or transactional email provider (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM`).
   - Add SPF, DKIM, and DMARC DNS records so brand payment reminders do not land in spam.
4. **Review Jev Rules & Token Budgets**:
   - Review `docs/jev_rules.yaml`, `DAILY_TOKEN_BUDGET_PER_CREATOR`, and `GLOBAL_DAILY_TOKEN_BUDGET` in `infra/.env`.
5. **Secrets, Backups & Monitoring**:
   - Copy `infra/.env.example` to `infra/.env` with strong generated `JWT_SECRET` and DB password.
   - Configure off-site destination for `infra/backup.sh` nightly `pg_dump` cron.
   - Set billing alerts on all API providers.
6. **Legal & Compliance**:
   - Publish a privacy policy and verify compliance with YouTube, TikTok, and X API developer terms.
7. **Beta Validation**:
   - Test end-to-end with one real creator for 7 days before opening public signups.
