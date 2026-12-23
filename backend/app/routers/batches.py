<<<<<<< HEAD
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Batch, Location
from app.routers.deps import require_admin
from app.schemas.batch import BatchLocationResponse, BatchLocationUpdate
=======
from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, update
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.db.models import Batch, BatchStatus, Location
from app.routers.deps import require_master_data_editor
from app.schemas.batch import BatchResponse, ExpiryCheckResponse
>>>>>>> a8145807593cb2fed1d6f123f89a762877cd6b9e

router = APIRouter(prefix="/api/batches", tags=["batches"])


<<<<<<< HEAD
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
=======
def _batch_response(batch: Batch) -> dict:
    """Serialize batch quantities with the item's declared base unit."""
    return {
        "id": batch.id,
        "item_id": batch.item_id,
        "location_id": batch.location_id,
        "supplier_id": batch.supplier_id,
        "batch_number": batch.batch_number,
        "date_photo_url": batch.date_photo_url,
        "manufacturing_date": batch.manufacturing_date,
        "expiry_date": batch.expiry_date,
        "quantity_received": batch.quantity_received,
        "quantity_remaining": batch.quantity_remaining,
        "status": batch.status,
        "first_alert_sent": batch.first_alert_sent,
        "second_alert_sent": batch.second_alert_sent,
        "received_at": batch.received_at,
        "base_uom": batch.item.base_uom,
        "location": batch.location,
    }


def mark_expired_batches(db: Session, as_of: date | None = None) -> int:
    """Mark positive-quantity batches past their expiry date as expired."""
    expiry_date = as_of or date.today()
    result = db.execute(
        update(Batch)
        .where(
            Batch.expiry_date < expiry_date,
            Batch.quantity_remaining > 0,
            Batch.status != BatchStatus.EXPIRED,
        )
        .values(status=BatchStatus.EXPIRED)
        .execution_options(synchronize_session=False)
    )
    db.commit()
    return result.rowcount or 0


def _batch_query():
    return select(Batch).join(Batch.location).options(
        joinedload(Batch.item),
        joinedload(Batch.location),
    )


@router.get("", response_model=list[BatchResponse])
def list_batches(
    item_id: int | None = None,
    location_id: int | None = None,
    status: BatchStatus | None = None,
    expiry_from: date | None = Query(default=None, description="Inclusive expiry date"),
    expiry_to: date | None = Query(default=None, description="Inclusive expiry date"),
    db: Session = Depends(get_db),
) -> list[dict]:
    statement = _batch_query()
    if item_id is not None:
        statement = statement.where(Batch.item_id == item_id)
    if location_id is not None:
        statement = statement.where(Batch.location_id == location_id)
    if status is not None:
        statement = statement.where(Batch.status == status)
    if expiry_from is not None:
        statement = statement.where(Batch.expiry_date >= expiry_from)
    if expiry_to is not None:
        statement = statement.where(Batch.expiry_date <= expiry_to)
    batches = db.scalars(statement.order_by(Batch.expiry_date, Batch.id)).all()
    return [_batch_response(batch) for batch in batches]


@router.get("/fefo/{item_id}", response_model=list[BatchResponse])
def fefo_batches(item_id: int, db: Session = Depends(get_db)) -> list[dict]:
    statement = (
        _batch_query()
        .where(
            Batch.item_id == item_id,
            Batch.status == BatchStatus.AVAILABLE,
            Batch.quantity_remaining > 0,
            Batch.expiry_date >= date.today(),
        )
        .order_by(Batch.expiry_date, Location.pick_sequence, Batch.id)
    )
    batches = db.scalars(statement).all()
    return [_batch_response(batch) for batch in batches]


@router.post("/expire", dependencies=[Depends(require_master_data_editor)], response_model=ExpiryCheckResponse)
def expire_batches(db: Session = Depends(get_db)) -> dict:
    as_of = date.today()
    return {"as_of": as_of, "marked_expired": mark_expired_batches(db, as_of)}
>>>>>>> a8145807593cb2fed1d6f123f89a762877cd6b9e
