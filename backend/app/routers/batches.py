from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Batch, Location
from app.routers.deps import require_admin
from app.schemas.batch import BatchLocationResponse, BatchLocationUpdate

router = APIRouter(prefix="/api/batches", tags=["batches"])


@router.put("/{batch_id}/location", response_model=BatchLocationResponse, dependencies=[Depends(require_admin)])
def assign_batch_location(
    batch_id: int, payload: BatchLocationUpdate, db: Session = Depends(get_db)
) -> BatchLocationResponse:
    batch = db.get(Batch, batch_id, with_for_update=True)
    if batch is None:
        raise HTTPException(status_code=404, detail="Batch not found")

    location = db.get(Location, payload.location_id, with_for_update=True)
    if location is None:
        raise HTTPException(status_code=404, detail="Location not found")

    batch.location_id = location.id
    db.commit()
    return BatchLocationResponse(batch_id=batch_id, location_id=payload.location_id)
