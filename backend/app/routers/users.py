from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.core.security import hash_password
from app.db.database import get_db
from app.db.models import Role, User
from app.routers.deps import require_admin
from app.schemas.user import SupervisorPinUpdate, UserCreate, UserResponse, UserUpdate

router = APIRouter(prefix="/api/users", tags=["users"])


def serialize_user(user: User) -> UserResponse:
    return UserResponse(
        id=user.id, role_id=user.role_id, role_name=user.role.role_name,
        full_name=user.full_name, email=user.email, phone_number=user.phone_number,
        is_active=user.is_active, created_at=user.created_at,
    )


@router.post("", response_model=UserResponse, status_code=status.HTTP_201_CREATED, dependencies=[Depends(require_admin)])
def create_user(payload: UserCreate, db: Session = Depends(get_db)) -> UserResponse:
    if db.query(User).filter(User.email == str(payload.email).lower()).first():
        raise HTTPException(status_code=409, detail="Email already exists")
    if db.get(Role, payload.role_id) is None:
        raise HTTPException(status_code=400, detail="Role does not exist")
    user = User(
        **payload.model_dump(exclude={"password", "email"}),
        email=str(payload.email).lower(),
        password_hash=hash_password(payload.password),
    )
    db.add(user); db.commit(); db.refresh(user)
    return serialize_user(user)


@router.get("", response_model=list[UserResponse], dependencies=[Depends(require_admin)])
def list_users(db: Session = Depends(get_db)) -> list[UserResponse]:
    users = db.query(User).options(joinedload(User.role)).order_by(User.id).all()
    return [serialize_user(user) for user in users]

@router.get("/roles", dependencies=[Depends(require_admin)])
def list_roles(db: Session = Depends(get_db)):
    roles = db.query(Role).order_by(Role.id).all()

    return [
        {
            "id": role.id,
            "role_name": role.role_name,
            "description": role.description,
            "can_approve_adjustments": role.can_approve_adjustments,
            "can_edit_master_data": role.can_edit_master_data,
        }
        for role in roles
    ]


@router.patch("/{user_id}", response_model=UserResponse, dependencies=[Depends(require_admin)])
def update_user(user_id: int, payload: UserUpdate, db: Session = Depends(get_db)) -> UserResponse:
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    values = payload.model_dump(exclude_unset=True)
    if "password" in values:
        values["password_hash"] = hash_password(values.pop("password"))
    if "email" in values:
        values["email"] = str(values["email"]).lower()
    if "role_id" in values and db.get(Role, values["role_id"]) is None:
        raise HTTPException(status_code=400, detail="Role does not exist")
    for key, value in values.items(): setattr(user, key, value)
    db.commit(); db.refresh(user)
    return serialize_user(user)


@router.patch("/{user_id}/supervisor-pin", response_model=UserResponse, dependencies=[Depends(require_admin)])
def update_supervisor_pin(user_id: int, payload: SupervisorPinUpdate, db: Session = Depends(get_db)) -> UserResponse:
    user = db.query(User).options(joinedload(User.role)).filter(User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    user.supervisor_pin_hash = hash_password(payload.supervisor_pin)
    db.commit(); db.refresh(user)
    return serialize_user(user)
