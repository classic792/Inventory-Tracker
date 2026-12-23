from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import StockTransaction as Tx, StockTransactionItem as Line
from app.db.models import TransactionStatus, TransactionType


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
