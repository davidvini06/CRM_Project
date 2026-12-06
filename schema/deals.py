from datetime import datetime

from pydantic import BaseModel, ConfigDict

from models.deals import DealStatus


class DealCreate(BaseModel):
    title: str
    client_id: int
    status: DealStatus = DealStatus.NEW
    assigned_to: int | None = None  # по умолчанию — текущий пользователь


class DealResponse(BaseModel):
    id: int
    client_id: int
    title: str
    status: DealStatus
    created_at: datetime
    updated_at: datetime
    assigned_to: int
    model_config = ConfigDict(from_attributes=True)


class DealUpdate(BaseModel):
    title: str | None = None
    client_id: int | None = None
    status: DealStatus | None = None
