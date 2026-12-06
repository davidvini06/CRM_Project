from fastapi import APIRouter, Depends, HTTPException, Response
from api.pagination import Pagination, paginate
from auth.dependencies import get_current_user, check_permissions
from database import get_db
from sqlalchemy.orm import Session
from models import Client, User
from schema.clients import ClientResponse, CreateClient, UpdateClient

router = APIRouter(prefix='/clients')

@router.post('/', response_model=ClientResponse)
async def create_client(client: CreateClient, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    await check_permissions(user, 'clients', 'create', db)
    clients_db = Client(
        firstname=client.firstname,
        lastname=client.lastname,
        email=client.email,
        phone=client.phone,
        assigned_to=client.assigned_to,
    )
    db.add(clients_db)
    db.commit()
    db.refresh(clients_db)
    return clients_db

@router.get("/", response_model=list[ClientResponse])
async def get_clients(response: Response, pagination: Pagination = Depends(), user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    await check_permissions(user, 'clients', 'read', db)
    return paginate(db.query(Client), pagination, response, Client.id)

@router.get("/{id}", response_model=ClientResponse)
async def get_client(id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    await check_permissions(user, 'clients', 'read', db)
    client_db = db.query(Client).filter(Client.id == id).first()
    if not client_db:
        raise HTTPException(status_code=404, detail="Client not found")
    return client_db

@router.put("/{id}", response_model=ClientResponse)
async def update_client(id: int, update: UpdateClient, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    await check_permissions(user, 'clients', 'update', db)
    client_db = db.query(Client).filter(Client.id == id).first()
    if not client_db:
        raise HTTPException(status_code=404, detail="Client not found")
    for field, value in update.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(client_db, field, value)
    db.commit()
    db.refresh(client_db)
    return client_db

@router.delete("/{id}", response_model=ClientResponse)
async def delete_client(id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    await check_permissions(user, 'clients', 'delete', db)
    client_db = db.query(Client).filter(Client.id == id).first()
    if not client_db:
        raise HTTPException(status_code=404, detail="Client not found")
    db.delete(client_db)
    db.commit()
    return client_db