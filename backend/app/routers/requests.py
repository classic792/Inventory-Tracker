
from datetime import datetime
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.core.security import verify_password
from app.db.database import get_db
from app.db.models import (
    Batch,
    BatchStatus,
    Item,
    Location,
    RequestStatus,
    StockRequest,
    StockRequestFulfillment,
    StockTransaction,
    StockTransactionItem,
    TransactionStatus,
    TransactionType,
    User,
)
from app.routers.deps import get_current_user

router = APIRouter(prefix="/api/requests", tags=["requests"])


class RequestCreate(BaseModel):
    item_id: int
    source_location_id: int
    destination_location_id: int
    requested_quantity: int = Field(gt=0)
    reason: str = Field(min_length=3, max_length=1000)


class RequestReview(BaseModel):
    action: str
    supervisor_id: int
    supervisor_pin: str = Field(min_length=1)
    approved_quantity: int | None = Field(default=None, gt=0)
    notes: str | None = None


class RequestFulfill(BaseModel):
    batch_id: int
    quantity: int = Field(gt=0)


def request_details(record, db):
    item = db.get(Item, record.item_id)
    requester = db.get(User, record.requester_id)
    source = db.get(Location, record.source_location_id)
    destination = db.get(Location, record.destination_location_id)

    supervisor = (
        db.get(User, record.approved_by_id)
        if record.approved_by_id else None
    )

    fulfillments = (
        db.query(StockRequestFulfillment)
        .filter(StockRequestFulfillment.request_id == record.id)
        .all()
    )

    if record.approved_quantity is not None:
        remaining_quantity = max(
            0, record.approved_quantity - record.fulfilled_quantity
        )
    elif record.status == RequestStatus.PENDING:
        remaining_quantity = record.requested_quantity
    else:
        remaining_quantity = 0

    return {
        "id": record.id,
        "reference_number": record.reference_number,
        "item_id": record.item_id,
        "item_name": item.name if item else None,
        "requester": requester.full_name if requester else None,
        "requester_id": record.requester_id,
        "source_location": source.name if source else None,
        "destination_location": destination.name if destination else None,
        "requested_quantity": record.requested_quantity,
        "approved_quantity": record.approved_quantity,
        "fulfilled_quantity": record.fulfilled_quantity,
        "remaining_quantity": remaining_quantity,
        "reason": record.reason,
        "status": record.status.value,
        "approved_by": supervisor.full_name if supervisor else None,
        "approval_notes": record.approval_notes,
        "created_at": record.created_at,
        "reviewed_at": record.reviewed_at,
        "completed_at": record.completed_at,
        "fulfillments": [
            {
                "id": f.id,
                "batch_id": f.batch_id,
                "quantity_issued": f.quantity_issued,
                "issued_by": (
                    db.get(User, f.issued_by_id).full_name
                    if db.get(User, f.issued_by_id) else None
                ),
                "received_by": (
                    db.get(User, f.received_by_id).full_name
                    if f.received_by_id and db.get(User, f.received_by_id)
                    else None
                ),
                "received_at": f.received_at,
                "created_at": f.created_at,
            }
            for f in fulfillments
        ],
    }


