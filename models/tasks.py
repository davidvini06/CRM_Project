from datetime import datetime
from enum import Enum

from database import Base
from sqlalchemy.orm import mapped_column, Mapped
from sqlalchemy import ForeignKey

from models.types import UTCDateTime, utc_now

class TaskStatus(Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    deal_id: Mapped[int] = mapped_column(ForeignKey("deals.id"))
    assigned_to_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    description: Mapped[str]
    status: Mapped[TaskStatus]
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime,
        default=utc_now,
        onupdate=utc_now
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)