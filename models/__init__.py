from models.access import AccessRoleRule
from models.clients import Client
from models.deals import Deal
from models.roles import Role
from models.tasks import Task
from models.users import User

# Реэкспорт: `from models import Client`; импорт также регистрирует модели в Base.metadata.
__all__ = ["AccessRoleRule", "Client", "Deal", "Role", "Task", "User"]
