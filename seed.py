from database import SessionLocal
from models import Role, AccessRoleRule




def seed():
    db = SessionLocal()
    try:
        db.add(Role(name='admin', ))
        db.add(Role(name='manager'))
        db.add(Role(name='executor'))
        db.add(Role(name='need_assignment'))
        db.commit()
    finally:
        db.close()


def seed_permissions():
    db = SessionLocal()
    try:
        resources = ['users', 'clients', 'deals', 'tasks']

        for resource in resources:
            db.add(AccessRoleRule(
                role_id=1,
                resource=resource,
                can_read=True,
                can_create=True,
                can_update=True,
                can_delete=True
            ))

        for resource in resources:
            db.add(AccessRoleRule(
                role_id=2,
                resource=resource,
                can_read=True,
                can_create=True,
                can_update=False,
                can_delete=False
            ))
        for resource in resources:
            db.add(AccessRoleRule(
                role_id=3,
                resource=resource,
                can_read=True,
                can_create=False,
                can_update=True,
                can_delete=True
            ))
        for resource in resources:
            db.add(AccessRoleRule(
                role_id=4,
                resource=resource,
                can_read=False,
                can_create=False,
                can_update=False,
                can_delete=False
            ))

        db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    seed()
    seed_permissions()