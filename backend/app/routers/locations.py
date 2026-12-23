<<<<<<< HEAD
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Location
from app.routers.deps import require_admin
from app.schemas.location import LocationCreate, LocationResponse, LocationUpdate

=======
from app.db.database import get_db
from app.db.models import Batch, Location, StockAdjustment, StockTransaction
from app.routers.deps import require_master_data_editor
from app.routers.master_data import (
    apply_changes,
    delete_unused,
    get_record,
    master_write,
)
from app.schemas.location import LocationCreate, LocationResponse, LocationUpdate
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

>>>>>>> a8145807593cb2fed1d6f123f89a762877cd6b9e
router = APIRouter(prefix="/api/locations", tags=["locations"])
editor = [Depends(require_master_data_editor)]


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


<<<<<<< HEAD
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
=======
@router.get("/{location_id}", response_model=LocationResponse)
def get_location(location_id: int, db: Session = Depends(get_db)) -> Location:
    return get_record(db, Location, location_id)


@router.post("", response_model=LocationResponse, status_code=201, dependencies=editor)
def create_location(payload: LocationCreate, db: Session = Depends(get_db)) -> Location:
    with master_write(db):
        location = Location(**payload.model_dump())
        db.add(location)
    return location


@router.patch("/{location_id}", response_model=LocationResponse, dependencies=editor)
def update_location(location_id: int, payload: LocationUpdate, db: Session = Depends(get_db)) -> Location:
    with master_write(db):
        location = get_record(db, Location, location_id, lock=True)
        apply_changes(location, payload.model_dump(exclude_unset=True))
    return location


@router.delete("/{location_id}", status_code=204, dependencies=editor)
def delete_location(location_id: int, db: Session = Depends(get_db)) -> None:
    delete_unused(
        db, Location, location_id,
        Batch.location_id,
        StockAdjustment.location_id,
        StockTransaction.source_location_id,
        StockTransaction.destination_location_id,
    )
>>>>>>> a8145807593cb2fed1d6f123f89a762877cd6b9e
