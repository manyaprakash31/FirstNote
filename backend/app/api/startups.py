from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.models import Founder, Startup
from app.schemas import FounderDetail, StartupSummary
from app.seed import SELECTION_CRITERIA

router = APIRouter(prefix="/api/startups", tags=["startups"])


@router.get("")
def list_startups(db: Session = Depends(get_db)) -> dict:
    startups = db.scalars(select(Startup).options(joinedload(Startup.founders)).order_by(Startup.name)).unique().all()
    founders = db.scalars(select(Founder)).all()
    items = []
    for s in startups:
        items.append(
            {
                "startup": StartupSummary.model_validate(s),
                "founders": [FounderDetail.model_validate(f) for f in s.founders],
            }
        )
    return {
        "verified_startup_count": len(startups),
        "verified_founder_count": len(founders),
        "selection_criteria": SELECTION_CRITERIA,
        "items": items,
    }
