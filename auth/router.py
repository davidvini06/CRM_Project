from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from auth.password import hash_password, verify_password
from auth.token import create_access_token
from database import get_db
from models import Role, User
from schema.users import UserCreate, UserResponse

router = APIRouter()


@router.post("/login")
async def login(form_data: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    db_user = db.query(User).filter(User.email == form_data.username).first()
    # Одинаковый ответ для "нет такого email" и "неверный пароль",
    # чтобы по ответу нельзя было перебором узнать, какие email зарегистрированы.
    if not db_user or not verify_password(form_data.password, db_user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    if not db_user.is_active:
        raise HTTPException(status_code=403, detail="Inactive user")
    token = create_access_token({"sub": str(db_user.id)})
    return {"access_token": token, "token_type": "bearer"}


@router.post("/register", response_model=UserResponse)
async def register(user: UserCreate, db: Session = Depends(get_db)):
    if user.password != user.password_confirm:
        raise HTTPException(status_code=400, detail="Passwords do not match")
    if db.query(User).filter(User.email == user.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    need_assignment_role = db.query(Role).filter(Role.name == "need_assignment").first()
    if need_assignment_role is None:
        raise HTTPException(status_code=500, detail="Roles are not seeded, run seed.py")
    db_user = User(
        firstname=user.firstname,
        lastname=user.lastname,
        email=user.email,
        hashed_password=hash_password(user.password),
        role_id=need_assignment_role.id,
    )
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user
