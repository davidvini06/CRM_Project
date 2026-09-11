from fastapi.security import OAuth2PasswordBearer
from fastapi import Depends, HTTPException
import models
from auth.token import decode_token
from database import get_db
from sqlalchemy.orm import Session

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")
async def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    payload = decode_token(token)
    user_id: int = payload.get("sub")
    if user_id is None:
        raise HTTPException(status_code=401)
    db_user = db.query(models.User).filter(models.User.id == user_id).first()
    if not db_user:
        raise HTTPException(status_code=404, detail="User not found")
    return db_user

async def check_permissions(user, resource:str , action:str, db: Session):
    rule = db.query(models.AccessRoleRule).filter(
        models.AccessRoleRule.resource == resource,
                    models.AccessRoleRule.role_id ==user.role_id
                                                    ).first()
    if not rule:
        raise HTTPException(status_code=403, detail="Permission denied")
    action = getattr(rule, f'can_{action}')
    if not action:
        raise HTTPException(status_code=403, detail="Permission denied")
    return True

