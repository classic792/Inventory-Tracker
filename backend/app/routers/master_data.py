from contextlib import contextmanager
from typing import TypeVar

from fastapi import HTTPException
from sqlalchemy import delete, exists, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.models import Base

Record = TypeVar("Record", bound=Base)


@contextmanager
def master_write(db: Session):
    """Use one transaction for checks, counter changes, and the resource write."""
    try:
        connection = db.connection()
        if connection.dialect.name == "sqlite":
            # SQLite ignores FOR UPDATE. Reserve the writer before reading.
            if not connection.connection.driver_connection.in_transaction:
                connection.exec_driver_sql("BEGIN IMMEDIATE")
        yield
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "A unique value or linked record conflicts with this change") from exc
    except Exception:
        db.rollback()
        raise


def get_record(db: Session, model: type[Record], record_id: int, *, lock: bool = False) -> Record:
    record = db.get(model, record_id, with_for_update=True if lock else None)
    if record is None:
        raise HTTPException(404, f"{model.__name__} not found")
    return record


def apply_changes(record: Base, values: dict) -> None:
    columns = inspect(type(record)).columns
    for name, value in values.items():
        if value is None and not columns[name].nullable:
            raise HTTPException(422, f"{name} cannot be null")
        setattr(record, name, value)


def delete_unused(db: Session, model: type[Record], record_id: int, *references) -> None:
    with master_write(db):
        get_record(db, model, record_id, lock=True)
        statement = delete(model).where(model.id == record_id)
        for foreign_key in references:
            statement = statement.where(~exists().where(foreign_key == record_id))
        result = db.execute(statement.execution_options(synchronize_session=False))
        if result.rowcount != 1:
            raise HTTPException(409, f"{model.__name__} is in use")
