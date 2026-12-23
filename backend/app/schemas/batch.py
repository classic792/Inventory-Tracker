from pydantic import BaseModel


class BatchLocationUpdate(BaseModel):
    location_id: int


class BatchLocationResponse(BaseModel):
    batch_id: int
    location_id: int
