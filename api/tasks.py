from fastapi import Depends, HTTPException, APIRouter
from sqlalchemy.orm import Session

from auth.dependencies import get_current_user, check_permissions
from database import get_db
from models import User, Task
from schema.tasks import TaskCreate, TaskUpdate, TaskResponse

router = APIRouter(
    prefix="/tasks",
)
@router.post("/")
async def create_task(task: TaskCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    await check_permissions(user, 'tasks', 'create', db)
    task_db = Task(
        deal_id=task.deal_id,
        assigned_to_id=task.assigned_to_id,
        description=task.description,
        status=task.status,
    )
    db.add(task_db)
    db.commit()
    db.refresh(task_db)
    return task_db

@router.get('/', response_model=list[TaskResponse])
async def get_all_tasks(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    await check_permissions(user, 'tasks', 'read', db)
    tasks_db = db.query(Task).all()
    return tasks_db

@router.get('/{id}', response_model=TaskResponse)
async def get_task(id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    await check_permissions(user, 'tasks', 'read', db)
    task_db = db.query(Task).filter(Task.id == id).first()
    if not task_db:
        raise HTTPException(status_code=404, detail="Task not found")
    return task_db

@router.put('/{id}', response_model=TaskResponse)
async def update_task(id: int, update: TaskUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    await check_permissions(user, 'tasks', 'update', db)
    task_db = db.query(Task).filter(Task.id == id).first()
    if not task_db:
        raise HTTPException(status_code=404, detail="Task not found")
    task_db.description = update.description
    task_db.assigned_to_id = update.assigned_to_id
    db.commit()
    db.refresh(task_db)
    return task_db

@router.delete('/{id}', response_model=TaskResponse)
async def delete_task(id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    await check_permissions(user, 'tasks', 'delete', db)
    task_db = db.query(Task).filter(Task.id == id).first()
    if not task_db:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(task_db)
    db.commit()
    return task_db
