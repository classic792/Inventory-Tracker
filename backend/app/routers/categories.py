from app.db.database import get_db
from app.db.models import Category, Item
from app.routers.deps import require_master_data_editor
from app.routers.master_data import (
    apply_changes,
    delete_unused,
    get_record,
    master_write,
)
from app.schemas.category import CategoryCreate, CategoryResponse, CategoryUpdate
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

router = APIRouter(prefix="/api/categories", tags=["categories"])
editor = [Depends(require_master_data_editor)]


@router.get("", response_model=list[CategoryResponse])
def list_categories(db: Session = Depends(get_db)) -> list[Category]:
    return db.query(Category).order_by(Category.name).all()


@router.get("/{category_id}", response_model=CategoryResponse)
def get_category(category_id: int, db: Session = Depends(get_db)) -> Category:
    return get_record(db, Category, category_id)


@router.post("", response_model=CategoryResponse, status_code=201, dependencies=editor)
def create_category(payload: CategoryCreate, db: Session = Depends(get_db)) -> Category:
    with master_write(db):
        category = Category(**payload.model_dump())
        db.add(category)
    return category


@router.patch("/{category_id}", response_model=CategoryResponse, dependencies=editor)
def update_category(category_id: int, payload: CategoryUpdate, db: Session = Depends(get_db)) -> Category:
    with master_write(db):
        category = get_record(db, Category, category_id, lock=True)
        apply_changes(category, payload.model_dump(exclude_unset=True))
    return category


@router.delete("/{category_id}", status_code=204, dependencies=editor)
def delete_category(category_id: int, db: Session = Depends(get_db)) -> None:
    delete_unused(
        db, Category, category_id,
        Item.category_id,
    )
