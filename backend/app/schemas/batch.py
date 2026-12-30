
from datetime import date, datetime

from app.db.models import BatchStatus
from pydantic import BaseModel, ConfigDict


class BatchLocationUpdate(BaseModel):
    location_id: int


class BatchLocationResponse(BaseModel):
    batch_id: int
    location_id: int


class BatchLocationSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str


class BatchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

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
    location: BatchLocationSummary


class InventoryRecord(BaseModel):
    id: int
    item_id: int
    date_photo_url: str | None
    item_name: str
    sku: str
    base_uom: str
    location_id: int
    transfer_destination_id: int | None
    location_name: str
    location: BatchLocationSummary
    date_photo_url: str | None
    supplier_id: int | None
    batch_number: str
    manufacturing_date: date | None
    expiry_date: date
    quantity_received: int
    quantity_remaining: int
    status: BatchStatus
    received_at: datetime


class ExpiryCheckResponse(BaseModel):
    as_of: date
    marked_expired: int
