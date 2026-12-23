from datetime import date, timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Batch, BatchStatus, Item
from app.routers.deps import get_current_user

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])


@router.get("/stats", dependencies=[Depends(get_current_user)])
def get_dashboard_stats(db: Session = Depends(get_db)):
    active_items = db.query(Item).filter(Item.is_active.is_(True)).all()

    total_items = len(active_items)

    available_quantities = (
        db.query(
            Batch.item_id,
            func.sum(Batch.quantity_remaining).label("total_quantity"),
        )
        .filter(
            Batch.status == BatchStatus.AVAILABLE,
            Batch.quantity_remaining > 0,
        )
        .group_by(Batch.item_id)
        .all()
    )

    stock_by_item = {
        item_id: int(quantity or 0)
        for item_id, quantity in available_quantities
    }

    total_stock = sum(stock_by_item.values())

    low_stock_items = sum(
        1
        for item in active_items
        if stock_by_item.get(item.id, 0) <= item.reorder_point
    )

    inventory_value = sum(
        stock_by_item.get(item.id, 0) * float(item.unit_cost)
        for item in active_items
    )

    expiring_batches = (
        db.query(Batch)
        .filter(
            Batch.status == BatchStatus.AVAILABLE,
            Batch.quantity_remaining > 0,
            Batch.expiry_date >= date.today(),
            Batch.expiry_date <= date.today() + timedelta(days=30),
        )
        .count()
    )

    return {
        "total_items": total_items,
        "total_stock": total_stock,
        "low_stock_items": low_stock_items,
        "inventory_value": round(inventory_value, 2),
        "expiring_batches": expiring_batches,
    }
