from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, joinedload

from app.core.security import decode_access_token
from app.db.database import get_db
from app.db.models import User

bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    user_id = decode_access_token(credentials.credentials)
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user_id).first()
    if user is None or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive or unknown user")
    return user


def require_permissions(
    *, role_names: set[str] | None = None, flag: str | None = None
) -> Callable:
    def dependency(user: User = Depends(get_current_user)) -> User:
        normalized_roles = {value.casefold() for value in (role_names or set())}
        if normalized_roles and user.role.role_name.casefold() not in normalized_roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient role permissions")
        if flag is not None and not bool(getattr(user.role, flag, False)):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
        return user

    return dependency


require_master_data_editor = require_permissions(flag="can_edit_master_data")
require_adjustment_approver = require_permissions(flag="can_approve_adjustments")
require_admin = require_permissions(role_names={"admin"})


def is_manager_role(role_name: str) -> bool:
    name = role_name.casefold()
    return name in {"admin", "supervisor"} or "manager" in name


def require_manager(user: User = Depends(get_current_user)) -> User:
    if not is_manager_role(user.role.role_name):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Manager role required")
    return user
