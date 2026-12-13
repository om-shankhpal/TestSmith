from functools import lru_cache

from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

from app.core.config import get_settings


@lru_cache
def get_engine():
    settings = get_settings()

    if not settings.database_url:
        raise RuntimeError("DATABASE_URL is not configured.")

    database_url = make_url(settings.database_url)

    # Use Psycopg 3 as the PostgreSQL driver.
    if database_url.drivername == "postgresql":
        database_url = database_url.set(
            drivername="postgresql+psycopg"
        )

    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=2,
        max_overflow=0,
    )