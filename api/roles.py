from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from auth.dependencies import check_permissions, get_current_user
from database import get_db
from models import Role, User
from schema.roles import RoleResponse

router = APIRouter()


@router.get("/roles", response_model=list[RoleResponse])
async def get_roles(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    # Роли нужны там же, где список пользователей (подписи и смена роли), — те же права.
    await check_permissions(user, "users", "read", db)
    return db.query(Role).order_by(Role.id).all()
