from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field

from app.db.models import AbcClass


class ItemCreate(BaseModel):
    category_id: int
    sku: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=150)
    base_uom: str = Field(min_length=1, max_length=30)
    barcode: str | None = None
    outer_pack_barcode: str | None = None
    pack_uom: str | None = None
    pack_conversion_factor: int = 1
    abc_class: AbcClass = AbcClass.C
    reorder_point: int = 0
    lead_time_days: int = 1
    safety_stock: int = 0
    unit_cost: Decimal = Decimal("0.00")
    selling_price: Decimal = Decimal("0.00")
    first_expiry_alert_days: int = 30
    second_expiry_alert_days: int = 14
    is_active: bool = True


class ItemUpdate(BaseModel):
    category_id: int | None = None
    sku: str | None = Field(default=None, min_length=1, max_length=80)
    name: str | None = Field(default=None, min_length=1, max_length=150)
    base_uom: str | None = Field(default=None, min_length=1, max_length=30)
    barcode: str | None = None
    outer_pack_barcode: str | None = None
    pack_uom: str | None = None
    pack_conversion_factor: int | None = None
    abc_class: AbcClass | None = None
    reorder_point: int | None = None
    lead_time_days: int | None = None
    safety_stock: int | None = None
    unit_cost: Decimal | None = None
    selling_price: Decimal | None = None
    first_expiry_alert_days: int | None = None
    second_expiry_alert_days: int | None = None
    is_active: bool | None = None


class ItemResponse(ItemCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
