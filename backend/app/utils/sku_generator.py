from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.dialects.mysql import insert as mysql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from app.db.models import Item, SkuSequence


def category_prefix(name: str) -> str:
    return "".join(ch for ch in name.upper() if ch.isalnum())[:3] or "CAT"


def lock_sequence(db: Session, prefix: str) -> SkuSequence:
    # The upsert also serializes the first two requests for a new prefix.
    values = {"prefix": prefix, "last_number": "0"}
    if db.get_bind().dialect.name == "sqlite":
        stmt = sqlite_insert(SkuSequence).values(**values).on_conflict_do_nothing()
    else:
        stmt = mysql_insert(SkuSequence).values(**values)
        stmt = stmt.on_duplicate_key_update(last_number=SkuSequence.last_number)
    db.execute(stmt)
    query = select(SkuSequence).where(SkuSequence.prefix == prefix).with_for_update()
    return db.scalars(query.execution_options(populate_existing=True)).one()


def reserve_manual_sku(db: Session, sku: str) -> None:
    prefix, _, suffix = sku.rstrip().rpartition("-")
    prefix = prefix.upper()
    if not (1 <= len(prefix) <= 3 and prefix.isalnum()
            and suffix.isascii() and suffix.isdigit() and len(suffix) >= 4):
        return
    counter = lock_sequence(db, prefix)
    counter.last_number = str(max(int(counter.last_number), int(suffix)))


def generate_sku(db: Session, category_name: str) -> str:
    prefix = category_prefix(category_name)
    counter = lock_sequence(db, prefix)
    number = int(counter.last_number)
    while True:
        number += 1
        sku = f"{prefix}-{number:04d}"
        if len(sku) > 80:
            raise HTTPException(409, f"SKU sequence exhausted for {prefix}")
        # Respect database collation when checking existing manual codes.
        if db.scalar(select(Item.id).where(Item.sku == sku)) is None:
            counter.last_number = str(number)
            return sku
