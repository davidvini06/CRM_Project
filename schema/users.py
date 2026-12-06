from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from auth.password import BCRYPT_MAX_PASSWORD_BYTES

PASSWORD_MIN_LENGTH = 8


class UserCreate(BaseModel):
    firstname: str
    lastname: str
    email: EmailStr
    password: str = Field(min_length=PASSWORD_MIN_LENGTH)
    password_confirm: str

    @field_validator("password")
    @classmethod
    def password_fits_bcrypt(cls, password: str) -> str:
        # bcrypt учитывает только первые 72 байта: остаток длинного пароля ни на что
        # не влияет, поэтому такие пароли не принимаем. Предел в байтах, а не в символах:
        # кириллическая буква — 2 байта, то есть не больше 36 букв.
        if len(password.encode("utf-8")) > BCRYPT_MAX_PASSWORD_BYTES:
            raise ValueError(
                f"Password must be at most {BCRYPT_MAX_PASSWORD_BYTES} bytes in UTF-8 "
                f"(Cyrillic letters take 2 bytes each)"
            )
        return password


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


class MeResponse(BaseModel):
    """GET /me: данные вошедшего пользователя; role — название роли."""

    id: int
    firstname: str
    lastname: str
    email: str
    role: str
