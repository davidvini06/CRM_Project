from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from api.checks import ensure_user_exists
from api.pagination import Pagination, paginate
from auth.dependencies import check_permissions, get_current_user
from database import get_db
from models import Deal, Task, User
from schema.tasks import TaskCreate, TaskResponse, TaskUpdate

router = APIRouter(
    prefix="/tasks",
)


@router.post("/", response_model=TaskResponse)
async def create_task(
    task: TaskCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    await check_permissions(user, "tasks", "create", db)
    if db.get(Deal, task.deal_id) is None:
        raise HTTPException(status_code=404, detail="Deal not found")
    ensure_user_exists(db, task.assigned_to_id)
    task_db = Task(
        deal_id=task.deal_id,
        assigned_to_id=task.assigned_to_id or user.id,
        description=task.description,
        status=task.status,
    )
    db.add(task_db)
    db.commit()
    db.refresh(task_db)
    return task_db


@router.get("/", response_model=list[TaskResponse])
async def get_all_tasks(
    response: Response,
    pagination: Pagination = Depends(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    await check_permissions(user, "tasks", "read", db)
    return paginate(db.query(Task), pagination, response, Task.id)


@router.get("/{id}", response_model=TaskResponse)
async def get_task(id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    await check_permissions(user, "tasks", "read", db)
    task_db = db.query(Task).filter(Task.id == id).first()
    if not task_db:
        raise HTTPException(status_code=404, detail="Task not found")
    return task_db


@router.put("/{id}", response_model=TaskResponse)
async def update_task(
    id: int,
    update: TaskUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    await check_permissions(user, "tasks", "update", db)
    task_db = db.query(Task).filter(Task.id == id).first()
    if not task_db:
        raise HTTPException(status_code=404, detail="Task not found")
    data = update.model_dump(exclude_unset=True, exclude_none=True)
    ensure_user_exists(db, data.get("assigned_to_id"))
    for field, value in data.items():
        setattr(task_db, field, value)
    db.commit()
    db.refresh(task_db)
    return task_db


@router.delete("/{id}", response_model=TaskResponse)
async def delete_task(
    id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    await check_permissions(user, "tasks", "delete", db)
    task_db = db.query(Task).filter(Task.id == id).first()
    if not task_db:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(task_db)
    db.commit()
    return task_db
