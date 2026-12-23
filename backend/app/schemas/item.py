from decimal import Decimal
from typing import Annotated

from app.db.models import ABCClass
from pydantic import BaseModel, ConfigDict, Field

<<<<<<< HEAD

class ItemCreate(BaseModel):
    category_id: int
    sku: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=150)
    base_uom: str = Field(min_length=1, max_length=30)
    barcode: str | None = None
    outer_pack_barcode: str | None = None
    pack_uom: str | None = None
    pack_conversion_factor: int = 1
    reorder_point: int = 0
    lead_time_days: int = 1
    safety_stock: int = 0
    unit_cost: Decimal = Decimal("0.00")
    selling_price: Decimal = Decimal("0.00")
    first_expiry_alert_days: int = 30
    second_expiry_alert_days: int = 14
=======
SKU = Annotated[str, Field(min_length=1, max_length=80)]
ItemName = Annotated[str, Field(min_length=1, max_length=150)]
UOM = Annotated[str, Field(min_length=1, max_length=30)]
Barcode = Annotated[str, Field(max_length=100)]
NonnegativeInt = Annotated[int, Field(ge=0)]
PackFactor = Annotated[int, Field(ge=1)]
Price = Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]


class ItemCreate(BaseModel):
    category_id: int
    sku: SKU | None = None
    name: ItemName
    base_uom: UOM
    barcode: Barcode | None = None
    outer_pack_barcode: Barcode | None = None
    pack_uom: UOM | None = None
    abc_class: ABCClass | None = None
    pack_conversion_factor: PackFactor = 1
    reorder_point: NonnegativeInt = 0
    lead_time_days: NonnegativeInt = 1
    safety_stock: NonnegativeInt = 0
    unit_cost: Price = Decimal("0.00")
    selling_price: Price = Decimal("0.00")
    first_expiry_alert_days: NonnegativeInt = 30
    second_expiry_alert_days: NonnegativeInt = 14
>>>>>>> a8145807593cb2fed1d6f123f89a762877cd6b9e
    is_active: bool = True


class ItemUpdate(BaseModel):
    category_id: int | None = None
<<<<<<< HEAD
    sku: str | None = Field(default=None, min_length=1, max_length=80)
    name: str | None = Field(default=None, min_length=1, max_length=150)
    base_uom: str | None = Field(default=None, min_length=1, max_length=30)
    barcode: str | None = None
    outer_pack_barcode: str | None = None
    pack_uom: str | None = None
    pack_conversion_factor: int | None = None
    reorder_point: int | None = None
    lead_time_days: int | None = None
    safety_stock: int | None = None
    unit_cost: Decimal | None = None
    selling_price: Decimal | None = None
    first_expiry_alert_days: int | None = None
    second_expiry_alert_days: int | None = None
=======
    sku: SKU | None = None
    name: ItemName | None = None
    base_uom: UOM | None = None
    barcode: Barcode | None = None
    outer_pack_barcode: Barcode | None = None
    pack_uom: UOM | None = None
    abc_class: ABCClass | None = None
    pack_conversion_factor: PackFactor | None = None
    reorder_point: NonnegativeInt | None = None
    lead_time_days: NonnegativeInt | None = None
    safety_stock: NonnegativeInt | None = None
    unit_cost: Price | None = None
    selling_price: Price | None = None
    first_expiry_alert_days: NonnegativeInt | None = None
    second_expiry_alert_days: NonnegativeInt | None = None
>>>>>>> a8145807593cb2fed1d6f123f89a762877cd6b9e
    is_active: bool | None = None


class ItemResponse(BaseModel):
    # Older rows may predate the numeric validation used for writes.
    model_config = ConfigDict(from_attributes=True)
    id: int
    category_id: int
    sku: str
    name: str
    base_uom: str
    barcode: str | None
    outer_pack_barcode: str | None
    pack_uom: str | None
    abc_class: ABCClass | None
    pack_conversion_factor: int
    reorder_point: int
    lead_time_days: int
    safety_stock: int
    unit_cost: Decimal
    selling_price: Decimal
    first_expiry_alert_days: int
    second_expiry_alert_days: int
    is_active: bool
