
from logging.config import fileConfig
from pathlib import Path
import sys

from alembic import context
from sqlalchemy.engine import make_url

# Ensure the backend directory is available for imports.
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.database import get_engine
from app.db.base import Base
import app.models  # noqa: F401 - registers all SQLAlchemy models


config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Alembic uses this metadata to discover our four database models.
target_metadata = Base.metadata


def get_database_url():
    settings = get_settings()

    if not settings.database_url:
        raise RuntimeError(
            "DATABASE_URL is missing. Check backend/.env."
        )

    database_url = make_url(settings.database_url)

    # Use Psycopg 3, consistent with the application database engine.
    if database_url.drivername == "postgresql":
        database_url = database_url.set(
            drivername="postgresql+psycopg"
        )

    return database_url


def run_migrations_offline():
    database_url = get_database_url()

    context.configure(
        url=database_url.render_as_string(hide_password=False),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online():
    connectable = get_engine()

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
