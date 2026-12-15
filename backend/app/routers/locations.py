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

router = APIRouter(prefix="/api/locations", tags=["locations"])
editor = [Depends(require_master_data_editor)]


@router.get("", response_model=list[LocationResponse])
def list_locations(db: Session = Depends(get_db)) -> list[Location]:
    return db.query(Location).order_by(Location.name).all()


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
