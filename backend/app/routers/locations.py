from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Location
from app.routers.deps import require_master_data_editor
from app.schemas.location import LocationCreate, LocationResponse, LocationUpdate

router = APIRouter(prefix="/api/locations", tags=["locations"])


@router.get("", response_model=list[LocationResponse])
def list_locations(db: Session = Depends(get_db)) -> list[Location]:
    return db.query(Location).order_by(Location.name).all()


@router.post("", response_model=LocationResponse, status_code=201, dependencies=[Depends(require_master_data_editor)])
def create_location(payload: LocationCreate, db: Session = Depends(get_db)) -> Location:
    location = Location(**payload.model_dump()); db.add(location); db.commit(); db.refresh(location); return location


@router.patch("/{location_id}", response_model=LocationResponse, dependencies=[Depends(require_master_data_editor)])
def update_location(location_id: int, payload: LocationUpdate, db: Session = Depends(get_db)) -> Location:
    location = db.get(Location, location_id)
    if location is None: raise HTTPException(status_code=404, detail="Location not found")
    for key, value in payload.model_dump(exclude_unset=True).items(): setattr(location, key, value)
    db.commit(); db.refresh(location); return location
