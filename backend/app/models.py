import json
from datetime import UTC, datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _loads_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(item) for item in parsed if str(item).strip()]
    except json.JSONDecodeError:
        pass
    return []


class ApplicantProfile(Base):
    """Stores both the pending saved draft and the last confirmed profile snapshot per session."""

    __tablename__ = "applicant_profiles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(120), nullable=False)
    headline: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    target_role: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    education_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    employers_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    skills_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    interests_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    source_type: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    confirmed_version: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    confirmed_snapshot_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    has_pending_draft: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    @property
    def education(self) -> list[str]:
        return _loads_list(self.education_json)

    @property
    def employers(self) -> list[str]:
        return _loads_list(self.employers_json)

    @property
    def skills(self) -> list[str]:
        return _loads_list(self.skills_json)

    @property
    def interests(self) -> list[str]:
        return _loads_list(self.interests_json)

    def get_confirmed_snapshot(self) -> dict | None:
        if not self.confirmed_snapshot_json:
            if self.confirmed:
                return {
                    "full_name": self.full_name,
                    "headline": self.headline,
                    "target_role": self.target_role,
                    "education": self.education,
                    "employers": self.employers,
                    "skills": self.skills,
                    "interests": self.interests,
                    "source_type": self.source_type,
                }
            return None
        try:
            data = json.loads(self.confirmed_snapshot_json)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
        return None


class Startup(Base):
    """Curated real Indian startup record with provenance."""

    __tablename__ = "startups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    domain: Mapped[str] = mapped_column(String(120), nullable=False)
    website_url: Mapped[str] = mapped_column(String(300), nullable=False)
    sector: Mapped[str] = mapped_column(String(120), nullable=False)
    stage: Mapped[str] = mapped_column(String(60), nullable=False, default="")
    city: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    engineering_focus: Mapped[str] = mapped_column(String(400), nullable=False, default="")
    selection_criteria_tag: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    source_url: Mapped[str] = mapped_column(String(400), nullable=False)
    checked_date: Mapped[str] = mapped_column(String(20), nullable=False)

    founders: Mapped[list["Founder"]] = relationship(
        back_populates="startup", cascade="all, delete-orphan"
    )


class Founder(Base):
    """Accurately sourced founder or co-founder linked to a startup."""

    __tablename__ = "founders"
    __table_args__ = (UniqueConstraint("startup_id", "name", name="uq_founder_startup_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    startup_id: Mapped[int] = mapped_column(
        ForeignKey("startups.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(120), nullable=False)
    education_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    past_employers_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    focus_tags_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    bio_summary: Mapped[str] = mapped_column(String(500), nullable=False, default="")
    source_url: Mapped[str] = mapped_column(String(400), nullable=False)
    checked_date: Mapped[str] = mapped_column(String(20), nullable=False)

    startup: Mapped[Startup] = relationship(back_populates="founders")
    outreach_records: Mapped[list["OutreachRecord"]] = relationship(
        back_populates="founder", cascade="all, delete-orphan"
    )

    @property
    def education(self) -> list[str]:
        return _loads_list(self.education_json)

    @property
    def past_employers(self) -> list[str]:
        return _loads_list(self.past_employers_json)

    @property
    def focus_tags(self) -> list[str]:
        return _loads_list(self.focus_tags_json)


class OutreachRecord(Base):
    """Persisted draft, test-send, failure, or delivery-uncertain outreach record per session."""

    __tablename__ = "outreach_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    founder_id: Mapped[int] = mapped_column(
        ForeignKey("founders.id", ondelete="CASCADE"), nullable=False, index=True
    )
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="draft")
    delivery_target: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    message_id: Mapped[str] = mapped_column(String(200), nullable=False, default="")
    transport_label: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    idempotency_key: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)
    send_in_progress: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    last_error: Mapped[str | None] = mapped_column(String(500), nullable=True)
    outcome: Mapped[str] = mapped_column(String(80), nullable=False, default="")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    profile_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    is_manually_edited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    concrete_reason: Mapped[str] = mapped_column(String(400), nullable=False, default="")
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow
    )

    founder: Mapped[Founder] = relationship(back_populates="outreach_records")
