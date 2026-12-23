
from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.db.models import Batch, BatchStatus
from app.schemas.batch import InventoryRecord

router = APIRouter(prefix="/api/batches", tags=["inventory"])


@router.get("", response_model=list[InventoryRecord])
def list_inventory(
    search: str | None = Query(default=None),
    location_id: int | None = Query(default=None, gt=0),
    status: BatchStatus | None = None,
    db: Session = Depends(get_db),
):
    query = (
        db.query(Batch)
        .options(
            joinedload(Batch.item),
            joinedload(Batch.location),
        )
    )

    if search and search.strip():
        term = f"%{search.strip()}%"
        query = query.join(Batch.item).filter(
            or_(
                Batch.item.has(name=search.strip()),
                Batch.item.has(sku=search.strip()),
                Batch.batch_number.ilike(term),
            )
        )

    if location_id is not None:
        query = query.filter(Batch.location_id == location_id)

    if status is not None:
        query = query.filter(Batch.status == status)

    batches = query.order_by(Batch.expiry_date.asc(), Batch.id.desc()).all()

    return [
        InventoryRecord(
            id=batch.id,
            item_id=batch.item_id,
            item_name=batch.item.name,
            sku=batch.item.sku,
            base_uom=batch.item.base_uom,
            location_id=batch.location_id,
            location_name=batch.location.name,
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
