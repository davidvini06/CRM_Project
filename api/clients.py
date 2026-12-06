from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from api.checks import ensure_user_exists
from api.pagination import Pagination, paginate
from auth.dependencies import check_permissions, get_current_user
from database import get_db
from models import Client, Deal, User
from schema.clients import ClientResponse, CreateClient, UpdateClient

router = APIRouter(prefix="/clients")


@router.post("/", response_model=ClientResponse)
async def create_client(
    client: CreateClient, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    await check_permissions(user, "clients", "create", db)
    ensure_user_exists(db, client.assigned_to)
    if db.query(Client).filter(Client.email == client.email).first():
        raise HTTPException(status_code=409, detail="Client with this email already exists")
    if db.query(Client).filter(Client.phone == client.phone).first():
        raise HTTPException(status_code=409, detail="Client with this phone already exists")
    clients_db = Client(
        firstname=client.firstname,
        lastname=client.lastname,
        email=client.email,
        phone=client.phone,
        assigned_to=client.assigned_to or user.id,
    )
    db.add(clients_db)
    db.commit()
    db.refresh(clients_db)
    return clients_db


@router.get("/", response_model=list[ClientResponse])
async def get_clients(
    response: Response,
    pagination: Pagination = Depends(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    await check_permissions(user, "clients", "read", db)
    return paginate(db.query(Client), pagination, response, Client.id)


@router.get("/{id}", response_model=ClientResponse)
async def get_client(
    id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    await check_permissions(user, "clients", "read", db)
    client_db = db.query(Client).filter(Client.id == id).first()
    if not client_db:
        raise HTTPException(status_code=404, detail="Client not found")
    return client_db


@router.put("/{id}", response_model=ClientResponse)
async def update_client(
    id: int,
    update: UpdateClient,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    await check_permissions(user, "clients", "update", db)
    client_db = db.query(Client).filter(Client.id == id).first()
    if not client_db:
        raise HTTPException(status_code=404, detail="Client not found")
    data = update.model_dump(exclude_unset=True, exclude_none=True)
    ensure_user_exists(db, data.get("assigned_to"))
    for field, value in data.items():
        setattr(client_db, field, value)
    db.commit()
    db.refresh(client_db)
    return client_db


@router.delete("/{id}", response_model=ClientResponse)
async def delete_client(
    id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)
):
    await check_permissions(user, "clients", "delete", db)
    client_db = db.query(Client).filter(Client.id == id).first()
    if not client_db:
        raise HTTPException(status_code=404, detail="Client not found")
    if db.query(Deal).filter(Deal.client_id == id).first():
        raise HTTPException(status_code=409, detail="Client has deals, delete them first")
    db.delete(client_db)
    db.commit()
    return client_db
