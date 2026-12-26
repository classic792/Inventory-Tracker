from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.db.models import (
    AdjustmentType, Batch, BatchStatus, Item, Notification, StockTransaction, TransactionType,
)
from app.routers.deps import get_current_user
from app.services.forecasting import replenishment_rows, sellable_quantities
from app.services.report_queries import adjustment_query, batch_query, movement_query
from app.utils.exporters import XLSX_MEDIA_TYPE, download_report

router = APIRouter(prefix="/api/reports", tags=["reports"], dependencies=[Depends(get_current_user)])


@router.get("/dashboard")
def reports_dashboard(
    db: Session = Depends(get_db),
):
    today = date.today()

    batches = (
        db.query(Batch)
        .options(joinedload(Batch.item), joinedload(Batch.location))
        .all()
    )

    active_items = db.query(Item).filter(Item.is_active.is_(True)).all()

    total_quantity = sum(
        batch.quantity_remaining
        for batch in batches
        if batch.quantity_remaining > 0
    )

    available_batches = [
        batch for batch in batches
        if batch.status == BatchStatus.AVAILABLE
        and batch.quantity_remaining > 0
    ]

    total_value = sum(
        (
            Decimal(batch.quantity_remaining)
            * (batch.item.unit_cost or Decimal("0"))
            for batch in available_batches
        ),
        Decimal("0"),
    )

    batch_counts = dict.fromkeys((
        BatchStatus.AVAILABLE, BatchStatus.QUARANTINED, BatchStatus.IN_TRANSIT, BatchStatus.EXPIRED,
    ), 0)
    stock_by_status = {}
    for batch in batches:
        if batch.status in batch_counts:
            batch_counts[batch.status] += 1
        status_name = batch.status.value
        stock_by_status[status_name] = (
            stock_by_status.get(status_name, 0)
            + batch.quantity_remaining
        )

    item_totals = {}
    for batch in available_batches:
        item_totals[batch.item_id] = (
            item_totals.get(batch.item_id, 0)
            + batch.quantity_remaining
        )

    low_stock = []
    for item in active_items:
        quantity = item_totals.get(item.id, 0)
        if quantity <= item.reorder_point:
            low_stock.append({
                "item_id": item.id,
                "item_name": item.name,
                "sku": item.sku,
                "quantity_available": quantity,
                "reorder_point": item.reorder_point,
                "shortage": max(item.reorder_point - quantity, 0),
                "base_uom": item.base_uom,
            })

    expired = []
    near_expiry = []

    for batch in batches:
        if batch.quantity_remaining <= 0:
            continue

        record = {
            "batch_id": batch.id,
            "batch_number": batch.batch_number,
            "item_name": batch.item.name,
            "sku": batch.item.sku,
            "location": batch.location.name,
            "quantity": batch.quantity_remaining,
            "expiry_date": batch.expiry_date,
            "base_uom": batch.item.base_uom,
        }

        if batch.expiry_date < today:
            expired.append(record)
        elif batch.expiry_date <= today + timedelta(days=30):
            near_expiry.append(record)

    sellable = sellable_quantities(db, today)
    recent = db.execute(
        select(StockTransaction.id, StockTransaction.reference_number, StockTransaction.transaction_type,
               StockTransaction.status, StockTransaction.created_at, StockTransaction.source_location_id,
               StockTransaction.destination_location_id, StockTransaction.performed_by_id)
        .order_by(StockTransaction.created_at.desc(), StockTransaction.id.desc()).limit(10)
    ).mappings().all()

    return {
        "generated_at": datetime.now(),
        "summary": {
            "total_active_items": len(active_items),
            "total_batches": len(batches),
            "total_stock_quantity": total_quantity,
            "available_stock_quantity": sum(
                batch.quantity_remaining for batch in available_batches
            ),
            "stock_valuation": float(total_value),
            "low_stock_items": len(low_stock),
            "items_below_reorder_point": sum(
                sellable.get(item.id, 0) < item.reorder_point for item in active_items
            ),
            "unresolved_notifications": db.scalar(
                select(func.count()).select_from(Notification).where(Notification.is_resolved.is_(False))
            ),
            "expired_batches": len(expired),
            "near_expiry_batches": len(near_expiry),
        },
        "batch_counts_by_status": batch_counts,
        "recent_transactions": recent,
        "stock_by_status": stock_by_status,
        "low_stock": low_stock,
        "expired_stock": expired,
        "near_expiry_stock": near_expiry,
    }


@router.get("/replenishment")
def replenishment(db: Session = Depends(get_db)):
    """Forecast demand across all locations using the last 30 calendar days, including today."""
    return replenishment_rows(db, date.today())


@router.get("/movements")
def movement_report(
    start_date: date | None = None,
    end_date: date | None = None,
    item_id: int | None = None,
    location_id: int | None = None,
    transaction_type: TransactionType | None = None,
    db: Session = Depends(get_db),
):
    statement = movement_query(start_date, end_date, item_id, location_id, transaction_type)
    return db.execute(statement).mappings().all()


@router.get("/adjustments")
def adjustment_report(
    start_date: date | None = None,
    end_date: date | None = None,
    item_id: int | None = None,
    location_id: int | None = None,
    adjustment_type: AdjustmentType | None = None,
    db: Session = Depends(get_db),
):
    statement = adjustment_query(start_date, end_date, item_id, location_id, adjustment_type)
    return db.execute(statement).mappings().all()


@router.get("/export", response_class=Response, responses={200: {"content": {
    "text/csv": {"schema": {"type": "string"}},
    XLSX_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}},
}}})
def export_report(
    report_type: Literal["expiry_status", "stock_valuation", "movements", "adjustments", "inventory"],
    format: Literal["csv", "xlsx"] = "csv",
    start_date: date | None = None,
    end_date: date | None = None,
    item_id: int | None = None,
    location_id: int | None = None,
    status: BatchStatus | None = None,
    transaction_type: TransactionType | None = None,
    adjustment_type: AdjustmentType | None = None,
    db: Session = Depends(get_db),
):
    """Inclusive dates select expiry dates for expiry status, receipt dates for valuation
    and inventory, and activity dates for movements and adjustments.
    """
    if transaction_type is not None and report_type != "movements":
        raise HTTPException(422, "transaction_type applies to movements")
    if adjustment_type is not None and report_type != "adjustments":
        raise HTTPException(422, "adjustment_type applies to adjustments")
    if status is not None and report_type in {"movements", "adjustments"}:
        raise HTTPException(422, "status applies to batch reports")

    if report_type == "movements":
        statement = movement_query(start_date, end_date, item_id, location_id, transaction_type)
    elif report_type == "adjustments":
        statement = adjustment_query(start_date, end_date, item_id, location_id, adjustment_type)
    else:
        statement = batch_query(report_type, start_date, end_date, item_id, location_id, status)
    records = db.execute(statement).mappings()
    columns = list(records.keys())
    if report_type in {"inventory", "stock_valuation"}:
        columns.insert(columns.index("unit_cost") + 1, "stock_value")
    if report_type == "stock_valuation":
        columns.insert(columns.index("selling_price") + 1, "selling_value")

    def rows():
        for record in records:
            row = dict(record)
            if "unit_cost" in row:
                row["stock_value"] = row["quantity_remaining"] * row["unit_cost"]
            if "selling_price" in row:
                row["selling_value"] = row["quantity_remaining"] * row["selling_price"]
            yield [row[column] for column in columns]

    return download_report(report_type, format, columns, rows())
