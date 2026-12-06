from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from auth.dependencies import get_current_user
from database import get_db
from models import User
from models.access import AccessRoleRule
from schema.permissions import PermissionResponse

router = APIRouter()


@router.get("/permissions", response_model=list[PermissionResponse])
def get_permissions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    permissions = db.query(AccessRoleRule).filter(AccessRoleRule.role_id == user.role_id).all()
    return permissions
