"""enable postgres rls and lock down public schema api exposure

Revision ID: 0003_postgres_rls
Revises: 0002_password_reset_tokens
Create Date: 2026-12-17
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "0003_postgres_rls"
down_revision = "0002_password_reset_tokens"
branch_labels = None
depends_on = None

MANAGED_TABLES = (
    "users",
    "refresh_tokens",
    "password_reset_tokens",
    "creators",
    "persona_answers",
    "platform_sources",
    "scraped_items",
    "topic_ideas",
    "idea_scores",
    "drafts",
    "post_feedback",
    "brands",
    "deals",
    "deal_reminders",
    "payments",
    "notifications",
    "jobs_log",
    "token_usage",
    "jev_rules",
    "alembic_version",
)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    inspector = sa.inspect(bind)
    for table in MANAGED_TABLES:
        if inspector.has_table(table):
            op.execute(f'ALTER TABLE public."{table}" ENABLE ROW LEVEL SECURITY')


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    inspector = sa.inspect(bind)
    for table in MANAGED_TABLES:
        if inspector.has_table(table):
            op.execute(f'ALTER TABLE public."{table}" DISABLE ROW LEVEL SECURITY')
