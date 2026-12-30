from datetime import date
from decimal import Decimal

from pydantic import (
    BaseModel, ConfigDict, Field, PositiveInt, StrictBool, model_validator
)

from app.db.models import TransactionStatus, TransactionType as Kind
from app.schemas.item import Price, UOM


class ReceiveStockRequest(BaseModel):
    item_id: int
    location_id: int
    supplier_id: int | None = None
    batch_number: str = Field(min_length=1, max_length=100)
    manufacturing_date: date | None = None
    expiry_date: date
    scanned_quantity: int = Field(gt=0)
    scanned_uom: str = Field(min_length=1, max_length=30)
    unit_price: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    notes: str | None = None


class ReceiveStockResponse(BaseModel):
    message: str
    transaction_id: int
    reference_number: str
    batch_id: int
    item_name: str
    quantity_added: int
    base_uom: str


class Movement(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    item_id: PositiveInt
    batch_id: PositiveInt | None = None
    batch_number: str | None = Field(None, min_length=1, max_length=100)
    manufacturing_date: date | None = None
    expiry_date: date | None = None
    date_photo_url: str | None = Field(
        None, pattern=r"^/uploads/batch-dates/[0-9a-f-]{36}\.(jpg|png|webp)$"
    )
    scanned_uom: UOM
    scanned_quantity: PositiveInt = Field(strict=True, le=2147483647)
    expected_quantity: int | None = Field(None, ge=0, le=2147483647)
    unit_price: Price | None = None


class TransactionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    transaction_type: Kind
    supplier_id: PositiveInt | None = None
    source_location_id: PositiveInt | None = None
    destination_location_id: PositiveInt | None = None
    device_id: str | None = Field(None, max_length=100)
    notes: str | None = None
    items: list[Movement] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_movement(self):
        kind = self.transaction_type
        transfer = kind in (Kind.TRANSFER_OUT, Kind.TRANSFER_IN)

        if (transfer or kind == Kind.SALE) and not self.source_location_id:
            raise ValueError("Source location required")
        if kind != Kind.SALE and not self.destination_location_id:
            raise ValueError("Destination location required")
        if transfer and self.source_location_id == self.destination_location_id:
            raise ValueError("Transfer locations must differ")

        for line in self.items:
            if line.batch_id:
                if line.batch_number or line.expiry_date or line.manufacturing_date:
                    raise ValueError("Use batch_id or new batch details")
            elif transfer or kind == Kind.SALE:
                raise ValueError("Existing batch_id required")
            elif not line.batch_number or not line.expiry_date:
                raise ValueError("New batches require batch_number and expiry_date")
            elif line.manufacturing_date and line.manufacturing_date > line.expiry_date:
                raise ValueError("Manufacturing date exceeds expiry date")

            if (transfer or kind == Kind.SALE) and line.date_photo_url:
                raise ValueError("Photos are accepted on receipts and returns")

        return self


class OutlierDecision(BaseModel):
    outlier_confirmed_permanent: StrictBool


class OutlierReviewResult(OutlierDecision):
    id: int
    transaction_id: int
    item_id: int
    is_outlier_flagged: bool


class MovementResult(BaseModel):
    item_id: int
    batch_id: int
    base_quantity: int
    is_outlier_flagged: bool
    mismatch: bool


class TransactionResult(BaseModel):
    id: int
    reference_number: str
    transaction_type: Kind
    status: TransactionStatus
    items: list[MovementResult]
