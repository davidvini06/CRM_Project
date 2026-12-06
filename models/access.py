from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from database import Base


class AccessRoleRule(Base):
    __tablename__ = "access_roles_rules"

    id: Mapped[int] = mapped_column(primary_key=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"))
    resource: Mapped[str]
    can_read: Mapped[bool]
    can_create: Mapped[bool]
    can_update: Mapped[bool]
    can_delete: Mapped[bool]
