from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from api.pagination import Pagination, paginate
from auth.dependencies import check_permissions, get_current_user
from database import get_db
from models import Role, User
from schema.users import UserResponse, UserRoleUpdate, UserUpdate

router = APIRouter(prefix="/users")


@router.get("/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: int, users: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    await check_permissions(users, "users", "read", db)
    db_user = db.query(User).filter(User.id == user_id).first()
    if not db_user:
        raise HTTPException(status_code=404)
    return db_user


@router.get("/", response_model=list[UserResponse])
async def get_all_users(
    response: Response,
    pagination: Pagination = Depends(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    await check_permissions(user, "users", "read", db)
    return paginate(db.query(User), pagination, response, User.id)


@router.put("/{user_id}", response_model=UserResponse)
async def update_user(
    user_id: int,
    update: UserUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    await check_permissions(user, "users", "update", db)
    db_user = db.query(User).filter(User.id == user_id).first()
    if not db_user:
        raise HTTPException(status_code=404)
    for field, value in update.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(db_user, field, value)
    db.commit()
    db.refresh(db_user)
    return db_user


@router.delete("/{user_id}", response_model=UserResponse)
async def delete_user(
    user_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    await check_permissions(user, "users", "delete", db)
    if user_id == user.id:
        raise HTTPException(status_code=400, detail="You cannot deactivate yourself")
    db_user = db.query(User).filter(User.id == user_id).first()
    if not db_user:
        raise HTTPException(status_code=404)
    db_user.is_active = False
    db.commit()
    db.refresh(db_user)
    return db_user


@router.patch("/{user_id}", response_model=UserResponse)
async def update_user_id(
    user_id: int,
    body: UserRoleUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    await check_permissions(user, "users", "update", db)
    if user_id == user.id:
        raise HTTPException(status_code=400, detail="You cannot change your own role")
    db_user = db.query(User).filter(User.id == user_id).first()
    if not db_user:
        raise HTTPException(status_code=404)
    if db.get(Role, body.role_id) is None:
        raise HTTPException(status_code=404, detail="Role not found")
    db_user.role_id = body.role_id
    db.commit()
    db.refresh(db_user)
    return db_user
