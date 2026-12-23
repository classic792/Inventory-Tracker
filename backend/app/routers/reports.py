
import csv
import io
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.db.database import get_db
from app.db.models import (
    Batch,
    BatchStatus,
    Item,
    StockAdjustment,
    StockTransaction,
    StockTransactionItem,
    TransactionStatus,
    TransactionType,
    User,
)
from app.routers.deps import get_current_user

router = APIRouter(prefix="/api/reports", tags=["reports"])


def date_filters(start_date, end_date):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(400, "Start date cannot be after end date")

    start = datetime.combine(start_date, time.min) if start_date else None
    end = (
        datetime.combine(end_date + timedelta(days=1), time.min)
        if end_date
        else None
    )
    return start, end


def transaction_query(db, start_date=None, end_date=None):
    query = db.query(StockTransaction).options(
        joinedload(StockTransaction.items).joinedload(StockTransactionItem.item),
        joinedload(StockTransaction.performed_by),
        joinedload(StockTransaction.source_location),
        joinedload(StockTransaction.destination_location),
    )

    start, end = date_filters(start_date, end_date)

    if start:
        query = query.filter(StockTransaction.created_at >= start)
    if end:
        query = query.filter(StockTransaction.created_at < end)

    return query


@router.get("/dashboard")
def reports_dashboard(
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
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

    stock_by_status = {}
    for batch in batches:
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
            "expired_batches": len(expired),
            "near_expiry_batches": len(near_expiry),
        },
        "stock_by_status": stock_by_status,
        "low_stock": low_stock,
        "expired_stock": expired,
        "near_expiry_stock": near_expiry,
    }


@router.get("/movements")
def movement_report(
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    records = (
        transaction_query(db, start_date, end_date)
        .order_by(StockTransaction.created_at.desc())
        .all()
    )

    results = []

    for record in records:
        for line in record.items:
            reference = record.reference_number or ""

            if reference.startswith("TRF-"):
                movement = "TRANSFER"
            elif reference.startswith("ISS-"):
                movement = "STOCK ISSUE"
            else:
                movement = record.transaction_type.value

            results.append({
                "transaction_id": record.id,
                "reference_number": reference,
                "movement_type": movement,
                "transaction_type": record.transaction_type.value,
                "status": record.status.value,
                "item_name": line.item.name,
                "sku": line.item.sku,
                "quantity": line.base_quantity,
                "unit": line.item.base_uom,
                "source_location": (
                    record.source_location.name
                    if record.source_location else None
                ),
                "destination_location": (
                    record.destination_location.name
                    if record.destination_location else None
                ),
                "performed_by": (
                    record.performed_by.full_name
                    if record.performed_by else None
                ),
                "created_at": record.created_at,
            })

    return results


@router.get("/adjustments")
def adjustment_report(
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    start, end = date_filters(start_date, end_date)

    query = db.query(StockAdjustment).options(
        joinedload(StockAdjustment.item),
        joinedload(StockAdjustment.batch),
        joinedload(StockAdjustment.location),
        joinedload(StockAdjustment.performed_by),
        joinedload(StockAdjustment.approved_by),
    )

    if start:
        query = query.filter(StockAdjustment.created_at >= start)
    if end:
        query = query.filter(StockAdjustment.created_at < end)

    records = query.order_by(StockAdjustment.created_at.desc()).all()

    return [
        {
            "id": record.id,
            "item_name": record.item.name,
            "sku": record.item.sku,
            "batch_number": record.batch.batch_number,
            "location": record.location.name,
            "adjustment_type": record.adjustment_type.value,
            "reason_code": record.reason_code,
            "expected_quantity": record.expected_quantity,
            "counted_quantity": record.counted_quantity,
            "quantity_delta": record.quantity_delta,
            "performed_by": record.performed_by.full_name,
            "approved_by": record.approved_by.full_name,
            "notes": record.notes,
            "created_at": record.created_at,
        }
        for record in records
    ]


@router.get("/export")
def export_report(
    report_type: str = Query(...),
    start_date: date | None = None,
    end_date: date | None = None,
    db: Session = Depends(get_db),
    _user: User = Depends(get_current_user),
):
    if report_type not in {"inventory", "movements", "adjustments"}:
        raise HTTPException(
            400,
            "Report type must be inventory, movements, or adjustments",
        )

    if report_type == "inventory":
        batches = (
            db.query(Batch)
            .options(joinedload(Batch.item), joinedload(Batch.location))
            .order_by(Batch.id)
            .all()
        )

        rows = [
            {
                "batch_id": batch.id,
                "batch_number": batch.batch_number,
                "item_name": batch.item.name,
                "sku": batch.item.sku,
                "location": batch.location.name,
                "quantity_received": batch.quantity_received,
                "quantity_remaining": batch.quantity_remaining,
                "unit": batch.item.base_uom,
                "unit_cost": float(batch.item.unit_cost or 0),
                "stock_value": float(
                    Decimal(batch.quantity_remaining)
                    * (batch.item.unit_cost or Decimal("0"))
                ),
                "status": batch.status.value,
                "expiry_date": batch.expiry_date,
            }
            for batch in batches
        ]

    elif report_type == "movements":
        rows = movement_report(
            start_date=start_date,
            end_date=end_date,
            db=db,
            _user=_user,
        )

    else:
        rows = adjustment_report(
            start_date=start_date,
            end_date=end_date,
            db=db,
            _user=_user,
        )

    output = io.StringIO()
    if rows:
        writer = csv.DictWriter(output, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    else:
        writer = csv.writer(output)
        writer.writerow(["No records found"])

    filename = f"stockflow_{report_type}_{date.today().isoformat()}.csv"

    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"'
        },
    )
