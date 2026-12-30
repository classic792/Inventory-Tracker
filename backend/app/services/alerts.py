from app.db.models import AlertType, Notification, StockTransaction, StockTransactionItem


def stock_alert(tx: StockTransaction, line: StockTransactionItem,
                kind: AlertType, message: str) -> Notification:
    return Notification(transaction_id=tx.id, batch_id=line.batch_id,
                        item_id=line.item_id, alert_type=kind, message=message)
