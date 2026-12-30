from collections import Counter
from datetime import date
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    AlertType, Batch, BatchStatus as State, Item, Location, StockTransaction as Tx,
    StockTransactionItem as Line, Supplier, TransactionStatus as Status, TransactionType as Kind,
)
from app.schemas.transaction import Movement, MovementResult, TransactionCreate, TransactionResult
from app.services.alerts import stock_alert
from app.services.file_storage import photo_path
from app.services.forecasting import demand_spike


def locked(db, model, key):
    record = db.get(model, key, with_for_update=True)
    if record is None:
        raise HTTPException(404, f"{model.__name__} {key} not found")
    if not getattr(record, "is_active", True):
        raise HTTPException(409, f"{model.__name__} {key} is inactive")
    return record


def normalize(item: Item, line: Movement) -> int:
    units = line.scanned_quantity
    if line.scanned_uom == item.pack_uom:
        units *= item.pack_conversion_factor
    elif line.scanned_uom != item.base_uom:
        raise HTTPException(422, "Unknown unit of measure")
    if not 0 < units <= 2147483647:
        raise HTTPException(422, "Invalid base quantity")
    return units


def deduct(batch: Batch, units: int, required: State):
    if batch.status != required or batch.quantity_remaining < units:
        raise HTTPException(409, "Batch unavailable or insufficient stock")
    if batch.expiry_date < date.today():
        raise HTTPException(409, "Batch has expired")
    batch.quantity_remaining -= units
    if not batch.quantity_remaining:
        batch.status = State.DEPLETED


def credit(db: Session, tx: Tx, line: Movement, original: Batch | None,
           units: int, state: State) -> Batch:
    lot = original or line
    supplier = original.supplier_id if original else tx.supplier_id
    if original and tx.supplier_id is not None and supplier != tx.supplier_id:
        raise HTTPException(409, "Batch supplier does not match")
    if state != State.QUARANTINED and lot.expiry_date < date.today():
        raise HTTPException(409, "Batch has expired")
    location = tx.source_location_id if state == State.IN_TRANSIT else tx.destination_location_id
    target = None
    # Each dispatch line has its own transit balance, even for identical lots.
    if state != State.IN_TRANSIT:
        if original and original.location_id == location and original.status in (state, State.DEPLETED):
            target = original
        else:
            target = db.scalar(select(Batch).where(
                Batch.item_id == line.item_id, Batch.location_id == location,
                Batch.supplier_id == supplier, Batch.batch_number == lot.batch_number,
                Batch.expiry_date == lot.expiry_date, Batch.status == state,
            ).order_by(Batch.id).limit(1).with_for_update())
    if target is None:
        target = Batch(item_id=line.item_id, location_id=location, supplier_id=supplier,
                       batch_number=lot.batch_number, manufacturing_date=lot.manufacturing_date,
                       expiry_date=lot.expiry_date, quantity_received=0, quantity_remaining=0)
        db.add(target)
    if tx.transaction_type == Kind.RECEIVING and line.manufacturing_date:
        if target.manufacturing_date and target.manufacturing_date != line.manufacturing_date:
            raise HTTPException(409, "Manufacturing date conflicts with this batch")
        target.manufacturing_date = line.manufacturing_date
    if target.quantity_received + units > 2147483647 or target.quantity_remaining + units > 2147483647:
        raise HTTPException(409, "Batch quantity exceeds storage limit")
    target.status = state
    target.quantity_received += units
    target.quantity_remaining += units
    target.date_photo_url = line.date_photo_url or target.date_photo_url or lot.date_photo_url
    db.flush()
    return target


def receive_transfer(db: Session, tx: Tx, line: Movement, batch: Batch, units: int):
    dispatch = db.scalar(select(Tx).join(Line).where(
        # Dedicated TRF dispatches require a different receiving user in /api/transfers.
        Tx.reference_number.startswith("TX-"),
        Line.batch_id == batch.id, Tx.transaction_type == Kind.TRANSFER_OUT,
        Tx.status == Status.IN_TRANSIT, Tx.source_location_id == tx.source_location_id,
        Tx.destination_location_id == tx.destination_location_id,
    ).with_for_update())
    if not dispatch:
        raise HTTPException(409, "No open dispatch for this batch and route")
    deduct(batch, units, State.IN_TRANSIT)
    target = credit(db, tx, line, batch, units, State.AVAILABLE)
    pending = db.scalar(select(Batch.id).join(Line, Line.batch_id == Batch.id).where(
        Line.transaction_id == dispatch.id, Batch.status == State.IN_TRANSIT,
    ).with_for_update())
    if pending is None:
        dispatch.status = Status.COMPLETED
    return target


