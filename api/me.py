from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from auth.dependencies import get_current_user
from database import get_db
from models import Role, User
from schema.users import MeResponse

router = APIRouter()


# Как /permissions: без check_permissions — доступно любому вошедшему и отдаёт только
# данные о нём самом (get_current_user уже отсекает отсутствующий токен и неактивных).
@router.get("/me", response_model=MeResponse)
def get_me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    role = db.get(Role, user.role_id)
    return MeResponse(
        id=user.id,
        firstname=user.firstname,
        lastname=user.lastname,
        email=user.email,
        role=role.name,
    )
