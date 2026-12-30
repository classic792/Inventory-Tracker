from app.db.database import get_db
from app.db.models import Batch, StockTransaction, Supplier
from app.routers.deps import require_master_data_editor
from app.routers.master_data import (
    apply_changes,
    delete_unused,
    get_record,
    master_write,
)
from app.schemas.supplier import SupplierCreate, SupplierResponse, SupplierUpdate
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/suppliers", tags=["suppliers"])
editor = [Depends(require_master_data_editor)]


@router.get("", response_model=list[SupplierResponse])
def list_suppliers(db: Session = Depends(get_db)) -> list[Supplier]:
    return db.query(Supplier).order_by(Supplier.name).all()


@router.get("/{supplier_id}", response_model=SupplierResponse)
def get_supplier(supplier_id: int, db: Session = Depends(get_db)) -> Supplier:
    return get_record(db, Supplier, supplier_id)


@router.post("", response_model=SupplierResponse, status_code=201, dependencies=editor)
def create_supplier(payload: SupplierCreate, db: Session = Depends(get_db)) -> Supplier:
    with master_write(db):
        supplier = Supplier(**payload.model_dump())
        db.add(supplier)
    return supplier


@router.patch("/{supplier_id}", response_model=SupplierResponse, dependencies=editor)
def update_supplier(supplier_id: int, payload: SupplierUpdate, db: Session = Depends(get_db)) -> Supplier:
    with master_write(db):
        supplier = get_record(db, Supplier, supplier_id, lock=True)
        apply_changes(supplier, payload.model_dump(exclude_unset=True))
    return supplier


@router.delete("/{supplier_id}", status_code=204, dependencies=editor)
def delete_supplier(supplier_id: int, db: Session = Depends(get_db)) -> None:
    delete_unused(
        db, Supplier, supplier_id,
        Batch.supplier_id,
        StockTransaction.supplier_id,
    )
