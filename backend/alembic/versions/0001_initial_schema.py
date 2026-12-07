"""Initial FirstNote schema.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-06

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "applicant_profiles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=False),
        sa.Column("headline", sa.String(length=200), nullable=False),
        sa.Column("target_role", sa.String(length=120), nullable=False),
        sa.Column("education_json", sa.Text(), nullable=False),
        sa.Column("employers_json", sa.Text(), nullable=False),
        sa.Column("skills_json", sa.Text(), nullable=False),
        sa.Column("interests_json", sa.Text(), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("confirmed", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "startups",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("domain", sa.String(length=120), nullable=False),
        sa.Column("website_url", sa.String(length=300), nullable=False),
        sa.Column("sector", sa.String(length=120), nullable=False),
        sa.Column("stage", sa.String(length=60), nullable=False),
        sa.Column("city", sa.String(length=80), nullable=False),
        sa.Column("engineering_focus", sa.String(length=400), nullable=False),
        sa.Column("selection_criteria_tag", sa.String(length=120), nullable=False),
        sa.Column("source_url", sa.String(length=400), nullable=False),
        sa.Column("checked_date", sa.String(length=20), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "founders",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("startup_id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("role", sa.String(length=120), nullable=False),
        sa.Column("education_json", sa.Text(), nullable=False),
        sa.Column("past_employers_json", sa.Text(), nullable=False),
        sa.Column("focus_tags_json", sa.Text(), nullable=False),
        sa.Column("bio_summary", sa.String(length=500), nullable=False),
        sa.Column("source_url", sa.String(length=400), nullable=False),
        sa.Column("checked_date", sa.String(length=20), nullable=False),
        sa.ForeignKeyConstraint(["startup_id"], ["startups.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("startup_id", "name", name="uq_founder_startup_name"),
    )
    op.create_index("ix_founders_startup_id", "founders", ["startup_id"], unique=False)

    op.create_table(
        "outreach_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("founder_id", sa.Integer(), nullable=False),
        sa.Column("subject", sa.String(length=200), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("delivery_target", sa.String(length=200), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("send_in_progress", sa.Boolean(), nullable=False),
        sa.Column("last_error", sa.String(length=500), nullable=True),
        sa.Column("outcome", sa.String(length=80), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["founder_id"], ["founders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("idempotency_key"),
    )
    op.create_index("ix_outreach_records_founder_id", "outreach_records", ["founder_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_outreach_records_founder_id", table_name="outreach_records")
    op.drop_table("outreach_records")
    op.drop_index("ix_founders_startup_id", table_name="founders")
    op.drop_table("founders")
    op.drop_table("startups")
    op.drop_table("applicant_profiles")