@router.post("", status_code=status.HTTP_201_CREATED)
def create_request(
    payload: RequestCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    item = db.get(Item, payload.item_id)
    source = db.get(Location, payload.source_location_id)
    destination = db.get(Location, payload.destination_location_id)

    if item is None or not item.is_active:
        raise HTTPException(404, "Active item not found")

    if source is None or not source.is_active:
        raise HTTPException(404, "Active source location not found")

    if destination is None or not destination.is_active:
        raise HTTPException(404, "Active destination location not found")

    if source.id == destination.id:
        raise HTTPException(400, "Source and destination must be different")

    record = StockRequest(
        reference_number=f"REQ-{uuid4().hex[:12].upper()}",
        requester_id=current_user.id,
        item_id=item.id,
        source_location_id=source.id,
        destination_location_id=destination.id,
        requested_quantity=payload.requested_quantity,
        reason=payload.reason.strip(),
        status=RequestStatus.PENDING,
    )

    db.add(record)

    try:
        db.commit()
        db.refresh(record)
    except Exception:
        db.rollback()
        raise

    return {
        "message": "Stock request submitted successfully",
        "request": request_details(record, db),
    }


@router.get("")
def list_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    records = (
        db.query(StockRequest)
        .order_by(StockRequest.created_at.desc())
        .all()
    )

    return [request_details(record, db) for record in records]


@router.get("/{request_id}")
def get_request(
    request_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = db.get(StockRequest, request_id)

    if record is None:
        raise HTTPException(404, "Stock request not found")

    return request_details(record, db)


@router.patch("/{request_id}/review")
def review_request(
    request_id: int,
    payload: RequestReview,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = (
        db.query(StockRequest)
        .filter(StockRequest.id == request_id)
        .with_for_update()
        .first()
    )

    if record is None:
        raise HTTPException(404, "Stock request not found")

    if record.status != RequestStatus.PENDING:
        raise HTTPException(400, "This request has already been reviewed")

    # The logged-in user must be the supervisor submitting the approval.
    if current_user.id != payload.supervisor_id:
        raise HTTPException(
            403,
            "You can only approve requests using your own account",
        )

    # A requester cannot approve their own request.
    if record.requester_id == current_user.id:
        raise HTTPException(
            403,
            "A requester cannot approve their own request",
        )

    supervisor = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.id == current_user.id)
        .first()
    )

    role_name = (
        supervisor.role.role_name.casefold()
        if supervisor and supervisor.role else ""
    )

    authorized_role = (
        role_name in {"admin", "manager", "supervisor"}
        or "manager" in role_name
    )

    if (
        supervisor is None
        or not supervisor.is_active
        or not supervisor.role
        or not authorized_role
        or not supervisor.role.can_approve_adjustments
    ):
        raise HTTPException(403, "Supervisor is not authorized")

    if (
        not supervisor.supervisor_pin_hash
        or not verify_password(
            payload.supervisor_pin,
            supervisor.supervisor_pin_hash,
        )
    ):
        raise HTTPException(401, "Invalid supervisor PIN")

    action = payload.action.strip().casefold()

    if action == "approve":
        approved_quantity = (
            payload.approved_quantity
            if payload.approved_quantity is not None
            else record.requested_quantity
        )

        if approved_quantity > record.requested_quantity:
            raise HTTPException(
                400,
                "Approved quantity cannot exceed requested quantity",
            )

        record.approved_quantity = approved_quantity
        record.status = RequestStatus.APPROVED

    elif action == "reject":
        record.approved_quantity = 0
        record.status = RequestStatus.REJECTED

    else:
        raise HTTPException(400, "Action must be approve or reject")

    record.approved_by_id = supervisor.id
    record.approval_notes = payload.notes
    record.reviewed_at = datetime.now()

    try:
        db.commit()
        db.refresh(record)
    except Exception:
        db.rollback()
        raise

    message = (
        "Request approved successfully"
        if action == "approve"
        else "Request rejected successfully"
    )

    return {
        "message": message,
        "request": request_details(record, db),
    }


@router.post("/{request_id}/fulfill")
def fulfill_request(
    request_id: int,
    payload: RequestFulfill,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    record = (
        db.query(StockRequest)
        .filter(StockRequest.id == request_id)
        .with_for_update()
        .first()
    )

    if record is None:
        raise HTTPException(404, "Stock request not found")

    if record.status not in {
        RequestStatus.APPROVED,
        RequestStatus.PARTIALLY_FULFILLED,
    }:
        raise HTTPException(400, "Request is not approved for fulfilment")

    if record.approved_quantity is None:
        raise HTTPException(400, "Request has no approved quantity")

    remaining = record.approved_quantity - record.fulfilled_quantity

    if payload.quantity > remaining:
        raise HTTPException(400, "Quantity exceeds approved remaining amount")

    batch = (
        db.query(Batch)
        .filter(Batch.id == payload.batch_id)
        .with_for_update()
        .first()
    )

    if batch is None:
        raise HTTPException(404, "Batch not found")

    if batch.item_id != record.item_id:
        raise HTTPException(400, "Batch does not belong to requested item")

    if batch.location_id != record.source_location_id:
        raise HTTPException(400, "Batch is not in the selected source location")

    if batch.status != BatchStatus.AVAILABLE:
        raise HTTPException(400, "Batch is not available")

    if batch.expiry_date and batch.expiry_date < datetime.now().date():
        raise HTTPException(400, "Expired stock cannot be issued")

    if batch.quantity_remaining < payload.quantity:
        raise HTTPException(400, "Insufficient stock in this batch")

    item = db.get(Item, record.item_id)

    if item is None:
        raise HTTPException(404, "Requested item not found")

    reference = f"ISS-{uuid4().hex[:12].upper()}"

    # This is an internal stock movement, not a sale.
    transaction = StockTransaction(
        reference_number=reference,
        transaction_type=TransactionType.TRANSFER_OUT,
        status=TransactionStatus.COMPLETED,
        source_location_id=record.source_location_id,
        destination_location_id=record.destination_location_id,
        performed_by_id=current_user.id,
        notes=f"Fulfilment of request {record.reference_number}",
    )

    db.add(transaction)
    db.flush()

    transaction_item = StockTransactionItem(
        transaction_id=transaction.id,
        item_id=item.id,
        batch_id=batch.id,
        scanned_uom=item.base_uom,
        scanned_quantity=payload.quantity,
        base_quantity=payload.quantity,
    )

    db.add(transaction_item)

    batch.quantity_remaining -= payload.quantity

    if batch.quantity_remaining == 0:
        batch.status = BatchStatus.DEPLETED

    fulfillment = StockRequestFulfillment(
        request_id=record.id,
        batch_id=batch.id,
        transaction_id=transaction.id,
        quantity_issued=payload.quantity,
        issued_by_id=current_user.id,
    )

    db.add(fulfillment)

    record.fulfilled_quantity += payload.quantity

    if record.fulfilled_quantity == record.approved_quantity:
        record.status = RequestStatus.FULFILLED
        record.completed_at = datetime.now()
    else:
        record.status = RequestStatus.PARTIALLY_FULFILLED

    try:
        db.commit()
        db.refresh(record)
    except Exception:
        db.rollback()
        raise

    return {
        "message": "Stock issued successfully",
        "transaction_reference": reference,
        "quantity_issued": payload.quantity,
        "remaining_to_fulfil": (
            record.approved_quantity - record.fulfilled_quantity
        ),
        "request": request_details(record, db),
    }


@router.post("/{request_id}/fulfillments/{fulfillment_id}/confirm")
def confirm_collection(
    request_id: int,
    fulfillment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    fulfillment = (
        db.query(StockRequestFulfillment)
        .filter(
            StockRequestFulfillment.id == fulfillment_id,
            StockRequestFulfillment.request_id == request_id,
        )
        .with_for_update()
        .first()
    )

    if fulfillment is None:
        raise HTTPException(404, "Fulfilment record not found")

    if fulfillment.received_by_id is not None:
        raise HTTPException(400, "Collection has already been confirmed")

    if fulfillment.issued_by_id == current_user.id:
        raise HTTPException(
            403,
            "The person issuing stock cannot confirm their own collection",
        )

    fulfillment.received_by_id = current_user.id
    fulfillment.received_at = datetime.now()

    try:
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        "message": "Stock collection confirmed successfully",
        "fulfillment_id": fulfillment.id,
        "received_by": current_user.full_name,
        "received_at": fulfillment.received_at,
    }
