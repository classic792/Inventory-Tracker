from typing import Annotated

from app.db.models import PartyType
from pydantic import BaseModel, ConfigDict, Field

PartyName = Annotated[str, Field(min_length=1, max_length=150)]


class PartyContact(BaseModel):
    contact_person: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    email: str | None = Field(default=None, max_length=120)
    address: str | None = None


class PartyCreate(PartyContact):
    name: PartyName
    party_type: PartyType = PartyType.SUPPLIER


class PartyUpdate(PartyContact):
    name: PartyName | None = None
    party_type: PartyType | None = None


class PartyResponse(PartyCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
