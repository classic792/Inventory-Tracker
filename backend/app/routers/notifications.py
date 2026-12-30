from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import Notification, User
from app.routers.deps import get_current_user, is_manager_role, require_manager
from app.routers.master_data import master_write
from app.schemas.notification import NotificationResponse

router = APIRouter(prefix="/api/notifications", tags=["notifications"])


def visible(user: User):
    return select(Notification).where(
        or_(Notification.user_id.is_(None), Notification.user_id == user.id)
    )


def present(row: Notification, user: User):
    return NotificationResponse.model_validate(row).model_copy(
        update={"can_resolve": is_manager_role(user.role.role_name)}
    )


@router.get("", response_model=list[NotificationResponse])
def feed(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(visible(user).order_by(Notification.created_at.desc(), Notification.id.desc()))
    return [present(row, user) for row in rows]


def update_task(db, user, task_id, *, resolve):
    with master_write(db):
        row = db.scalar(visible(user).where(Notification.id == task_id).with_for_update())
        if row is None:
            raise HTTPException(404, "Notification not found")
        if resolve:
            row.is_resolved = True
        else:
            row.is_read = True
        return present(row, user)


@router.patch("/{task_id}/read", response_model=NotificationResponse)
def mark_read(task_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return update_task(db, user, task_id, resolve=False)


@router.patch("/{task_id}/resolve", response_model=NotificationResponse)
def resolve_task(task_id: int, user: User = Depends(require_manager), db: Session = Depends(get_db)):
    return update_task(db, user, task_id, resolve=True)
