from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator


class LocationDetails(BaseModel):
    zone: str | None = Field(default=None, max_length=100)
    aisle: str | None = Field(default=None, max_length=100)
    rack: str | None = Field(default=None, max_length=100)
    shelf: str | None = Field(default=None, max_length=100)
    location_type: str | None = Field(default=None, max_length=100)
    pick_sequence: int | None = Field(default=None, ge=0, le=2147483647)


class LocationCreate(LocationDetails):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=100)
    description: str | None = None


class LocationUpdate(LocationDetails):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = None

    @field_validator("name")
    @classmethod
    def require_name_if_provided(cls, name: str | None) -> str:
        if name is None:
            raise ValueError("Location name is required")
        return name


class LocationResponse(LocationCreate):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime
