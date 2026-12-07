import json
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models import ApplicantProfile, OutreachRecord
from app.schemas import PDFUploadResponse, ProfileResponse, ProfileSnapshot, ProfileUpdateRequest
from app.seed import DEMO_APPLICANT
from app.services.cv_parser import CVParseError, parse_pdf_cv
from app.session import get_session_id

router = APIRouter(prefix="/api", tags=["profile"])


def _ensure_utc(dt: datetime) -> datetime:
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _get_session_profile(db: Session, session_id: str) -> ApplicantProfile | None:
    return db.scalar(select(ApplicantProfile).where(ApplicantProfile.session_id == session_id))


def _to_profile_response(profile: ApplicantProfile) -> ProfileResponse:
    raw_snap = profile.get_confirmed_snapshot()
    snap = ProfileSnapshot(**raw_snap) if raw_snap is not None else None
    return ProfileResponse(
        id=profile.id,
        full_name=profile.full_name,
        headline=profile.headline,
        target_role=profile.target_role,
        education=profile.education,
        employers=profile.employers,
        skills=profile.skills,
        interests=profile.interests,
        source_type=profile.source_type,
        confirmed=profile.confirmed,
        confirmed_version=profile.confirmed_version,
        has_pending_draft=profile.has_pending_draft,
        confirmed_profile=snap,
        updated_at=_ensure_utc(profile.updated_at),
    )


@router.get("/profile", response_model=ProfileResponse | None)
def get_profile(
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
) -> ProfileResponse | None:
    profile = _get_session_profile(db, session_id)
    if profile is None:
        return None
    return _to_profile_response(profile)


