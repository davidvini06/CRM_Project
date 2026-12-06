from pydantic import BaseModel, ConfigDict, EmailStr


class CreateClient(BaseModel):
    firstname: str
    lastname: str
    email: EmailStr
    phone: str
    assigned_to: int | None = None  # по умолчанию — текущий пользователь


class UpdateClient(BaseModel):
    firstname: str | None = None
    lastname: str | None = None
    assigned_to: int | None = None


class ClientResponse(BaseModel):
    id: int
    firstname: str
    lastname: str
    email: str
    phone: str
    assigned_to: int
    model_config = ConfigDict(from_attributes=True)
