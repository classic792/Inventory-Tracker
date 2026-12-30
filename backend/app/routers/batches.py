
from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.db.models import (
    Batch, BatchStatus, Location, StockTransaction, StockTransactionItem,
    TransactionStatus, TransactionType,
)
from app.routers.deps import require_admin, require_master_data_editor
from app.schemas.batch import (
    BatchLocationResponse,
    BatchLocationUpdate,
    BatchResponse,
    ExpiryCheckResponse,
    InventoryRecord,
)

router = APIRouter(prefix="/api/batches", tags=["batches"])


def _batch_response(batch: Batch) -> dict:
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


def _batch_query():
    return select(Batch).join(Batch.location).order_by(
        Batch.expiry_date, Location.pick_sequence.is_(None), Location.pick_sequence, Batch.id
    ).options(
        joinedload(Batch.item),
        joinedload(Batch.location),
    )


@router.get("", response_model=list[InventoryRecord])
def list_inventory(
    search: str | None = Query(default=None),
    item_id: int | None = None,
    location_id: int | None = Query(default=None, gt=0),
    status: BatchStatus | None = None,
    expiry_from: date | None = None,
    expiry_to: date | None = None,
    db: Session = Depends(get_db),
):
    statement = _batch_query()

    if search and search.strip():
        term = f"%{search.strip()}%"
        statement = statement.join(Batch.item).where(
            or_(
                Batch.item.has(name=search.strip()),
                Batch.item.has(sku=search.strip()),
                Batch.batch_number.ilike(term),
            )
        )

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

    batches = db.scalars(
        statement.order_by(Batch.expiry_date.asc(), Batch.id.asc())
    ).unique().all()

    destinations = {}
    if any(batch.status == BatchStatus.IN_TRANSIT for batch in batches):
        destinations = dict(db.execute(
            select(StockTransactionItem.batch_id, StockTransaction.destination_location_id)
            .join(StockTransaction, StockTransaction.id == StockTransactionItem.transaction_id)
            .where(
                StockTransaction.transaction_type == TransactionType.TRANSFER_OUT,
                StockTransaction.status == TransactionStatus.IN_TRANSIT,
                StockTransaction.reference_number.startswith("TX-"),
            )
        ).all())

    return [
        InventoryRecord(
            id=batch.id,
            item_id=batch.item_id,
            item_name=batch.item.name,
            date_photo_url=batch.date_photo_url,
            sku=batch.item.sku,
            base_uom=batch.item.base_uom,
            location_id=batch.location_id,
            location_name=batch.location.name,
            transfer_destination_id=destinations.get(batch.id),
            location=batch.location,
            date_photo_url=batch.date_photo_url,
            supplier_id=batch.supplier_id,
            batch_number=batch.batch_number,
            manufacturing_date=batch.manufacturing_date,
            expiry_date=batch.expiry_date,
            quantity_received=batch.quantity_received,
            quantity_remaining=batch.quantity_remaining,
            status=batch.status,
            received_at=batch.received_at,
        )
        for batch in batches
    ]


@router.put(
    "/{batch_id}/location",
    response_model=BatchLocationResponse,
    dependencies=[Depends(require_admin)],
)
def assign_batch_location(
    batch_id: int,
    payload: BatchLocationUpdate,
    db: Session = Depends(get_db),
):
    batch = db.get(Batch, batch_id, with_for_update=True)

    if batch is None:
        raise HTTPException(status_code=404, detail="Batch not found")

    location = db.get(Location, payload.location_id, with_for_update=True)

    if location is None:
        raise HTTPException(status_code=404, detail="Location not found")

    batch.location_id = location.id
    db.commit()

    return BatchLocationResponse(
        batch_id=batch_id,
        location_id=location.id,
    )


@router.get("/fefo/{item_id}", response_model=list[BatchResponse])
def fefo_batches(item_id: int, db: Session = Depends(get_db)):
    statement = (
        _batch_query()
        .where(
            Batch.item_id == item_id,
            Batch.status == BatchStatus.AVAILABLE,
            Batch.quantity_remaining > 0,
            Batch.expiry_date >= date.today(),
        )
    )

    batches = db.scalars(statement).unique().all()

    return [_batch_response(batch) for batch in batches]


def mark_expired_batches(db: Session, as_of: date | None = None) -> int:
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


@router.post(
    "/expire",
    dependencies=[Depends(require_master_data_editor)],
    response_model=ExpiryCheckResponse,
)
def expire_batches(db: Session = Depends(get_db)):
    as_of = date.today()

    return {
        "as_of": as_of,
        "marked_expired": mark_expired_batches(db, as_of),
    }
