from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Location
from app.routers.deps import require_admin
from app.schemas.location import LocationCreate, LocationResponse, LocationUpdate

router = APIRouter(prefix="/api/locations", tags=["locations"])


def save_location(db: Session, location: Location) -> Location:
    name = location.name
    location_id = location.id
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        if db.query(Location.id).filter(Location.name == name, Location.id != location_id).first():
            raise HTTPException(status_code=409, detail="Location name already exists") from exc
        raise
    db.refresh(location)
    return location


@router.get("", response_model=list[LocationResponse])
def list_locations(db: Session = Depends(get_db)) -> list[Location]:
    return db.query(Location).order_by(Location.name).all()


@router.post("", response_model=LocationResponse, status_code=201, dependencies=[Depends(require_admin)])
def create_location(payload: LocationCreate, db: Session = Depends(get_db)) -> Location:
    location = Location(**payload.model_dump())
    db.add(location)
    return save_location(db, location)


@router.patch("/{location_id}", response_model=LocationResponse, dependencies=[Depends(require_admin)])
def update_location(location_id: int, payload: LocationUpdate, db: Session = Depends(get_db)) -> Location:
    location = db.get(Location, location_id)
    if location is None:
        raise HTTPException(status_code=404, detail="Location not found")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(location, key, value)
    return save_location(db, location)
