
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import text

from app.core.config import APP_NAME
from app.database.connection import engine
from app.routes.files import router as files_router
from app.routes.folder_trash import router as folder_trash_router
from app.routes.folders import router as folders_router
from app.routes.file_operations import router as file_operations_router
from app.services.default_folders import initialize_default_folders


@asynccontextmanager
async def lifespan(app: FastAPI):
    result = initialize_default_folders()

    print("PiCloud default folders initialized.")
    print("Created:", result["created"])
    print("Already present:", result["existing"])

    yield


app = FastAPI(
    title=APP_NAME,
    description="Self-hosted private cloud storage platform",
    version="0.1.0",
    lifespan=lifespan,
)


# Router registration order matters!
app.include_router(files_router)
app.include_router(folder_trash_router)
app.include_router(folders_router)
app.include_router(file_operations_router)


@app.get("/")
def root():
    return {
        "application": APP_NAME,
        "message": "Welcome to PiCloud",
        "status": "running",
    }


@app.get("/api/health")
def health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected",
        }

    except Exception as error:
        return {
            "status": "unhealthy",
            "database": "disconnected",
            "error": str(error),
        }
