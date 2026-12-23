<<<<<<< HEAD
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator
=======
from typing import Annotated

from app.db.models import LocationType
from pydantic import BaseModel, ConfigDict, Field

ShelfCoordinate = Annotated[str, Field(max_length=50)]
LocationBarcode = Annotated[str, Field(max_length=100)]
>>>>>>> a8145807593cb2fed1d6f123f89a762877cd6b9e


class LocationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
<<<<<<< HEAD
    description: str | None = None
=======
    barcode: LocationBarcode | None = None
    zone: ShelfCoordinate | None = None
    aisle: ShelfCoordinate | None = None
    rack: ShelfCoordinate | None = None
    shelf: ShelfCoordinate | None = None
    location_type: LocationType = LocationType.STORAGE
    pick_sequence: int = 0
    is_active: bool = True
>>>>>>> a8145807593cb2fed1d6f123f89a762877cd6b9e


class LocationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
<<<<<<< HEAD
    description: str | None = None

    @field_validator("name")
    @classmethod
    def require_name_if_provided(cls, name: str | None) -> str:
        if name is None:
            raise ValueError("Location name is required")
        return name
=======
    barcode: LocationBarcode | None = None
    zone: ShelfCoordinate | None = None
    aisle: ShelfCoordinate | None = None
    rack: ShelfCoordinate | None = None
    shelf: ShelfCoordinate | None = None
    location_type: LocationType | None = None
    pick_sequence: int | None = None
    is_active: bool | None = None
>>>>>>> a8145807593cb2fed1d6f123f89a762877cd6b9e


class LocationResponse(LocationCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
