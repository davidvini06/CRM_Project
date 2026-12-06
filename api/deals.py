from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from api.checks import ensure_user_exists
from api.pagination import Pagination, paginate
from auth.dependencies import check_permissions, get_current_user
from database import get_db
from models import Client, Deal, Task, User
from schema.deals import DealCreate, DealResponse, DealUpdate

router = APIRouter(
    prefix="/deals",
)


@router.post("/", response_model=DealResponse)
async def create_deal(
    deal: DealCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    await check_permissions(user, "deals", "create", db)
    if db.get(Client, deal.client_id) is None:
        raise HTTPException(status_code=404, detail="Client not found")
    ensure_user_exists(db, deal.assigned_to)
    deal_db = Deal(
        title=deal.title,
        client_id=deal.client_id,
        status=deal.status,
        assigned_to=deal.assigned_to or user.id,
    )
    db.add(deal_db)
    db.commit()
    db.refresh(deal_db)
    return deal_db


@router.get("/", response_model=list[DealResponse])
async def get_all_deals(
    response: Response,
    pagination: Pagination = Depends(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    await check_permissions(user, "deals", "read", db)
    return paginate(db.query(Deal), pagination, response, Deal.id)


@router.get("/{id}", response_model=DealResponse)
async def get_deal(id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    await check_permissions(user, "deals", "read", db)
    deal = db.query(Deal).filter(Deal.id == id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")
    return deal


@router.put("/{id}", response_model=DealResponse)
async def update_deal(
    id: int,
    update: DealUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await check_permissions(user, "deals", "update", db)
    deal_db = db.query(Deal).filter(Deal.id == id).first()
    if not deal_db:
        raise HTTPException(status_code=404, detail="Deal not found")
    data = update.model_dump(exclude_unset=True, exclude_none=True)
    if "client_id" in data and db.get(Client, data["client_id"]) is None:
        raise HTTPException(status_code=404, detail="Client not found")
    for field, value in data.items():
        setattr(deal_db, field, value)
    db.commit()
    db.refresh(deal_db)
    return deal_db


@router.delete("/{id}", response_model=DealResponse)
async def delete_deal(
    id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    await check_permissions(user, "deals", "delete", db)
    deal_db = db.query(Deal).filter(Deal.id == id).first()
    if not deal_db:
        raise HTTPException(status_code=404, detail="Deal not found")
    if db.query(Task).filter(Task.deal_id == id).first():
        raise HTTPException(status_code=409, detail="Deal has tasks, delete them first")
    db.delete(deal_db)
    db.commit()
    return deal_db
