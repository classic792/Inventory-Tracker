
from datetime import date
from decimal import Decimal

from pydantic import BaseModel, Field


class ReceiveStockRequest(BaseModel):
    item_id: int
    location_id: int
    supplier_id: int | None = None

    batch_number: str = Field(min_length=1, max_length=100)
    manufacturing_date: date | None = None
    expiry_date: date

    scanned_quantity: int = Field(gt=0)
    scanned_uom: str = Field(min_length=1, max_length=30)

    unit_price: Decimal | None = Field(
        default=None, ge=0, max_digits=10, decimal_places=2
    )
    notes: str | None = None


class ReceiveStockResponse(BaseModel):
    message: str
    transaction_id: int
    reference_number: str
    batch_id: int
    item_name: str
    quantity_added: int
    base_uom: str
