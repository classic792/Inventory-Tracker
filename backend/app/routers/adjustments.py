
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.routers.auth import check_supervisor_pin
from app.schemas.auth import SupervisorPinRequest
from app.db.database import get_db
from app.db.models import (
    AdjustmentType,
    Batch,
    BatchStatus,
    Item,
    Location,
    StockAdjustment,
    User,
)
from app.routers.deps import get_current_user
from app.schemas.adjustment import (
    StockAdjustmentCreate,
    StockAdjustmentResponse,
)

router = APIRouter(prefix="/api/adjustments", tags=["adjustments"])


@router.get("", response_model=list[StockAdjustmentResponse])
def list_adjustments(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return (
        db.query(StockAdjustment)
        .order_by(StockAdjustment.created_at.desc())
        .all()
    )


@router.post(
    "",
    response_model=StockAdjustmentResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_adjustment(
    payload: StockAdjustmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        # Lock the batch to prevent concurrent adjustments.
        batch = (
            db.query(Batch)
            .filter(Batch.id == payload.batch_id)
            .with_for_update()
            .first()
        )

        if batch is None:
            raise HTTPException(404, "Batch not found")

        if (
            batch.item_id != payload.item_id
            or batch.location_id != payload.location_id
        ):
            raise HTTPException(
                422,
                "The selected batch does not belong to this item and location.",
            )

        item = db.get(Item, payload.item_id)
        location = db.get(Location, payload.location_id)

        if item is None or location is None:
            raise HTTPException(404, "Item or location not found")

        if batch.status in {
            BatchStatus.IN_TRANSIT,
            BatchStatus.DEPLETED,
        }:
            raise HTTPException(
                400,
                "This batch cannot be adjusted in its current status.",
            )

        # Prevent stale quantity values from overwriting newer stock data.
        expected = batch.quantity_remaining
        blind = payload.adjustment_type == AdjustmentType.BLIND_CYCLE_COUNT
        if not payload.reason_code.strip():
            raise HTTPException(422, "A reason is required")
        if not blind and payload.expected_quantity is None:
            raise HTTPException(422, "Expected quantity required")
        if payload.expected_quantity is not None and payload.expected_quantity != expected:
            if blind:
                raise HTTPException(409, "Stock changed. Refresh and recount.")
            raise HTTPException(
                409,
                detail={
                    "message": "The batch quantity has changed. Refresh and try again.",
                    "current_quantity": batch.quantity_remaining,
                },
            )

        # Users with approval permission can approve their own adjustment.
        if current_user.role.can_approve_adjustments:
            approved_by_id = current_user.id

        else:
            # Staff must provide an authorized supervisor and their PIN.
            if not payload.supervisor_id or not payload.supervisor_pin:
                raise HTTPException(
                    403,
                    "Supervisor approval is required for this adjustment.",
                )

            approval = check_supervisor_pin(
                SupervisorPinRequest(supervisor_id=payload.supervisor_id, pin=payload.supervisor_pin),
                db,
            )
            approved_by_id = approval.supervisor_id

        quantity_delta = (
            payload.counted_quantity - expected
        )

        adjustment = StockAdjustment(
            item_id=payload.item_id,
            batch_id=payload.batch_id,
            location_id=payload.location_id,
            adjustment_type=payload.adjustment_type,
            reason_code=payload.reason_code.strip(),
            expected_quantity=expected,
            counted_quantity=payload.counted_quantity,
            quantity_delta=quantity_delta,
            evidence_photo_url=payload.evidence_photo_url,
            performed_by_id=current_user.id,
            approved_by_id=approved_by_id,
            notes=payload.notes,
        )

        # Apply the corrected physical stock quantity.
        batch.quantity_remaining = payload.counted_quantity

        if payload.counted_quantity == 0:
            batch.status = BatchStatus.DEPLETED

        db.add(adjustment)
        db.commit()
        db.refresh(adjustment)

        return adjustment

    except Exception:
        db.rollback()
        raise
