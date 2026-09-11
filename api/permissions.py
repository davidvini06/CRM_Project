from fastapi import APIRouter, Depends
from database import get_db
from models.access import AccessRoleRule
from sqlalchemy.orm import Session
from auth.dependencies import get_current_user
from models import User

router = APIRouter()

@router.get('/permissions')
def get_permissions(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    permissions = db.query(AccessRoleRule).filter(AccessRoleRule.role_id == user.role_id).all()
    return permissions