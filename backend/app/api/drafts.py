from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import ApplicantProfile, Founder, OutreachRecord
from app.schemas import (
    DraftGenerateRequest,
    DraftGenerateResponse,
    DraftLookupResponse,
    DraftSaveRequest,
)
from app.services.drafting import generate_safe_draft, validate_draft_claims
from app.services.matching import extract_confirmed_profile
from app.session import get_session_id

router = APIRouter(prefix="/api/drafts", tags=["drafts"])


def _to_draft_response(
    record: OutreachRecord,
    confirmed_version: int,
    *,
    concrete_reason: str | None = None,
    fallback_used: bool = False,
    validation_warnings: list[str] | None = None,
) -> DraftGenerateResponse:
    return DraftGenerateResponse(
        outreach_id=record.id,
        founder_id=record.founder_id,
        subject=record.subject,
        body=record.body,
        status=record.status,  # type: ignore[arg-type]
        concrete_reason=concrete_reason or record.concrete_reason or "Saved draft",
        profile_version=record.profile_version,
        confirmed_profile_version=confirmed_version,
        is_stale_profile=(
            record.status == "draft" and record.profile_version != confirmed_version
        ),
        is_manually_edited=record.is_manually_edited,
        fallback_used=fallback_used,
        validation_warnings=validation_warnings or [],
    )


@router.get("/founder/{founder_id}", response_model=DraftLookupResponse)
def get_founder_draft(
    founder_id: int,
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
) -> DraftLookupResponse:
    profile = db.scalar(
        select(ApplicantProfile).where(ApplicantProfile.session_id == session_id)
    )
    confirmed_version = profile.confirmed_version if profile is not None else 0

    existing_draft = db.scalar(
        select(OutreachRecord)
        .where(
            OutreachRecord.session_id == session_id,
            OutreachRecord.founder_id == founder_id,
            OutreachRecord.status == "draft",
        )
        .order_by(OutreachRecord.updated_at.desc(), OutreachRecord.id.desc())
    )
    if existing_draft is None:
        return DraftLookupResponse(draft=None)

    return DraftLookupResponse(draft=_to_draft_response(existing_draft, confirmed_version))


@router.post("/generate", response_model=DraftGenerateResponse)
def generate_draft(
    payload: DraftGenerateRequest,
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
) -> DraftGenerateResponse:
    profile = db.scalar(
        select(ApplicantProfile).where(ApplicantProfile.session_id == session_id)
    )
    confirmed_view = extract_confirmed_profile(profile) if profile is not None else None
    if profile is None or confirmed_view is None:
        raise HTTPException(
            status_code=400,
            detail="Please review and confirm your profile before generating outreach drafts.",
        )

    founder = db.scalar(
        select(Founder).options(joinedload(Founder.startup)).where(Founder.id == payload.founder_id)
    )
    if founder is None:
        raise HTTPException(status_code=404, detail="Founder not found.")

    existing_draft = db.scalar(
        select(OutreachRecord)
        .where(
            OutreachRecord.session_id == session_id,
            OutreachRecord.founder_id == founder.id,
            OutreachRecord.status == "draft",
        )
        .order_by(OutreachRecord.updated_at.desc(), OutreachRecord.id.desc())
    )
    if (
        existing_draft is not None
        and existing_draft.is_manually_edited
        and not payload.replace_manual_edits
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "This draft contains manual edits. Confirm replacement to regenerate from your "
                "current confirmed profile."
            ),
        )

    subject, body, concrete_reason, fallback_used, warnings = generate_safe_draft(
        profile=confirmed_view,
        startup=founder.startup,
        founder=founder,
        candidate_subject=payload.candidate_subject,
        candidate_body=payload.candidate_body,
    )

    if existing_draft is not None:
        existing_draft.subject = subject
        existing_draft.body = body
        existing_draft.profile_version = profile.confirmed_version
        existing_draft.is_manually_edited = False
        existing_draft.concrete_reason = concrete_reason
        record = existing_draft
    else:
        record = OutreachRecord(
            session_id=session_id,
            founder_id=founder.id,
            subject=subject,
            body=body,
            status="draft",
            profile_version=profile.confirmed_version,
            is_manually_edited=False,
            concrete_reason=concrete_reason,
        )
        db.add(record)

    db.commit()
    db.refresh(record)

    return _to_draft_response(
        record,
        profile.confirmed_version,
        concrete_reason=concrete_reason,
        fallback_used=fallback_used,
        validation_warnings=warnings,
    )


@router.put("", response_model=DraftGenerateResponse)
def save_draft(
    payload: DraftSaveRequest,
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
) -> DraftGenerateResponse:
    profile = db.scalar(
        select(ApplicantProfile).where(ApplicantProfile.session_id == session_id)
    )
    confirmed_view = extract_confirmed_profile(profile) if profile is not None else None
    if profile is None or confirmed_view is None:
        raise HTTPException(
            status_code=400,
            detail="Please review and confirm your profile before saving drafts.",
        )

    founder = db.scalar(
        select(Founder).options(joinedload(Founder.startup)).where(Founder.id == payload.founder_id)
    )
    if founder is None:
        raise HTTPException(status_code=404, detail="Founder not found.")

    is_valid, warnings = validate_draft_claims(
        payload.subject, payload.body, confirmed_view, founder.startup, founder
    )
    if not is_valid:
        raise HTTPException(status_code=422, detail="; ".join(warnings))

    existing_draft = db.scalar(
        select(OutreachRecord)
        .where(
            OutreachRecord.session_id == session_id,
            OutreachRecord.founder_id == founder.id,
            OutreachRecord.status == "draft",
        )
        .order_by(OutreachRecord.updated_at.desc(), OutreachRecord.id.desc())
    )
    if existing_draft is not None:
        existing_draft.subject = payload.subject
        existing_draft.body = payload.body
        existing_draft.is_manually_edited = True
        record = existing_draft
    else:
        record = OutreachRecord(
            session_id=session_id,
            founder_id=founder.id,
            subject=payload.subject,
            body=payload.body,
            status="draft",
            profile_version=profile.confirmed_version,
            is_manually_edited=True,
            concrete_reason="Edited and saved by applicant.",
        )
        db.add(record)

    db.commit()
    db.refresh(record)

    return _to_draft_response(record, profile.confirmed_version)
