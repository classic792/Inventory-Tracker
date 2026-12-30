from datetime import date, datetime, timedelta, timezone

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.db.models import StockTransaction as Tx, StockTransactionItem as Line
from app.db.models import Batch, BatchStatus, Item, TransactionStatus, TransactionType


DEMAND_WINDOW_DAYS = 30


def sellable_quantities(db: Session, today: date) -> dict[int, int]:
    statement = (
        select(Batch.item_id, func.sum(Batch.quantity_remaining))
        .where(Batch.status == BatchStatus.AVAILABLE, Batch.quantity_remaining > 0,
               Batch.expiry_date >= today)
        .group_by(Batch.item_id)
    )
    return dict(db.execute(statement).all())


def replenishment_rows(db: Session, today: date):
    first_day = today - timedelta(days=DEMAND_WINDOW_DAYS - 1)
    sales = (
        select(Line.item_id, func.sum(Line.base_quantity))
        .join(Tx, Line.transaction_id == Tx.id)
        .where(Tx.transaction_type == TransactionType.SALE,
               Tx.status == TransactionStatus.COMPLETED,
               Tx.created_at >= first_day, Tx.created_at < today + timedelta(days=1),
               or_(Line.is_outlier_flagged.is_(False), Line.outlier_confirmed_permanent.is_(True)))
        .group_by(Line.item_id)
    )
    sold_units = dict(db.execute(sales).all())
    sellable = sellable_quantities(db, today)
    items = db.scalars(select(Item).where(Item.is_active.is_(True)).order_by(Item.id))
    rows = []
    for item in items:
        sold = int(sold_units.get(item.id, 0))
        available = int(sellable.get(item.id, 0))
        # Round up once, in base units, without rounding the daily average first.
        lead_time_units = (sold * item.lead_time_days + DEMAND_WINDOW_DAYS - 1) // DEMAND_WINDOW_DAYS
        target = max(item.reorder_point, lead_time_units + item.safety_stock)
        rows.append({
            "item_id": item.id, "item_name": item.name, "sku": item.sku, "base_uom": item.base_uom,
            "quantity_available": available, "lead_time_days": item.lead_time_days,
            "safety_stock": item.safety_stock, "reorder_point": item.reorder_point,
            "average_daily_demand": sold / DEMAND_WINDOW_DAYS, "target_stock": target,
            "suggested_reorder_quantity": max(0, target - available),
        })
    return rows


def demand_spike(db: Session, sale: Tx, item_id: int, units: int) -> bool:
    cutoff = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=30)
    history = (
        select(func.sum(Line.base_quantity).label("units"))
        .join(Tx, Line.transaction_id == Tx.id)
        .where(Tx.transaction_type == TransactionType.SALE,
               Tx.status == TransactionStatus.COMPLETED,
               Tx.source_location_id == sale.source_location_id,
               Tx.created_at >= cutoff, Tx.id != sale.id, Line.item_id == item_id)
        .group_by(Tx.id).subquery()
    )
    count, total = db.execute(select(func.count(), func.sum(history.c.units))).one()
    return count >= 5 and units * count > 3 * total
