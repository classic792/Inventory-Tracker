from app.core.security import create_access_token, hash_password, verify_password
from app.db.database import get_db
from app.db.models import User
from app.routers.deps import get_current_user
from app.schemas.auth import (
    LoginRequest,
    SupervisorPinRequest,
    SupervisorPinResponse,
    TokenResponse,
)
from fastapi import APIRouter, Body, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session, joinedload

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
async def login(
    request: Request,
    payload: LoginRequest | None = None,
    db: Session = Depends(get_db),
) -> TokenResponse:
    # Accept JSON for the API and OAuth2-style username/password form posts for clients
    # that already use the standard FastAPI login flow.
    if payload is None:
        form = await request.form()
        try:
            payload = LoginRequest(email=form.get("username") or form.get("email"), password=form.get("password"))
        except Exception as exc:
            raise HTTPException(status_code=422, detail="Email and password are required") from exc
    user = db.query(User).options(joinedload(User.role)).filter(User.email == str(payload.email).lower()).first()
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.password_hash.startswith(("$argon2", "$2")):
        user.password_hash = hash_password(payload.password)
        db.commit()
    role = user.role
    return TokenResponse(
        access_token=create_access_token(user.id),
        role_name=role.role_name,
         can_approve_adjustments=role.can_approve_adjustments,
        can_edit_master_data=role.can_edit_master_data,
    )


@router.get("/me")
def me(user: User = Depends(get_current_user)) -> dict:
    return {
        "id": user.id,
        "full_name": user.full_name,
        "email": user.email,
        "role_name": user.role.role_name,
        "can_approve_adjustments": user.role.can_approve_adjustments,
        "can_edit_master_data": user.role.can_edit_master_data,
        "is_active": user.is_active,
    }


@router.post("/verify-supervisor-pin", response_model=SupervisorPinResponse)
def verify_supervisor_pin(
    payload: SupervisorPinRequest,
    db: Session = Depends(get_db),
    _active_staff: User = Depends(get_current_user),
) -> SupervisorPinResponse:
    return check_supervisor_pin(payload, db)


def check_supervisor_pin(payload: SupervisorPinRequest, db: Session) -> SupervisorPinResponse:
    supervisor = (
        db.query(User).options(joinedload(User.role)).filter(User.id == payload.supervisor_id).first()
    )
    role_name = supervisor.role.role_name.casefold() if supervisor else ""
    is_manager_role = role_name in {"admin", "manager", "supervisor"} or "manager" in role_name
    if supervisor is None or not supervisor.is_active or not is_manager_role or not supervisor.role.can_approve_adjustments:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Supervisor is inactive or not authorized")
    if not supervisor.supervisor_pin_hash or not verify_password(payload.pin, supervisor.supervisor_pin_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid supervisor PIN")
    return SupervisorPinResponse(supervisor_id=supervisor.id)
