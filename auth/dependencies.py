from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

import models
from auth.token import decode_token
from database import get_db

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")

CREDENTIALS_ERROR = HTTPException(
    status_code=401,
    detail="Could not validate credentials",
    headers={"WWW-Authenticate": "Bearer"},
)


async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    payload = decode_token(token)
    sub = payload.get("sub")
    if sub is None:
        raise CREDENTIALS_ERROR
    db_user = db.get(models.User, int(sub))
    # Деактивированный пользователь не должен работать со старым токеном.
    if db_user is None or not db_user.is_active:
        raise CREDENTIALS_ERROR
    return db_user


def get_access_rule(user, resource: str, db: Session):
    """Правило роли пользователя для ресурса или None."""
    return (
        db.query(models.AccessRoleRule)
        .filter(
            models.AccessRoleRule.resource == resource,
            models.AccessRoleRule.role_id == user.role_id,
        )
        .first()
    )


async def check_permissions(user, resource: str, action: str, db: Session):
    rule = get_access_rule(user, resource, db)
    if not rule or not getattr(rule, f"can_{action}"):
        raise HTTPException(status_code=403, detail="Permission denied")
    return True
