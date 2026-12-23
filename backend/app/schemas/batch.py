<<<<<<< HEAD
from pydantic import BaseModel


class BatchLocationUpdate(BaseModel):
    location_id: int


class BatchLocationResponse(BaseModel):
    batch_id: int
    location_id: int
=======
from datetime import date, datetime

from app.db.models import BatchStatus
from pydantic import BaseModel, ConfigDict


class BatchLocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    pick_sequence: int


class BatchResponse(BaseModel):
    """A batch response whose quantities are always expressed in item.base_uom."""

    id: int
    item_id: int
    location_id: int
    supplier_id: int | None
    batch_number: str
    date_photo_url: str | None
    manufacturing_date: date | None
    expiry_date: date
    quantity_received: int
    quantity_remaining: int
    status: BatchStatus
    first_alert_sent: bool
    second_alert_sent: bool
    received_at: datetime
    base_uom: str
    location: BatchLocationResponse


class ExpiryCheckResponse(BaseModel):
    as_of: date
    marked_expired: int
>>>>>>> a8145807593cb2fed1d6f123f89a762877cd6b9e
