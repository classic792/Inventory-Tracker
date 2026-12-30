
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.db.models import AdjustmentType


class StockAdjustmentCreate(BaseModel):
    item_id: int = Field(gt=0)
    batch_id: int = Field(gt=0)
    location_id: int = Field(gt=0)

    adjustment_type: AdjustmentType
    reason_code: str = Field(min_length=1, max_length=80)

    expected_quantity: int | None = Field(default=None, ge=0)
    counted_quantity: int = Field(ge=0, le=2147483647, strict=True)

    evidence_photo_url: str | None = Field(default=None, max_length=500)
    notes: str | None = None

    # Required only when the current user cannot approve adjustments.
    supervisor_id: int | None = Field(default=None, gt=0)
    supervisor_pin: str | None = Field(default=None, min_length=1, max_length=64)


class StockAdjustmentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int
    batch_id: int
    location_id: int
    adjustment_type: AdjustmentType
    reason_code: str
    expected_quantity: int
    counted_quantity: int
    quantity_delta: int
    evidence_photo_url: str | None
    performed_by_id: int
    approved_by_id: int
    notes: str | None
    created_at: datetime
