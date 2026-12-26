from datetime import date
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import (
    Batch, BatchStatus, Item, Location, StockTransaction,
    StockTransactionItem, Supplier, TransactionStatus,
    TransactionType, User,
)
from app.routers.deps import get_current_user, require_manager
from app.routers.master_data import get_record, master_write
from app.schemas.transaction import (
    OutlierDecision, OutlierReviewResult, ReceiveStockRequest, ReceiveStockResponse,
    TransactionCreate, TransactionResult,
)
from app.services.stock_engine import post_transaction

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


@router.patch("/items/{id}/outlier", dependencies=[Depends(require_manager)])
def review_outlier(id: int, payload: OutlierDecision,
                   db: Session = Depends(get_db)) -> OutlierReviewResult:
    with master_write(db):
        line = get_record(db, StockTransactionItem, id, lock=True)
        if not line.is_outlier_flagged or line.transaction.transaction_type != TransactionType.SALE:
            raise HTTPException(409, "Only flagged sale lines can be reviewed")
        line.outlier_confirmed_permanent = payload.outlier_confirmed_permanent
        return OutlierReviewResult.model_validate(line, from_attributes=True)


@router.post("", status_code=201)
def create_transaction(
    payload: TransactionCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TransactionResult:
    with master_write(db):
        return post_transaction(db, payload, user.id)


@router.post("/receive", response_model=ReceiveStockResponse, status_code=201)
def receive_stock(
    payload: ReceiveStockRequest,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    if payload.expiry_date < date.today():
        raise HTTPException(422, "Expiry date cannot be in the past")

    if payload.manufacturing_date and payload.manufacturing_date > payload.expiry_date:
        raise HTTPException(422, "Manufacturing date cannot be after expiry date")

    with master_write(db):
        item = db.get(Item, payload.item_id)
        if item is None or not item.is_active:
            raise HTTPException(404, "Active item not found")

        location = db.get(Location, payload.location_id)
        if location is None or not location.is_active:
            raise HTTPException(404, "Active location not found")

        if payload.supplier_id is not None and db.get(Supplier, payload.supplier_id) is None:
            raise HTTPException(404, "Supplier or donor not found")

        scanned_uom = payload.scanned_uom.strip()

        if scanned_uom.casefold() == item.base_uom.casefold():
            base_quantity = payload.scanned_quantity
        elif item.pack_uom and scanned_uom.casefold() == item.pack_uom.casefold():
            base_quantity = payload.scanned_quantity * item.pack_conversion_factor
        else:
            raise HTTPException(
                422,
                f"Unit must be {item.base_uom}"
                + (f" or {item.pack_uom}" if item.pack_uom else ""),
            )

        reference_number = f"REC-{uuid4().hex[:12].upper()}"

        transaction = StockTransaction(
            reference_number=reference_number,
            transaction_type=TransactionType.RECEIVING,
            status=TransactionStatus.COMPLETED,
            supplier_id=payload.supplier_id,
            destination_location_id=payload.location_id,
            performed_by_id=current_user.id,
            notes=payload.notes,
        )
        db.add(transaction)
        db.flush()

        batch = Batch(
            item_id=item.id,
            location_id=location.id,
            supplier_id=payload.supplier_id,
            batch_number=payload.batch_number.strip(),
            manufacturing_date=payload.manufacturing_date,
            expiry_date=payload.expiry_date,
            quantity_received=base_quantity,
            quantity_remaining=base_quantity,
            status=BatchStatus.AVAILABLE,
        )
        db.add(batch)
        db.flush()

        db.add(StockTransactionItem(
            transaction_id=transaction.id,
            item_id=item.id,
            batch_id=batch.id,
            scanned_uom=scanned_uom,
            scanned_quantity=payload.scanned_quantity,
            base_quantity=base_quantity,
            unit_price=payload.unit_price,
        ))

        response = ReceiveStockResponse(
            message="Stock received successfully",
            transaction_id=transaction.id,
            reference_number=reference_number,
            batch_id=batch.id,
            item_name=item.name,
            quantity_added=base_quantity,
            base_uom=item.base_uom,
        )

    return response
