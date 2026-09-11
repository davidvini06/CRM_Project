from fastapi import FastAPI
from auth.router import router as auth_router
from api.users import router as user_router
from api.clients import router as client_router
from api.deals import router as deals_router
from api.tasks import router as task_router
from api.permissions import router as permissions_router
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(user_router)
app.include_router(client_router)
app.include_router(deals_router)
app.include_router(task_router)
app.include_router(permissions_router)

