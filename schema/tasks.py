from datetime import datetime

from pydantic import BaseModel, ConfigDict

from models.tasks import TaskStatus


class TaskCreate(BaseModel):
    deal_id: int
    assigned_to_id: int | None = None  # по умолчанию — текущий пользователь
    description: str
    status: TaskStatus = TaskStatus.NEW


class TaskUpdate(BaseModel):
    description: str | None = None
    status: TaskStatus | None = None
    assigned_to_id: int | None = None


class TaskResponse(BaseModel):
    id: int
    deal_id: int
    assigned_to_id: int
    description: str | None = None
    status: TaskStatus | None = None
    created_at: datetime
    updated_at: datetime
    model_config = ConfigDict(from_attributes=True)
