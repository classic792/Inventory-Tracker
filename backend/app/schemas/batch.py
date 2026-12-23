
from datetime import date, datetime

from app.db.models import BatchStatus
from pydantic import BaseModel, ConfigDict


class BatchResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int
    location_id: int
    supplier_id: int | None
    batch_number: str
    manufacturing_date: date | None
    expiry_date: date
    quantity_received: int
    quantity_remaining: int
    status: BatchStatus
    received_at: datetime


class InventoryRecord(BaseModel):
    id: int
    item_id: int
    item_name: str
    sku: str
    base_uom: str
    location_id: int
    location_name: str
    supplier_id: int | None
    batch_number: str
    manufacturing_date: date | None
    expiry_date: date
    quantity_received: int
    quantity_remaining: int
    status: BatchStatus
    received_at: datetime
