from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

OUTREACH_STATUS = Literal["draft", "test_sent", "failed", "delivery_uncertain"]


def _clean_list(items: list[str], max_items: int = 25, max_len: int = 120) -> list[str]:
    seen: set[str] = set()
    cleaned: list[str] = []
    for raw in items[:max_items]:
        val = " ".join(raw.replace("\r", " ").replace("\n", " ").split()).strip()
        if not val:
            continue
        val = val[:max_len]
        key = val.lower()
        if key not in seen:
            seen.add(key)
            cleaned.append(val)
    return cleaned


class ProfileSnapshot(BaseModel):
    full_name: str
    headline: str
    target_role: str
    education: list[str]
    employers: list[str]
    skills: list[str]
    interests: list[str]
    source_type: str


class ProfileUpdateRequest(BaseModel):
    full_name: str = Field(..., min_length=1, max_length=120)
    headline: str = Field(default="", max_length=200)
    target_role: str = Field(default="", max_length=120)
    education: list[str] = Field(default_factory=list, max_length=20)
    employers: list[str] = Field(default_factory=list, max_length=20)
    skills: list[str] = Field(default_factory=list, max_length=30)
    interests: list[str] = Field(default_factory=list, max_length=20)
    confirmed: bool = Field(default=False)

    @field_validator("full_name", "headline", "target_role")
    @classmethod
    def strip_newlines(cls, v: str) -> str:
        return " ".join(v.replace("\r", " ").replace("\n", " ").split()).strip()

    @field_validator("education", "employers", "skills", "interests")
    @classmethod
    def clean_items(cls, v: list[str]) -> list[str]:
        return _clean_list(v)


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    headline: str
    target_role: str
    education: list[str]
    employers: list[str]
    skills: list[str]
    interests: list[str]
    source_type: str
    confirmed: bool
    confirmed_version: int
    has_pending_draft: bool
    confirmed_profile: ProfileSnapshot | None = None
    updated_at: datetime


class PDFUploadResponse(BaseModel):
    profile: ProfileResponse
    warnings: list[str] = Field(default_factory=list)
    message: str


class ScoreFactor(BaseModel):
    label: str
    basis: str
    score: int
    max_score: int
    matched_terms: list[str]


class MatchBreakdown(BaseModel):
    sector: ScoreFactor
    skill_role: ScoreFactor
    shared_background: ScoreFactor
    is_weak_overlap: bool
    honest_reason: str


class StartupSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    domain: str
    website_url: str
    sector: str
    stage: str
    city: str
    engineering_focus: str
    selection_criteria_tag: str
    source_url: str
    checked_date: str


class FounderDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    startup_id: int
    name: str
    role: str
    education: list[str]
    past_employers: list[str]
    focus_tags: list[str]
    bio_summary: str
    source_url: str
    checked_date: str


class MatchItem(BaseModel):
    founder: FounderDetail
    startup: StartupSummary
    total_score: int
    why_match: str
    table_signal: str
    has_active_draft: bool = False
    sent_count: int = 0
    breakdown: MatchBreakdown


class MatchesResponse(BaseModel):
    profile_confirmed: bool
    confirmed_version: int
    confirmed_profile_name: str | None = None
    has_pending_draft: bool = False
    pending_draft_name: str | None = None
    verified_startup_count: int
    verified_founder_count: int
    selection_criteria: str
    matches: list[MatchItem]


class DraftGenerateRequest(BaseModel):
    founder_id: int = Field(..., gt=0)
    replace_manual_edits: bool = Field(default=False)
    candidate_subject: str | None = Field(default=None, max_length=200)
    candidate_body: str | None = Field(default=None, max_length=4000)


class DraftGenerateResponse(BaseModel):
    outreach_id: int
    founder_id: int
    subject: str
    body: str
    status: OUTREACH_STATUS
    concrete_reason: str
    profile_version: int
    confirmed_profile_version: int
    is_stale_profile: bool = False
    is_manually_edited: bool = False
    fallback_used: bool = False
    validation_warnings: list[str] = Field(default_factory=list)


class DraftLookupResponse(BaseModel):
    draft: DraftGenerateResponse | None = None


class DraftSaveRequest(BaseModel):
    founder_id: int = Field(..., gt=0)
    subject: str = Field(..., min_length=1, max_length=200)
    body: str = Field(..., min_length=1, max_length=4000)

    @field_validator("subject")
    @classmethod
    def validate_subject(cls, v: str) -> str:
        if "\r" in v or "\n" in v:
            raise ValueError("Subject must not contain newline characters.")
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Subject cannot be empty.")
        return cleaned


class TestSendRequest(BaseModel):
    confirmed_review: bool = Field(..., description="User explicitly confirmed review before test send")
    idempotency_key: str = Field(..., min_length=8, max_length=128)
    reviewed_subject: str = Field(..., min_length=1, max_length=200)
    reviewed_body: str = Field(..., min_length=1, max_length=4000)

    @field_validator("reviewed_subject")
    @classmethod
    def validate_reviewed_subject(cls, v: str) -> str:
        if "\r" in v or "\n" in v:
            raise ValueError("Subject must not contain newline characters.")
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Subject cannot be empty.")
        return cleaned


class OutreachUpdateRequest(BaseModel):
    outcome: str = Field(default="", max_length=80)
    notes: str = Field(default="", max_length=2000)


class OutreachRecordResponse(BaseModel):
    id: int
    founder_id: int
    founder_name: str
    founder_role: str
    startup_name: str
    startup_sector: str
    subject: str
    body: str
    status: OUTREACH_STATUS
    delivery_target: str
    message_id: str = ""
    transport_label: str = ""
    last_error: str | None
    outcome: str
    notes: str
    profile_version: int
    is_stale_profile: bool = False
    is_manually_edited: bool = False
    sent_at: datetime | None
    created_at: datetime
    updated_at: datetime


class SystemConfigResponse(BaseModel):
    delivery_mode: Literal["smtp", "receipt_only"]
    test_inbox_address: str
    mailpit_url: str
    smtp_host: str
    smtp_port: int
    delivery_mode_notice: str
    session_notice: str
