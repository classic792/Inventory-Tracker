from app.db.database import get_db
from app.db.models import Batch, StockTransaction, Supplier
from app.routers.deps import require_master_data_editor
from app.routers.master_data import (
    apply_changes,
    delete_unused,
    get_record,
    master_write,
)
from app.schemas.supplier import PartyCreate, PartyResponse, PartyUpdate
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/parties", tags=["parties"])
editor = [Depends(require_master_data_editor)]


@router.get("", response_model=list[PartyResponse])
def list_parties(db: Session = Depends(get_db)) -> list[Supplier]:
    return db.query(Supplier).order_by(Supplier.name).all()


@router.get("/{party_id}", response_model=PartyResponse)
def get_party(party_id: int, db: Session = Depends(get_db)) -> Supplier:
    return get_record(db, Supplier, party_id)


@router.post("", response_model=PartyResponse, status_code=201, dependencies=editor)
def create_party(payload: PartyCreate, db: Session = Depends(get_db)) -> Supplier:
    with master_write(db):
        party = Supplier(**payload.model_dump())
        db.add(party)
    return party


@router.patch("/{party_id}", response_model=PartyResponse, dependencies=editor)
def update_party(party_id: int, payload: PartyUpdate, db: Session = Depends(get_db)) -> Supplier:
    with master_write(db):
        party = get_record(db, Supplier, party_id, lock=True)
        apply_changes(party, payload.model_dump(exclude_unset=True))
    return party


@router.delete("/{party_id}", status_code=204, dependencies=editor)
def delete_party(party_id: int, db: Session = Depends(get_db)) -> None:
    delete_unused(
        db, Supplier, party_id,
        Batch.supplier_id,
        StockTransaction.supplier_id,
    )
