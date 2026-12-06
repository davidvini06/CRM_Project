import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError

from api.clients import router as client_router
from api.deals import router as deals_router
from api.me import router as me_router
from api.permissions import router as permissions_router
from api.roles import router as roles_router
from api.tasks import router as task_router
from api.users import router as user_router
from auth.router import router as auth_router
from config import settings
from logging_config import setup_logging

setup_logging(settings.LOG_LEVEL)
logger = logging.getLogger(__name__)

app = FastAPI()

# Токен передаётся в заголовке Authorization, а не в cookie, поэтому credentials не нужны.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    expose_headers=["X-Total-Count"],  # фронт читает общее количество для пагинации
)


@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):
    # Страховка на случай гонок: явные проверки в эндпоинтах дают более точные ответы,
    # но если ограничение БД всё же сработало — это конфликт данных, а не 500.
    # Детали БД пишем только в лог, клиенту отдаём общий ответ.
    logger.warning("IntegrityError on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(status_code=409, content={"detail": "Conflict with existing data"})


app.include_router(auth_router)
app.include_router(user_router)
app.include_router(client_router)
app.include_router(deals_router)
app.include_router(task_router)
app.include_router(permissions_router)
app.include_router(me_router)
app.include_router(roles_router)
