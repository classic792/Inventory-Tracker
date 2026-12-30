from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.db.models import AlertType


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int | None
    batch_id: int | None
    item_id: int | None
    transaction_id: int | None
    alert_type: AlertType
    message: str
    is_read: bool
    is_resolved: bool
    created_at: datetime
    can_resolve: bool = False
