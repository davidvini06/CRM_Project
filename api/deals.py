from fastapi import Depends, HTTPException, APIRouter
from sqlalchemy.orm import Session
from database import get_db
from models import Deal, User
from models.deals import DealStatus
from schema.deals import DealCreate, DealUpdate, DealResponse
from auth.dependencies import get_current_user, check_permissions

router = APIRouter(
    prefix="/deals",
)

@router.post('/')
async def create_deal(deal: DealCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    await check_permissions(user, 'deals', 'create', db)
    deal_db = Deal(
        title=deal.title,
        client_id=deal.client_id,
        status=DealStatus.NEW,
        assigned_to=user.id
    )
    db.add(deal_db)
    db.commit()
    db.refresh(deal_db)
    return deal_db

@router.get('/', response_model=list[DealResponse])
async def get_all_deals(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    await check_permissions(user, 'deals', 'read', db)
    deals = db.query(Deal).all()
    return deals

@router.get('/{id}', response_model=DealResponse)
async def get_deal(id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    await check_permissions(user, 'deals', 'read', db)
    deal = db.query(Deal).filter(Deal.id == id).first()
    if not deal:
        raise HTTPException(status_code=404, detail="Deal not found")
    return deal

@router.put('/{id}', response_model=DealResponse)
async def update_deal(id: int, update: DealUpdate,db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    await check_permissions(user, 'deals', 'update', db)
    deal_db = db.query(Deal).filter(Deal.id == id).first()
    if not deal_db:
        raise HTTPException(status_code=404, detail="Deal not found")
    deal_db.title = update.title
    deal_db.client_id = update.client_id
    deal_db.status = update.status
    db.commit()
    db.refresh(deal_db)
    return deal_db

@router.delete('/{id}', response_model=DealResponse)
async def delete_deal(id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    await check_permissions(user, 'deals', 'delete', db)
    deal_db = db.query(Deal).filter(Deal.id == id).first()
    if not deal_db:
        raise HTTPException(status_code=404, detail="Deal not found")
    db.delete(deal_db)
    db.commit()
    return deal_db