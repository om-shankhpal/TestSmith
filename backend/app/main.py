from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.health import router as health_router
from app.api.routes.runs import router as runs_router
from app.core.config import get_settings

from app.api.routes.auth import router as auth_router


settings = get_settings()

allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
]

if settings.frontend_origin:
    allowed_origins.append(settings.frontend_origin.rstrip("/"))


app = FastAPI(
    title="TestSmith API",
    description="Autonomous API Testing and Quality Assurance Platform",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type"],
)

app.include_router(health_router, prefix="/api")
app.include_router(auth_router, prefix="/api")
app.include_router(runs_router, prefix="/api")