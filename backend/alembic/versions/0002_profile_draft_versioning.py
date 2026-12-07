"""Add profile confirmation snapshots and draft versioning.

Revision ID: 0002_profile_draft_versioning
Revises: 0001_initial_schema
Create Date: 2026-12-06

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_profile_draft_versioning"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "applicant_profiles",
        sa.Column("confirmed_version", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column(
        "applicant_profiles",
        sa.Column("confirmed_snapshot_json", sa.Text(), nullable=True),
    )
    op.add_column(
        "applicant_profiles",
        sa.Column("has_pending_draft", sa.Boolean(), nullable=False, server_default="0"),
    )

    op.add_column(
        "outreach_records",
        sa.Column("profile_version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.add_column(
        "outreach_records",
        sa.Column("is_manually_edited", sa.Boolean(), nullable=False, server_default="0"),
    )
    op.add_column(
        "outreach_records",
        sa.Column("concrete_reason", sa.String(length=400), nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_column("outreach_records", "concrete_reason")
    op.drop_column("outreach_records", "is_manually_edited")
    op.drop_column("outreach_records", "profile_version")
    op.drop_column("applicant_profiles", "has_pending_draft")
    op.drop_column("applicant_profiles", "confirmed_snapshot_json")
    op.drop_column("applicant_profiles", "confirmed_version")
