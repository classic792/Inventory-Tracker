from datetime import date, datetime, time, timedelta

from fastapi import HTTPException
from sqlalchemy import String, case, cast, or_, select
from sqlalchemy.orm import aliased

from app.db.models import (
    Batch, Item, Location, StockAdjustment, StockTransaction as Tx,
    StockTransactionItem as Line, User,
)


def within_dates(statement, column, start_date, end_date, *, timestamp=True):
    if start_date and end_date and start_date > end_date:
        raise HTTPException(400, "Start date cannot be after end date")
    if start_date:
        start = datetime.combine(start_date, time.min) if timestamp else start_date
        statement = statement.where(column >= start)
    if end_date:
        end = datetime.combine(end_date, time.max) if timestamp else end_date
        statement = statement.where(column <= end)
    return statement


def movement_query(start_date, end_date, item_id, location_id, transaction_type):
    source = aliased(Location)
    destination = aliased(Location)
    movement_type = case(
        (Tx.reference_number.startswith("TRF-"), "TRANSFER"),
        (Tx.reference_number.startswith("ISS-"), "STOCK ISSUE"),
        else_=cast(Tx.transaction_type, String),
    )
    statement = (
        select(
            Tx.id.label("transaction_id"), Tx.reference_number, movement_type.label("movement_type"),
            Tx.transaction_type, Tx.status, Item.name.label("item_name"), Item.sku,
            Line.base_quantity.label("quantity"), Item.base_uom.label("unit"),
            source.name.label("source_location"), destination.name.label("destination_location"),
            User.full_name.label("performed_by"), Tx.created_at, Line.id.label("transaction_item_id"),
            Line.item_id, Line.is_outlier_flagged, Line.outlier_confirmed_permanent,
        )
        .select_from(Line).join(Tx, Line.transaction_id == Tx.id).join(Item, Line.item_id == Item.id)
        .join(User, Tx.performed_by_id == User.id)
        .outerjoin(source, Tx.source_location_id == source.id)
        .outerjoin(destination, Tx.destination_location_id == destination.id)
        .order_by(Tx.created_at.desc(), Tx.id.desc(), Line.id)
    )
    if item_id is not None:
        statement = statement.where(Line.item_id == item_id)
    if location_id is not None:
        statement = statement.where(or_(Tx.source_location_id == location_id,
                                        Tx.destination_location_id == location_id))
    if transaction_type is not None:
        statement = statement.where(Tx.transaction_type == transaction_type)
    return within_dates(statement, Tx.created_at, start_date, end_date)


def adjustment_query(start_date, end_date, item_id, location_id, adjustment_type):
    adjustment = StockAdjustment
    approver = aliased(User)
    statement = (
        select(
            adjustment.id, Item.name.label("item_name"), Item.sku, Batch.batch_number,
            Location.name.label("location"), adjustment.adjustment_type, adjustment.reason_code,
            adjustment.expected_quantity, adjustment.counted_quantity, adjustment.quantity_delta,
            User.full_name.label("performed_by"), approver.full_name.label("approved_by"),
            adjustment.notes, adjustment.created_at,
        )
        .select_from(adjustment).join(adjustment.item).join(adjustment.batch).join(adjustment.location)
        .join(adjustment.performed_by).join(approver, adjustment.approved_by)
        .order_by(adjustment.created_at.desc(), adjustment.id.desc())
    )
    if item_id is not None:
        statement = statement.where(adjustment.item_id == item_id)
    if location_id is not None:
        statement = statement.where(adjustment.location_id == location_id)
    if adjustment_type is not None:
        statement = statement.where(adjustment.adjustment_type == adjustment_type)
    return within_dates(statement, adjustment.created_at, start_date, end_date)


def batch_query(report_type, start_date, end_date, item_id, location_id, status):
    columns = [Batch.id.label("batch_id"), Batch.batch_number, Item.name.label("item_name"),
               Item.sku, Location.name.label("location")]
    if report_type == "inventory":
        columns.append(Batch.quantity_received)
    columns.extend([Batch.quantity_remaining, Item.base_uom.label("unit")])
    if report_type in {"inventory", "stock_valuation"}:
        columns.append(Item.unit_cost)
    if report_type == "stock_valuation":
        columns.extend([Item.selling_price, Batch.received_at])
    columns.extend([Batch.status, Batch.expiry_date])
    if report_type == "expiry_status":
        today = date.today()
        columns.append(case(
            (Batch.expiry_date < today, "EXPIRED"),
            (Batch.expiry_date <= today + timedelta(days=30), "EXPIRING_SOON"),
            else_="CURRENT",
        ).label("expiry_band"))
    statement = select(*columns).select_from(Batch).join(Batch.item).join(Batch.location).order_by(Batch.id)
    if report_type != "inventory":
        statement = statement.where(Batch.quantity_remaining > 0)
    if item_id is not None:
        statement = statement.where(Batch.item_id == item_id)
    if location_id is not None:
        statement = statement.where(Batch.location_id == location_id)
    if status is not None:
        statement = statement.where(Batch.status == status)
    if report_type == "expiry_status":
        return within_dates(statement, Batch.expiry_date, start_date, end_date, timestamp=False)
    return within_dates(statement, Batch.received_at, start_date, end_date)
