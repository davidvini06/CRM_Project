from sqlalchemy import ForeignKey, false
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
    # Право менять только свои записи (для задач — назначенные на пользователя) и только
    # разрешённые поля; см. OWN_TASK_UPDATE_FIELDS в api/tasks.py. can_update его перекрывает.
    can_update_own: Mapped[bool] = mapped_column(default=False, server_default=false())
