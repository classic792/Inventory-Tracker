
from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.db.models import (
    Batch,
    BatchStatus,
    Location,
    StockTransaction,
    StockTransactionItem,
    TransactionStatus,
    TransactionType,
)
from app.routers.deps import get_current_user
from app.routers.master_data import master_write

router = APIRouter(prefix="/api/transfers", tags=["stock transfers"])


class TransferCreate(BaseModel):
    batch_id: int = Field(gt=0)
    destination_location_id: int = Field(gt=0)
    quantity: int = Field(gt=0)
    notes: str | None = None


class TransferResponse(BaseModel):
    id: int
    reference_number: str
    batch_id: int
    item_name: str
    batch_number: str
    source_location_id: int
    source_location: str
    destination_location_id: int
    destination_location: str
    quantity: int
    status: str
    performed_by: str
    created_at: datetime
    notes: str | None


@router.post("", status_code=201)
def dispatch_transfer(
    payload: TransferCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    with master_write(db):
        batch = (
            db.query(Batch)
            .filter(Batch.id == payload.batch_id)
            .with_for_update()
            .first()
        )

        if batch is None:
            raise HTTPException(404, "Batch not found")

        if batch.status != BatchStatus.AVAILABLE:
            raise HTTPException(400, "Only available batches can be transferred")

        if payload.quantity > batch.quantity_remaining:
            raise HTTPException(400, "Transfer quantity exceeds available stock")

        if payload.quantity <= 0:
            raise HTTPException(422, "Transfer quantity must be greater than zero")

        source = db.get(Location, batch.location_id)
        destination = db.get(Location, payload.destination_location_id)

        if source is None or not source.is_active:
            raise HTTPException(404, "Source location not found or inactive")

        if destination is None or not destination.is_active:
            raise HTTPException(404, "Destination location not found or inactive")

        if source.id == destination.id:
            raise HTTPException(400, "Source and destination must be different")

        if batch.expiry_date < datetime.now().date():
            raise HTTPException(400, "Expired stock cannot be transferred")

        item = batch.item

        # Full transfer: move the existing batch into transit.
        # Partial transfer: split off a new batch to preserve source stock.
        if payload.quantity == batch.quantity_remaining:
            transit_batch = batch
            transit_batch.status = BatchStatus.IN_TRANSIT
        else:
            batch.quantity_remaining -= payload.quantity

            transit_batch = Batch(
                item_id=batch.item_id,
                location_id=batch.location_id,
                supplier_id=batch.supplier_id,
                batch_number=batch.batch_number,
                manufacturing_date=batch.manufacturing_date,
                expiry_date=batch.expiry_date,
                quantity_received=payload.quantity,
                quantity_remaining=payload.quantity,
                status=BatchStatus.IN_TRANSIT,
            )
            db.add(transit_batch)
            db.flush()

        reference = f"TRF-{uuid4().hex[:12].upper()}"

        transaction = StockTransaction(
            reference_number=reference,
            transaction_type=TransactionType.TRANSFER_OUT,
            status=TransactionStatus.IN_TRANSIT,
            source_location_id=source.id,
            destination_location_id=destination.id,
            performed_by_id=current_user.id,
            notes=payload.notes,
        )

        db.add(transaction)
        db.flush()

        db.add(
            StockTransactionItem(
                transaction_id=transaction.id,
                item_id=item.id,
                batch_id=transit_batch.id,
                scanned_uom=item.base_uom,
                scanned_quantity=payload.quantity,
                base_quantity=payload.quantity,
            )
        )

        response = {
            "message": "Stock dispatched successfully",
            "transfer_id": transaction.id,
            "reference_number": reference,
            "quantity": payload.quantity,
            "status": "IN_TRANSIT",
        }

    return response


@router.get("")
def list_transfers(
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    transactions = (
        db.query(StockTransaction)
        .options(
            joinedload(StockTransaction.items)
            .joinedload(StockTransactionItem.item),
            joinedload(StockTransaction.items)
            .joinedload(StockTransactionItem.batch),
            joinedload(StockTransaction.source_location),
            joinedload(StockTransaction.destination_location),
            joinedload(StockTransaction.performed_by),
        )
        .filter(
    StockTransaction.transaction_type == TransactionType.TRANSFER_OUT,
    StockTransaction.reference_number.like("TRF-%")
)
        .order_by(StockTransaction.created_at.desc())
        .all()
    )

    results = []

    for transaction in transactions:
        for line in transaction.items:
            results.append({
                "id": transaction.id,
                "reference_number": transaction.reference_number,
                "batch_id": line.batch_id,
                "item_name": line.item.name,
                "batch_number": line.batch.batch_number,
                "source_location_id": transaction.source_location_id,
                "source_location": transaction.source_location.name,
                "destination_location_id": transaction.destination_location_id,
                "destination_location": transaction.destination_location.name,
                "quantity": line.base_quantity,
                "status": transaction.status.value,
                "performed_by": transaction.performed_by.full_name,
                "created_at": transaction.created_at,
                "notes": transaction.notes,
            })

    return results


@router.post("/{transfer_id}/receive")
def receive_transfer(
    transfer_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    with master_write(db):
        transaction = (
            db.query(StockTransaction)
            .options(joinedload(StockTransaction.items))
            .filter(StockTransaction.id == transfer_id)
            .with_for_update()
            .first()
        )

        if transaction is None:
            raise HTTPException(404, "Transfer not found")

        if not transaction.reference_number.startswith("TRF-"):
           raise HTTPException(400, "This is not a stock transfer")

        if transaction.transaction_type != TransactionType.TRANSFER_OUT:
            raise HTTPException(400, "This transaction is not a stock transfer")

        if transaction.status != TransactionStatus.IN_TRANSIT:
            raise HTTPException(400, "This transfer has already been processed")

        if transaction.performed_by_id == current_user.id:
            raise HTTPException(
                403, "The person dispatching stock cannot confirm its receipt"
            )

        if not transaction.items:
            raise HTTPException(400, "Transfer has no stock items")

        for line in transaction.items:
            batch = (
                db.query(Batch)
                .filter(Batch.id == line.batch_id)
                .with_for_update()
                .first()
            )

            if batch is None or batch.status != BatchStatus.IN_TRANSIT:
                raise HTTPException(409, "Transfer batch is no longer in transit")

            batch.location_id = transaction.destination_location_id
            batch.status = BatchStatus.AVAILABLE

            receipt = StockTransaction(
                reference_number=f"TRI-{uuid4().hex[:12].upper()}",
                transaction_type=TransactionType.TRANSFER_IN,
                status=TransactionStatus.COMPLETED,
                source_location_id=transaction.source_location_id,
                destination_location_id=transaction.destination_location_id,
                performed_by_id=current_user.id,
                notes=f"Receipt for {transaction.reference_number}",
            )

            db.add(receipt)
            db.flush()

            db.add(
                StockTransactionItem(
                    transaction_id=receipt.id,
                    item_id=line.item_id,
                    batch_id=batch.id,
                    scanned_uom=line.scanned_uom,
                    scanned_quantity=line.scanned_quantity,
                    base_quantity=line.base_quantity,
                )
            )

        transaction.status = TransactionStatus.COMPLETED

        return {
            "message": "Transfer received successfully",
            "transfer_id": transaction.id,
            "reference_number": transaction.reference_number,
            "received_by": current_user.full_name,
        }