@router.post("/profile/sample", response_model=ProfileResponse)
def load_sample_profile(
    confirm: bool = False,
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    """Load the fictional Aarav Kulkarni sample profile for this session only."""
    profile = _get_session_profile(db, session_id)
    if profile is None:
        profile = ApplicantProfile(session_id=session_id, confirmed_version=0)
        db.add(profile)

    profile.full_name = DEMO_APPLICANT["full_name"]
    profile.headline = DEMO_APPLICANT["headline"]
    profile.target_role = DEMO_APPLICANT["target_role"]
    profile.education_json = json.dumps(DEMO_APPLICANT["education"])
    profile.employers_json = json.dumps(DEMO_APPLICANT["employers"])
    profile.skills_json = json.dumps(DEMO_APPLICANT["skills"])
    profile.interests_json = json.dumps(DEMO_APPLICANT["interests"])
    profile.source_type = "demo_seed"

    if confirm:
        profile.confirmed_version = (profile.confirmed_version or 0) + 1
        snapshot = {
            "full_name": profile.full_name,
            "headline": profile.headline,
            "target_role": profile.target_role,
            "education": DEMO_APPLICANT["education"],
            "employers": DEMO_APPLICANT["employers"],
            "skills": DEMO_APPLICANT["skills"],
            "interests": DEMO_APPLICANT["interests"],
            "source_type": "demo_seed",
        }
        profile.confirmed_snapshot_json = json.dumps(snapshot)
        profile.confirmed = True
        profile.has_pending_draft = False
    else:
        has_prior_confirmed = profile.get_confirmed_snapshot() is not None
        profile.confirmed = has_prior_confirmed
        profile.has_pending_draft = True

    db.commit()
    db.refresh(profile)
    return _to_profile_response(profile)


@router.put("/profile", response_model=ProfileResponse)
def upsert_profile(
    payload: ProfileUpdateRequest,
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    profile = _get_session_profile(db, session_id)
    if profile is None:
        profile = ApplicantProfile(
            session_id=session_id, source_type="manual", confirmed_version=0
        )
        db.add(profile)

    profile.full_name = payload.full_name
    profile.headline = payload.headline
    profile.target_role = payload.target_role
    profile.education_json = json.dumps(payload.education)
    profile.employers_json = json.dumps(payload.employers)
    profile.skills_json = json.dumps(payload.skills)
    profile.interests_json = json.dumps(payload.interests)

    if profile.source_type == "demo_seed" and (
        payload.full_name != DEMO_APPLICANT["full_name"] or not payload.confirmed
    ):
        profile.source_type = "manual"

    if payload.confirmed:
        profile.confirmed_version = (profile.confirmed_version or 0) + 1
        snapshot = {
            "full_name": profile.full_name,
            "headline": profile.headline,
            "target_role": profile.target_role,
            "education": payload.education,
            "employers": payload.employers,
            "skills": payload.skills,
            "interests": payload.interests,
            "source_type": profile.source_type,
        }
        profile.confirmed_snapshot_json = json.dumps(snapshot)
        profile.confirmed = True
        profile.has_pending_draft = False
    else:
        has_prior_confirmed = profile.get_confirmed_snapshot() is not None
        profile.confirmed = has_prior_confirmed
        profile.has_pending_draft = True

    db.commit()
    db.refresh(profile)
    return _to_profile_response(profile)


@router.post("/profile/discard-draft", response_model=ProfileResponse)
def discard_pending_draft(
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    profile = _get_session_profile(db, session_id)
    if profile is None:
        raise HTTPException(status_code=404, detail="Profile not initialized.")

    snap = profile.get_confirmed_snapshot()
    if snap is None:
        raise HTTPException(
            status_code=400, detail="No confirmed profile exists to revert to."
        )

    profile.full_name = str(snap.get("full_name", ""))
    profile.headline = str(snap.get("headline", ""))
    profile.target_role = str(snap.get("target_role", ""))
    profile.education_json = json.dumps(snap.get("education", []))
    profile.employers_json = json.dumps(snap.get("employers", []))
    profile.skills_json = json.dumps(snap.get("skills", []))
    profile.interests_json = json.dumps(snap.get("interests", []))
    profile.source_type = str(snap.get("source_type", "manual"))
    profile.confirmed = True
    profile.has_pending_draft = False

    db.commit()
    db.refresh(profile)
    return _to_profile_response(profile)


@router.post("/profile/upload", response_model=PDFUploadResponse)
async def upload_profile_pdf(
    file: UploadFile = File(...),
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
) -> PDFUploadResponse:
    # Read bounded bytes into memory only; original upload is dropped immediately after extraction.
    raw_bytes = await file.read(settings.max_upload_bytes + 1)
    await file.close()

    if len(raw_bytes) > settings.max_upload_bytes:
        max_mb = settings.max_upload_bytes // (1024 * 1024)
        raise HTTPException(
            status_code=413,
            detail={
                "code": "oversized_pdf",
                "message": f"PDF exceeds the {max_mb} MB limit. Please upload a smaller PDF or enter fields manually.",
            },
        )

    try:
        extracted = parse_pdf_cv(raw_bytes, filename=file.filename)
    except CVParseError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail={"code": exc.code, "message": exc.message},
        ) from exc
    finally:
        del raw_bytes

    profile = _get_session_profile(db, session_id)
    if profile is None:
        profile = ApplicantProfile(session_id=session_id, confirmed_version=0)
        db.add(profile)

    # Store extracted fields as a pending draft; preserve any existing confirmed snapshot intact.
    profile.full_name = extracted.full_name
    profile.headline = extracted.headline
    profile.target_role = extracted.target_role
    profile.education_json = json.dumps(extracted.education)
    profile.employers_json = json.dumps(extracted.employers)
    profile.skills_json = json.dumps(extracted.skills)
    profile.interests_json = json.dumps(extracted.interests)
    profile.source_type = "pdf_upload"
    has_prior_confirmed = profile.get_confirmed_snapshot() is not None
    profile.confirmed = has_prior_confirmed
    profile.has_pending_draft = True

    db.commit()
    db.refresh(profile)

    return PDFUploadResponse(
        profile=_to_profile_response(profile),
        warnings=extracted.warnings,
        message=(
            "Extracted fields from your PDF into a pending draft and discarded the uploaded file. "
            "Review and confirm to update Discover matches."
        ),
    )


@router.post("/session/reset")
def reset_session(
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    """Delete only the calling session's profile, drafts, and outreach records."""
    db.execute(delete(OutreachRecord).where(OutreachRecord.session_id == session_id))
    db.execute(delete(ApplicantProfile).where(ApplicantProfile.session_id == session_id))
    db.commit()
    return {"reset": True}
