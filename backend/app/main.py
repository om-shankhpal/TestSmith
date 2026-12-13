from fastapi import FastAPI

from app.api.routes.health import router as health_router

app = FastAPI(
    title="TestSmith API",
    description="Autonomous API Testing and Quality Assurance Platform",
    version="0.1.0",
)

app.include_router(health_router, prefix="/api")