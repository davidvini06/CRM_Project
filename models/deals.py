from datetime import datetime
from enum import Enum

from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from database import Base
from models.types import UTCDateTime, utc_now


class DealStatus(Enum):
    NEW = "new"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"


class Deal(Base):
    __tablename__ = "deals"

    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    title: Mapped[str]
    status: Mapped[DealStatus]
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utc_now)
    # server_default — как в миграции a708fb21c20f (для строк, вставленных мимо приложения);
    # приложение само ставит время через default/onupdate.
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=utc_now, onupdate=utc_now, server_default=func.now()
    )
    assigned_to: Mapped[int] = mapped_column(ForeignKey("users.id"))
