from typing import Annotated

from app.db.models import LocationType
from pydantic import BaseModel, ConfigDict, Field

ShelfCoordinate = Annotated[str, Field(max_length=50)]
LocationBarcode = Annotated[str, Field(max_length=100)]


class LocationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    barcode: LocationBarcode | None = None
    zone: ShelfCoordinate | None = None
    aisle: ShelfCoordinate | None = None
    rack: ShelfCoordinate | None = None
    shelf: ShelfCoordinate | None = None
    location_type: LocationType = LocationType.STORAGE
    pick_sequence: int = 0
    is_active: bool = True


class LocationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    barcode: LocationBarcode | None = None
    zone: ShelfCoordinate | None = None
    aisle: ShelfCoordinate | None = None
    rack: ShelfCoordinate | None = None
    shelf: ShelfCoordinate | None = None
    location_type: LocationType | None = None
    pick_sequence: int | None = None
    is_active: bool | None = None


class LocationResponse(LocationCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
