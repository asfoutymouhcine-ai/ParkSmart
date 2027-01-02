from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.api.router import api_router
from app.core.config import get_settings
from app.db.base import Base
from app.db.seed import seed_demo_data
from app.db.session import get_engine
from app.models import parking, reservation  # noqa: F401 - registers the ORM tables

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Create the local development schema before serving API requests."""
    if settings.database_url:
        engine = get_engine()
        Base.metadata.create_all(bind=engine)
        with Session(engine) as session:
            seed_demo_data(session)
    yield

app = FastAPI(title="ParkSmart API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET"],
    allow_headers=["*"],
)
app.include_router(api_router)