def move(db: Session, tx: Tx, line: Movement, batch: Batch | None, units: int) -> Batch:
    kind = tx.transaction_type
    if batch and batch.item_id != line.item_id:
        raise HTTPException(422, "Batch belongs to another item")
    if kind in (Kind.SALE, Kind.TRANSFER_OUT, Kind.TRANSFER_IN):
        if batch.location_id != tx.source_location_id:
            raise HTTPException(409, "Incorrect source location")
        if kind == Kind.TRANSFER_IN:
            return receive_transfer(db, tx, line, batch, units)
        deduct(batch, units, State.AVAILABLE)
        if kind == Kind.SALE:
            return batch
        return credit(db, tx, line, batch, units, State.IN_TRANSIT)

    if batch and batch.status == State.IN_TRANSIT:
        raise HTTPException(409, "Use TRANSFER_IN for transit stock")
    if kind == Kind.RECEIVING and batch:
        if batch.location_id != tx.destination_location_id or batch.status not in (
            State.AVAILABLE, State.DEPLETED
        ):
            raise HTTPException(409, "Invalid receiving batch")
    state = State.QUARANTINED if kind == Kind.RETURN_QUARANTINE else State.AVAILABLE
    return credit(db, tx, line, batch, units, state)


def post_transaction(db: Session, payload: TransactionCreate, user_id: int) -> TransactionResult:
    kind = payload.transaction_type
    for line in payload.items:
        if line.date_photo_url:
            photo_path(line.date_photo_url.rsplit("/", 1)[-1])
    locations = {payload.source_location_id, payload.destination_location_id} - {None}
    for key in sorted(locations):
        locked(db, Location, key)
    if payload.supplier_id is not None:
        locked(db, Supplier, payload.supplier_id)
    # Lock parent items even when a matching destination batch does not yet exist.
    items = {key: locked(db, Item, key) for key in sorted({x.item_id for x in payload.items})}
    batches = {key: locked(db, Batch, key)
               for key in sorted({x.batch_id for x in payload.items if x.batch_id})}
    tx = Tx(**payload.model_dump(exclude={"items"}), performed_by_id=user_id,
            reference_number=f"TX-{uuid4().hex}",
            status=Status.IN_TRANSIT if kind == Kind.TRANSFER_OUT else Status.COMPLETED)
    db.add(tx)
    db.flush()
    quantities = [normalize(items[x.item_id], x) for x in payload.items]
    totals = Counter()
    for line, units in zip(payload.items, quantities):
        totals[line.item_id] += units
    spikes = {key for key, total in totals.items()
              if kind == Kind.SALE and demand_spike(db, tx, key, total)}
    notified = set()
    results = []
    for line, units in zip(payload.items, quantities):
        batch = move(db, tx, line, batches.get(line.batch_id), units)
        entry = Line(transaction_id=tx.id, item_id=line.item_id, batch_id=batch.id,
                     scanned_uom=line.scanned_uom, scanned_quantity=line.scanned_quantity,
                     expected_quantity=line.expected_quantity, unit_price=line.unit_price,
                     base_quantity=units, is_outlier_flagged=line.item_id in spikes)
        db.add(entry)
        mismatch = (kind == Kind.RECEIVING and line.expected_quantity is not None
                    and line.expected_quantity != units)
        if mismatch:
            tx.status = Status.FLAGGED_MISMATCH
            db.add(stock_alert(tx, entry, AlertType.DOCK_MISMATCH,
                               f"Expected {line.expected_quantity} units, received {units}"))
        if entry.is_outlier_flagged and line.item_id not in notified:
            db.add(stock_alert(tx, entry, AlertType.OUTLIER_SPIKE,
                               f"Unusual sale of {totals[line.item_id]} units"))
            notified.add(line.item_id)
        results.append(MovementResult(item_id=line.item_id, batch_id=batch.id,
                                      base_quantity=units, mismatch=mismatch,
                                      is_outlier_flagged=entry.is_outlier_flagged))
    return TransactionResult(id=tx.id, reference_number=tx.reference_number,
                             transaction_type=kind, status=tx.status, items=results)
