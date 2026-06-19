"""MeetNote - AI Meeting Assistant. FastAPI application entrypoint."""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import get_settings
from app.database import init_db
from app.api.routes import auth, meetings, mom
from app.websockets import routes as ws_routes

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting %s in %s mode", settings.app_name, settings.app_env)
    try:
        await init_db()
        logger.info("Database initialized")
    except Exception as e:
        logger.warning("DB init skipped/failed: %s", e)
    yield
    logger.info("Shutting down %s", settings.app_name)


app = FastAPI(
    title="MeetNote API",
    description="AI Meeting Assistant - auto-join, transcribe, and generate MoM",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(meetings.router)
app.include_router(mom.router)
app.include_router(ws_routes.router)


@app.get("/")
async def root():
    return {"app": settings.app_name, "status": "ok", "version": "1.0.0"}


@app.get("/health")
async def health():
    return {"status": "healthy"}
