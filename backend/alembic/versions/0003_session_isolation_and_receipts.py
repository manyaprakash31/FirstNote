"""Add per-visitor session isolation and public-safe receipt metadata.

Revision ID: 0003_session_isolation_and_receipts
Revises: 0002_profile_draft_versioning
Create Date: 2026-12-07

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0003_session_isolation_and_receipts"
down_revision: str | None = "0002_profile_draft_versioning"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "applicant_profiles",
        sa.Column(
            "session_id",
            sa.String(length=64),
            nullable=False,
            server_default="default-local-demo",
        ),
    )
    op.create_index(
        "ix_applicant_profiles_session_id",
        "applicant_profiles",
        ["session_id"],
        unique=True,
    )

    op.add_column(
        "outreach_records",
        sa.Column(
            "session_id",
            sa.String(length=64),
            nullable=False,
            server_default="default-local-demo",
        ),
    )
    op.create_index(
        "ix_outreach_records_session_id",
        "outreach_records",
        ["session_id"],
        unique=False,
    )
    op.add_column(
        "outreach_records",
        sa.Column("message_id", sa.String(length=200), nullable=False, server_default=""),
    )
    op.add_column(
        "outreach_records",
        sa.Column("transport_label", sa.String(length=120), nullable=False, server_default=""),
    )


def downgrade() -> None:
    op.drop_column("outreach_records", "transport_label")
    op.drop_column("outreach_records", "message_id")
    op.drop_index("ix_outreach_records_session_id", table_name="outreach_records")
    op.drop_column("outreach_records", "session_id")
    op.drop_index("ix_applicant_profiles_session_id", table_name="applicant_profiles")
    op.drop_column("applicant_profiles", "session_id")
