from fastapi import Depends, HTTPException, APIRouter
from sqlalchemy.orm import Session
from fastapi.security import OAuth2PasswordRequestForm
from auth.password import verify_password, hash_password
from auth.token import create_access_token
from database import get_db
from models import User, Role
from schema.users import UserLogin, UserCreate

router = APIRouter()

@router.post('/login')
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.email == form_data.username).first()
    if not db_user:
        raise HTTPException(status_code=404)
    if not verify_password(form_data.password, db_user.hashed_password):
        raise HTTPException(status_code=400, detail="Incorrect email or password")
    if not db_user.is_active:
        raise HTTPException(status_code=403, detail="Inactive user")
    token = create_access_token({'sub': str(db_user.id)})
    return {'access_token': token, 'token_type': 'bearer'}

@router.post('/register')
async def register(user: UserCreate, db: Session = Depends(get_db)):
    if db.query(User).filter(User.email == user.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    if user.password == user.password_confirm:
        hashed_password = hash_password(user.password)
        need_assignment_role = db.query(Role).filter(Role.name == 'need_assignment').first()
        db_user = User(
            firstname=user.firstname,
            lastname=user.lastname,
            email=user.email,
            hashed_password=hashed_password,
            role_id=need_assignment_role.id
        )
        db.add(db_user)
        db.commit()
        db.refresh(db_user)
        return db_user
    raise HTTPException(status_code=400, detail="Incorrect email or password")