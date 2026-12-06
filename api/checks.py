from fastapi import HTTPException
from sqlalchemy.orm import Session

from models import User


def ensure_user_exists(db: Session, user_id: int | None) -> None:
    """404, если назначают несуществующего пользователя (иначе БД упадёт на внешнем ключе)."""
    if user_id is not None and db.get(User, user_id) is None:
        raise HTTPException(status_code=404, detail="User not found")
