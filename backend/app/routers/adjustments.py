from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session, joinedload

from app.core.security import verify_password
from app.db.database import get_db
from app.db.models import (
    AdjustmentType,
    Batch,
    BatchStatus,
    StockAdjustment,
    User,
)
from app.routers.deps import get_current_user

router = APIRouter(prefix="/api/adjustments", tags=["adjustments"])


class AdjustmentCreate(BaseModel):
    batch_id: int
    adjustment_type: AdjustmentType
    reason_code: str = Field(min_length=1, max_length=80)
    counted_quantity: int = Field(ge=0)
    supervisor_id: int
    supervisor_pin: str = Field(min_length=1)
    evidence_photo_url: str | None = None
    notes: str | None = None


@router.post("", status_code=status.HTTP_201_CREATED)
def create_adjustment(
    payload: AdjustmentCreate,
    db: Session = Depends(get_db),
    staff: User = Depends(get_current_user),
):
    batch = (
        db.query(Batch)
        .options(joinedload(Batch.item), joinedload(Batch.location))
        .filter(Batch.id == payload.batch_id)
        .with_for_update()
        .first()
    )

    if batch is None:
        raise HTTPException(status_code=404, detail="Batch not found")

    supervisor = (
        db.query(User)
        .options(joinedload(User.role))
        .filter(User.id == payload.supervisor_id)
        .first()
    )

    role_name = supervisor.role.role_name.casefold() if supervisor else ""
    authorized_role = (
        role_name in {"admin", "manager", "supervisor"}
        or "manager" in role_name
    )

    if (
        supervisor is None
        or not supervisor.is_active
        or not authorized_role
        or not supervisor.role.can_approve_adjustments
    ):
        raise HTTPException(
            status_code=403,
            detail="Supervisor is not authorized to approve adjustments",
        )

    if (
        not supervisor.supervisor_pin_hash
        or not verify_password(
            payload.supervisor_pin,
            supervisor.supervisor_pin_hash,
        )
    ):
        raise HTTPException(status_code=401, detail="Invalid supervisor PIN")

    expected = batch.quantity_remaining
    counted = payload.counted_quantity
    delta = counted - expected

    if payload.adjustment_type != AdjustmentType.BLIND_CYCLE_COUNT and delta > 0:
        raise HTTPException(
            status_code=400,
            detail="Only blind cycle counts can increase stock",
        )

    if counted == 0:
        batch.status = BatchStatus.DEPLETED
    elif batch.status == BatchStatus.DEPLETED:
        batch.status = BatchStatus.AVAILABLE

    adjustment = StockAdjustment(
        item_id=batch.item_id,
        batch_id=batch.id,
        location_id=batch.location_id,
        adjustment_type=payload.adjustment_type,
        reason_code=payload.reason_code.strip(),
        expected_quantity=expected,
        counted_quantity=counted,
        quantity_delta=delta,
        evidence_photo_url=payload.evidence_photo_url,
        performed_by_id=staff.id,
        approved_by_id=supervisor.id,
        notes=payload.notes,
    )

    batch.quantity_remaining = counted
    db.add(adjustment)

    try:
        db.commit()
        db.refresh(adjustment)
    except Exception:
        db.rollback()
        raise

    return {
        "message": "Stock adjustment completed successfully",
        "adjustment_id": adjustment.id,
        "item_name": batch.item.name,
        "batch_number": batch.batch_number,
        "expected_quantity": expected,
        "counted_quantity": counted,
        "quantity_delta": delta,
        "status": batch.status.value,
        "approved_by": supervisor.full_name,
    }


@router.get("")
def list_adjustments(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    records = (
        db.query(StockAdjustment)
        .options(
            joinedload(StockAdjustment.item),
            joinedload(StockAdjustment.batch),
            joinedload(StockAdjustment.performed_by),
            joinedload(StockAdjustment.approved_by),
        )
        .order_by(StockAdjustment.created_at.desc())
        .all()
    )

    return [
        {
            "id": record.id,
            "item_name": record.item.name,
            "batch_number": record.batch.batch_number,
            "adjustment_type": record.adjustment_type.value,
            "reason_code": record.reason_code,
            "expected_quantity": record.expected_quantity,
            "counted_quantity": record.counted_quantity,
            "quantity_delta": record.quantity_delta,
            "performed_by": record.performed_by.full_name,
            "approved_by": record.approved_by.full_name,
            "notes": record.notes,
            "created_at": record.created_at,
        }
        for record in records
    ]
