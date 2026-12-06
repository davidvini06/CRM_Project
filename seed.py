from sqlalchemy.orm import Session

from database import SessionLocal
from models import AccessRoleRule, Role

RESOURCES = ["users", "clients", "deals", "tasks"]

FULL = dict(can_read=True, can_create=True, can_update=True, can_delete=True)
READ_CREATE = dict(can_read=True, can_create=True, can_update=False, can_delete=False)
READ_ONLY = dict(can_read=True, can_create=False, can_update=False, can_delete=False)
NONE = dict(can_read=False, can_create=False, can_update=False, can_delete=False)

# Матрица прав — должна совпадать с таблицей "Роли" в README.
PERMISSIONS: dict[str, dict[str, dict[str, bool]]] = {
    "admin": {r: FULL for r in RESOURCES},
    "manager": {"users": NONE, "clients": READ_CREATE, "deals": READ_CREATE, "tasks": READ_CREATE},
    "executor": {"users": NONE, "clients": READ_ONLY, "deals": READ_ONLY, "tasks": READ_ONLY},
    "need_assignment": {r: NONE for r in RESOURCES},
}


def seed_roles(db: Session) -> None:
    for name in PERMISSIONS:
        if not db.query(Role).filter(Role.name == name).first():
            db.add(Role(name=name))
    db.commit()


def seed_permissions(db: Session) -> None:
    """Создаёт или обновляет правила доступа. Можно запускать повторно."""
    for role_name, resources in PERMISSIONS.items():
        role = db.query(Role).filter(Role.name == role_name).one()
        for resource, flags in resources.items():
            rule = (
                db.query(AccessRoleRule)
                .filter(
                    AccessRoleRule.role_id == role.id,
                    AccessRoleRule.resource == resource,
                )
                .first()
            )
            if rule is None:
                db.add(AccessRoleRule(role_id=role.id, resource=resource, **flags))
            else:
                for key, value in flags.items():
                    setattr(rule, key, value)
    db.commit()


def seed(db: Session) -> None:
    seed_roles(db)
    seed_permissions(db)


if __name__ == "__main__":
    session = SessionLocal()
    try:
        seed(session)
    finally:
        session.close()
