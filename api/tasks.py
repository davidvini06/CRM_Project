from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from api.checks import ensure_user_exists
from api.pagination import Pagination, paginate
from auth.dependencies import check_permissions, get_access_rule, get_current_user
from database import get_db
from models import Deal, Task, User
from schema.tasks import TaskCreate, TaskResponse, TaskUpdate

router = APIRouter(
    prefix="/tasks",
)

# Поля, которые можно менять в своей задаче (assigned_to_id == user.id) по праву
# can_update_own. С правом can_update можно менять всё.
OWN_TASK_UPDATE_FIELDS = frozenset({"status"})


def check_task_update(user: User, task: Task, rule, fields: set[str]) -> None:
    """Явная проверка права на PUT /tasks/{id} вместо check_permissions.

    can_update — можно всё; иначе can_update_own, задача назначена на пользователя
    и меняются только поля из OWN_TASK_UPDATE_FIELDS; иначе 403 — запрос отклоняется
    целиком, даже если среди полей есть разрешённые.
    """
    if rule is not None and rule.can_update:
        return
    if (
        rule is not None
        and rule.can_update_own
        and task.assigned_to_id == user.id
        and fields <= OWN_TASK_UPDATE_FIELDS
    ):
        return
    raise HTTPException(status_code=403, detail="Permission denied")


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
    rule = get_access_rule(user, "tasks", db)
    # Без какого-либо права на изменение — 403 до поиска задачи (как check_permissions).
    if rule is None or not (rule.can_update or rule.can_update_own):
        raise HTTPException(status_code=403, detail="Permission denied")
    task_db = db.query(Task).filter(Task.id == id).first()
    if not task_db:
        raise HTTPException(status_code=404, detail="Task not found")
    data = update.model_dump(exclude_unset=True, exclude_none=True)
    check_task_update(user, task_db, rule, set(data))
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
