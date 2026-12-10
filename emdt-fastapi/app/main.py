"""EMDT Digital Twin API — FastAPI backend of the Secure IoT Gateway project.

Run:  uvicorn app.main:app --reload
Docs: http://127.0.0.1:8000/docs
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import mqtt_client
from app.config import settings
from app.database import init_db
from app.routers import commands, telemetry, vehicles

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    mqtt_client.start()
    yield
    mqtt_client.stop()


app = FastAPI(
    title=settings.app_name,
    version=settings.version,
    description="REST API of the Electric Mobility Digital Twin (Secure IoT Gateway project). "
    "In the full system, clients reach this API only through Kong, with JWT tokens from Authentik.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(vehicles.router)
app.include_router(telemetry.router)
app.include_router(commands.router)


@app.get("/health", tags=["system"], summary="Is the API running?")
def health():
    return {"status": "ok", "auth_enabled": settings.auth_enabled, "mqtt_enabled": settings.mqtt_enabled}
