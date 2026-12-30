from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

SupplierName = Annotated[str, Field(min_length=1, max_length=150)]


class SupplierContact(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contact_person: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=120)
    address: str | None = None


class SupplierCreate(SupplierContact):
    name: SupplierName


class SupplierUpdate(SupplierContact):
    name: SupplierName | None = None


class SupplierResponse(SupplierCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
