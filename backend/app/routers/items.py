from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Category, Item
from app.routers.deps import require_master_data_editor
from app.schemas.item import ItemCreate, ItemResponse, ItemUpdate

router = APIRouter(prefix="/api/items", tags=["items"])


@router.get("", response_model=list[ItemResponse])
def list_items(db: Session = Depends(get_db)) -> list[Item]:
    return db.query(Item).order_by(Item.name).all()


@router.post("", response_model=ItemResponse, status_code=201, dependencies=[Depends(require_master_data_editor)])
def create_item(payload: ItemCreate, db: Session = Depends(get_db)) -> Item:
    if db.get(Category, payload.category_id) is None:
        raise HTTPException(status_code=400, detail="Category does not exist")
    item = Item(**payload.model_dump()); db.add(item); db.commit(); db.refresh(item); return item


@router.patch("/{item_id}", response_model=ItemResponse, dependencies=[Depends(require_master_data_editor)])
def update_item(item_id: int, payload: ItemUpdate, db: Session = Depends(get_db)) -> Item:
    item = db.get(Item, item_id)
    if item is None: raise HTTPException(status_code=404, detail="Item not found")
    values = payload.model_dump(exclude_unset=True)
    if "category_id" in values and db.get(Category, values["category_id"]) is None:
        raise HTTPException(status_code=400, detail="Category does not exist")
    for key, value in values.items(): setattr(item, key, value)
    db.commit(); db.refresh(item); return item
