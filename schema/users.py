from pydantic import BaseModel, ConfigDict, EmailStr, Field

PASSWORD_MIN_LENGTH = 8


class UserCreate(BaseModel):
    firstname: str
    lastname: str
    email: EmailStr
    password: str = Field(min_length=PASSWORD_MIN_LENGTH)
    password_confirm: str


class UserUpdate(BaseModel):
    firstname: str | None = None
    lastname: str | None = None


class UserLogin(BaseModel):
    email: str
    password: str


class UserResponse(BaseModel):
    id: int
    firstname: str
    lastname: str
    email: str
    is_active: bool
    role_id: int | None = None
    model_config = ConfigDict(from_attributes=True)


class UserRoleUpdate(BaseModel):
    role_id: int
