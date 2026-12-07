from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import ApplicantProfile, Founder, OutreachRecord, Startup
from app.schemas import MatchesResponse, MatchItem
from app.seed import SELECTION_CRITERIA
from app.services.matching import extract_confirmed_profile, score_founder_match
from app.session import get_session_id

router = APIRouter(prefix="/api", tags=["matches"])


@router.get("/matches", response_model=MatchesResponse)
def get_matches(
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
) -> MatchesResponse:
    profile = db.scalar(
        select(ApplicantProfile).where(ApplicantProfile.session_id == session_id)
    )
    startups = db.scalars(select(Startup)).all()
    founders = db.scalars(select(Founder).options(joinedload(Founder.startup))).all()

    confirmed_view = extract_confirmed_profile(profile) if profile is not None else None

    if profile is None or confirmed_view is None:
        return MatchesResponse(
            profile_confirmed=False,
            confirmed_version=0,
            confirmed_profile_name=None,
            has_pending_draft=bool(profile.has_pending_draft) if profile else False,
            pending_draft_name=profile.full_name if profile and profile.has_pending_draft else None,
            verified_startup_count=len(startups),
            verified_founder_count=len(founders),
            selection_criteria=SELECTION_CRITERIA,
            matches=[],
        )

    outreach_rows = db.scalars(
        select(OutreachRecord).where(OutreachRecord.session_id == session_id)
    ).all()
    draft_founders = {r.founder_id for r in outreach_rows if r.status == "draft"}
    sent_counts: dict[int, int] = {}
    for r in outreach_rows:
        if r.status == "test_sent":
            sent_counts[r.founder_id] = sent_counts.get(r.founder_id, 0) + 1

    scored = [
        score_founder_match(
            confirmed_view,
            founder.startup,
            founder,
            has_active_draft=founder.id in draft_founders,
            sent_count=sent_counts.get(founder.id, 0),
        )
        for founder in founders
    ]
    scored.sort(
        key=lambda item: (
            -item.total_score,
            -item.breakdown.shared_background.score,
            -item.breakdown.sector.score,
            item.startup.name.lower(),
            item.founder.name.lower(),
        )
    )

    return MatchesResponse(
        profile_confirmed=True,
        confirmed_version=profile.confirmed_version,
        confirmed_profile_name=confirmed_view.full_name,
        has_pending_draft=profile.has_pending_draft,
        pending_draft_name=profile.full_name if profile.has_pending_draft else None,
        verified_startup_count=len(startups),
        verified_founder_count=len(founders),
        selection_criteria=SELECTION_CRITERIA,
        matches=scored,
    )


@router.get("/founders/{founder_id}", response_model=MatchItem)
def get_founder_detail(
    founder_id: int,
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
) -> MatchItem:
    founder = db.scalar(
        select(Founder).options(joinedload(Founder.startup)).where(Founder.id == founder_id)
    )
    if founder is None:
        raise HTTPException(status_code=404, detail="Founder not found.")

    profile = db.scalar(
        select(ApplicantProfile).where(ApplicantProfile.session_id == session_id)
    )
    confirmed_view = extract_confirmed_profile(profile) if profile is not None else None
    if confirmed_view is None:
        confirmed_view = (
            profile
            if profile is not None
            else ApplicantProfile(session_id=session_id, full_name="Applicant")
        )

    outreach_rows = db.scalars(
        select(OutreachRecord).where(
            OutreachRecord.session_id == session_id,
            OutreachRecord.founder_id == founder_id,
        )
    ).all()
    has_active_draft = any(r.status == "draft" for r in outreach_rows)
    sent_count = sum(1 for r in outreach_rows if r.status == "test_sent")

    return score_founder_match(
        confirmed_view,
        founder.startup,
        founder,
        has_active_draft=has_active_draft,
        sent_count=sent_count,
    )
