from datetime import datetime
from database import Base
from sqlalchemy.orm import mapped_column, Mapped
from sqlalchemy import ForeignKey
from enum import Enum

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
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(
        default=datetime.now,
        onupdate=datetime.now
    )
    assigned_to: Mapped[int] = mapped_column(ForeignKey("users.id"))

