from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import ApplicantProfile, Founder, OutreachRecord
from app.schemas import OutreachRecordResponse, OutreachUpdateRequest, TestSendRequest
from app.services.mailer import send_to_test_inbox
from app.session import get_session_id

router = APIRouter(prefix="/api/outreach", tags=["outreach"])


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)


def _to_response(rec: OutreachRecord, confirmed_version: int) -> OutreachRecordResponse:
    return OutreachRecordResponse(
        id=rec.id,
        founder_id=rec.founder_id,
        founder_name=rec.founder.name,
        founder_role=rec.founder.role,
        startup_name=rec.founder.startup.name,
        startup_sector=rec.founder.startup.sector,
        subject=rec.subject,
        body=rec.body,
        status=rec.status,  # type: ignore[arg-type]
        delivery_target=rec.delivery_target,
        message_id=rec.message_id,
        transport_label=rec.transport_label,
        last_error=rec.last_error,
        outcome=rec.outcome,
        notes=rec.notes,
        profile_version=rec.profile_version,
        is_stale_profile=(rec.status == "draft" and rec.profile_version != confirmed_version),
        is_manually_edited=rec.is_manually_edited,
        sent_at=_ensure_utc(rec.sent_at),
        created_at=_ensure_utc(rec.created_at) or rec.created_at,
        updated_at=_ensure_utc(rec.updated_at) or rec.updated_at,
    )


@router.get("", response_model=list[OutreachRecordResponse])
def list_outreach(
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
) -> list[OutreachRecordResponse]:
    profile = db.scalar(
        select(ApplicantProfile).where(ApplicantProfile.session_id == session_id)
    )
    confirmed_version = profile.confirmed_version if profile is not None else 0

    records = (
        db.scalars(
            select(OutreachRecord)
            .options(joinedload(OutreachRecord.founder).joinedload(Founder.startup))
            .where(OutreachRecord.session_id == session_id)
            .order_by(OutreachRecord.updated_at.desc(), OutreachRecord.id.desc())
        )
        .unique()
        .all()
    )
    return [_to_response(rec, confirmed_version) for rec in records]


@router.post("/{outreach_id}/test-send", response_model=OutreachRecordResponse)
def test_send_outreach(
    outreach_id: int,
    payload: TestSendRequest,
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
) -> OutreachRecordResponse:
    if not payload.confirmed_review:
        raise HTTPException(
            status_code=400,
            detail="Explicit review confirmation is required before sending to the test inbox.",
        )

    existing_key = db.scalar(
        select(OutreachRecord).where(OutreachRecord.idempotency_key == payload.idempotency_key)
    )
    if existing_key is not None:
        raise HTTPException(
            status_code=409,
            detail="Duplicate send prevented: this send request was already processed.",
        )

    record = db.scalar(
        select(OutreachRecord)
        .options(joinedload(OutreachRecord.founder).joinedload(Founder.startup))
        .where(OutreachRecord.id == outreach_id, OutreachRecord.session_id == session_id)
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Outreach draft not found.")

    if record.status == "test_sent":
        raise HTTPException(
            status_code=409,
            detail="This draft has already been test-sent. Create or save a new draft to send again.",
        )

    if record.status == "delivery_uncertain":
        raise HTTPException(
            status_code=409,
            detail=(
                "Previous delivery timed out and status is uncertain. Do not auto-retry; "
                "inspect Mailpit first and create a new draft if needed."
            ),
        )

    if record.subject != payload.reviewed_subject or record.body != payload.reviewed_body:
        raise HTTPException(
            status_code=409,
            detail="Draft text changed since your review. Save and review the exact message before sending.",
        )

    # Atomic conditional lock so concurrent requests/tabs cannot send the same draft twice.
    lock_stmt = (
        update(OutreachRecord)
        .where(
            OutreachRecord.id == outreach_id,
            OutreachRecord.session_id == session_id,
            OutreachRecord.send_in_progress.is_(False),
            OutreachRecord.status.in_(["draft", "failed"]),
        )
        .values(send_in_progress=True, idempotency_key=payload.idempotency_key)
    )
    try:
        res = db.execute(lock_stmt)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Duplicate send prevented: this idempotency key was already claimed.",
        ) from exc

    if res.rowcount != 1:
        raise HTTPException(
            status_code=409,
            detail="A test send for this draft is already in progress or already completed.",
        )

    db.refresh(record)

    try:
        result = send_to_test_inbox(
            subject=record.subject,
            body=record.body,
            founder_name=record.founder.name,
            startup_name=record.founder.startup.name,
            outreach_id=record.id,
        )
        record.status = result.status
        record.delivery_target = result.delivery_target
        record.message_id = result.message_id
        record.transport_label = result.transport_label
        record.last_error = result.error_message
        if result.status == "test_sent":
            record.sent_at = datetime.now(UTC)
    finally:
        record.send_in_progress = False
        db.commit()
        db.refresh(record)

    profile = db.scalar(
        select(ApplicantProfile).where(ApplicantProfile.session_id == session_id)
    )
    confirmed_version = profile.confirmed_version if profile is not None else 0
    return _to_response(record, confirmed_version)


@router.patch("/{outreach_id}", response_model=OutreachRecordResponse)
def update_outreach_tracking(
    outreach_id: int,
    payload: OutreachUpdateRequest,
    session_id: str = Depends(get_session_id),
    db: Session = Depends(get_db),
) -> OutreachRecordResponse:
    record = db.scalar(
        select(OutreachRecord)
        .options(joinedload(OutreachRecord.founder).joinedload(Founder.startup))
        .where(OutreachRecord.id == outreach_id, OutreachRecord.session_id == session_id)
    )
    if record is None:
        raise HTTPException(status_code=404, detail="Outreach record not found.")

    record.outcome = " ".join(payload.outcome.split()).strip()[:80]
    record.notes = payload.notes.strip()[:2000]
    db.commit()
    db.refresh(record)

    profile = db.scalar(
        select(ApplicantProfile).where(ApplicantProfile.session_id == session_id)
    )
    confirmed_version = profile.confirmed_version if profile is not None else 0
    return _to_response(record, confirmed_version)
