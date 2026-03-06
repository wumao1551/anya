"""Async SQLAlchemy engine and session."""
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.config import settings
from app.models.base import Base

# Import models so Base.metadata includes all tables for create_all
import app.models.user  # noqa: F401
import app.models.user_api_credential  # noqa: F401
import app.models.chat  # noqa: F401

engine = create_async_engine(
    settings.database_url,
    echo=False,
)

AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def init_db():
    """Create all tables. Call once on app startup (e.g. from lifespan)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Lightweight migration for existing SQLite DBs (no Alembic yet).
        try:
            result = await conn.exec_driver_sql("PRAGMA table_info(users)")
            cols = {row[1] for row in result.fetchall()}
            if "default_provider" not in cols:
                await conn.exec_driver_sql(
                    "ALTER TABLE users ADD COLUMN default_provider VARCHAR(32)"
                )
        except Exception:
            # If introspection/ALTER fails, rely on fresh DB schema via create_all.
            pass


async def get_db():
    """Async generator yielding a database session."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
