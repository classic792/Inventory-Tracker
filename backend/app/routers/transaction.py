from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import User
from app.routers.deps import get_current_user
from app.routers.master_data import master_write
from app.schemas.transaction import TransactionCreate, TransactionResult
from app.services.stock_engine import post_transaction

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


@router.post("", status_code=201)
def create_transaction(payload: TransactionCreate, db: Session = Depends(get_db),
                       user: User = Depends(get_current_user)) -> TransactionResult:
    with master_write(db):
        return post_transaction(db, payload, user.id)
