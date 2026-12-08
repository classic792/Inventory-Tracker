from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Batch, Category, Item, Notification, StockAdjustment, StockTransactionItem
from app.routers.deps import require_master_data_editor
from app.routers.master_data import apply_changes, delete_unused, get_record, master_write
from app.schemas.item import ItemCreate, ItemResponse, ItemUpdate
from app.utils.sku_generator import generate_sku, reserve_manual_sku

router = APIRouter(prefix="/api/items", tags=["items"])
editor = [Depends(require_master_data_editor)]


def item_category(db: Session, category_id: int) -> Category:
    category = db.get(Category, category_id)
    if category is None:
        raise HTTPException(400, "Category does not exist")
    return category


def validate_expiry(item: Item) -> None:
    if item.first_expiry_alert_days <= item.second_expiry_alert_days:
        raise HTTPException(422, "first_expiry_alert_days must exceed second_expiry_alert_days")


@router.get("", response_model=list[ItemResponse])
def list_items(db: Session = Depends(get_db)) -> list[Item]:
    return db.query(Item).order_by(Item.name).all()


@router.get("/lookup", response_model=list[ItemResponse])
def lookup_items(code: str = Query(min_length=1), db: Session = Depends(get_db)) -> list[Item]:
    if not code.strip():
        raise HTTPException(422, "code cannot be blank")
    matches = or_(Item.sku == code, Item.barcode == code, Item.outer_pack_barcode == code)
    return list(db.scalars(select(Item).where(matches).order_by(Item.id)))


@router.get("/{item_id}", response_model=ItemResponse)
def get_item(item_id: int, db: Session = Depends(get_db)) -> Item:
    return get_record(db, Item, item_id)


@router.post("", response_model=ItemResponse, status_code=201, dependencies=editor)
def create_item(payload: ItemCreate, db: Session = Depends(get_db)) -> Item:
    with master_write(db):
        category = item_category(db, payload.category_id)
        item = Item(**payload.model_dump())
        validate_expiry(item)
        if item.sku is None:
            item.sku = generate_sku(db, category.name)
        else:
            reserve_manual_sku(db, item.sku)
        db.add(item)
    return item


@router.patch("/{item_id}", response_model=ItemResponse, dependencies=editor)
def update_item(item_id: int, payload: ItemUpdate, db: Session = Depends(get_db)) -> Item:
    with master_write(db):
        item = get_record(db, Item, item_id, lock=True)
        values = payload.model_dump(exclude_unset=True)
        apply_changes(item, values)
        if "first_expiry_alert_days" in values or "second_expiry_alert_days" in values:
            validate_expiry(item)
        if "category_id" in values:
            item_category(db, item.category_id)
        if "sku" in values:
            reserve_manual_sku(db, item.sku)
    return item


@router.delete("/{item_id}", status_code=204, dependencies=editor)
def delete_item(item_id: int, db: Session = Depends(get_db)) -> None:
    delete_unused(db, Item, item_id, Batch.item_id, StockAdjustment.item_id,
                  StockTransactionItem.item_id, Notification.item_id)
