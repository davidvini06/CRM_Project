from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    DATABASE_URL: str
    # Ключ подписи JWT. Для HS256 нужно не меньше 32 байт (RFC 7518, 3.2),
    # иначе ключ подбирается перебором и токены можно подделать.
    SECRET_KEY: str = Field(min_length=32)
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    # Адреса фронта, с которых браузеру разрешено ходить в API.
    # В .env задаётся JSON-списком: CORS_ORIGINS=["https://crm.example.com"]
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://127.0.0.1:3000"]
    # Уровень логов приложения (логи uvicorn настраиваются его флагом --log-level).
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    model_config = SettingsConfigDict(env_file=".env")

    @field_validator("DATABASE_URL")
    @classmethod
    def use_psycopg2_driver(cls, url: str) -> str:
        # В SQLAlchemy 2.1 "postgresql://" по умолчанию означает драйвер psycopg (v3),
        # а в requirements.txt стоит psycopg2. Явно указанный драйвер не трогаем.
        if url.startswith("postgresql://"):
            return "postgresql+psycopg2://" + url[len("postgresql://") :]
        return url

    @field_validator("LOG_LEVEL", mode="before")
    @classmethod
    def upper_log_level(cls, level):
        return level.upper() if isinstance(level, str) else level


settings = Settings()
