from pydantic import BaseModel, ConfigDict, Field

from app.db.models import LocationType


class LocationCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    barcode: str | None = None
    zone: str | None = None
    aisle: str | None = None
    rack: str | None = None
    shelf: str | None = None
    location_type: LocationType = LocationType.STORAGE
    pick_sequence: int = 0
    is_active: bool = True


class LocationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    barcode: str | None = None
    zone: str | None = None
    aisle: str | None = None
    rack: str | None = None
    shelf: str | None = None
    location_type: LocationType | None = None
    pick_sequence: int | None = None
    is_active: bool | None = None


class LocationResponse(LocationCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
