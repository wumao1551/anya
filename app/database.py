"""Async SQLAlchemy engine and session."""
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.config import settings
from app.models.base import Base

# Import models so Base.metadata includes all tables for create_all
import app.models.user  # noqa: F401
import app.models.user_api_credential  # noqa: F401
import app.models.chat  # noqa: F401
import app.models.search  # noqa: F401
import app.models.homework  # noqa: F401
import app.models.plan  # noqa: F401
import app.models.wrong_question  # noqa: F401
import app.models.checkin  # noqa: F401
import app.models.material  # noqa: F401
import app.models.favorite  # noqa: F401
import app.models.daily_task  # noqa: F401
import app.models.user_profile  # noqa: F401
import app.models.user_llm_config  # noqa: F401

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
            if "email" not in cols:
                await conn.exec_driver_sql(
                    "ALTER TABLE users ADD COLUMN email VARCHAR(255)"
                )
            if "default_provider" not in cols:
                await conn.exec_driver_sql(
                    "ALTER TABLE users ADD COLUMN default_provider VARCHAR(32)"
                )
            for c in ("default_provider_text", "default_provider_vision", "default_provider_general"):
                if c not in cols:
                    await conn.exec_driver_sql(
                        f"ALTER TABLE users ADD COLUMN {c} VARCHAR(32)"
                    )
            # wrong_questions: add reviewed, notes (Task 26)
            wq_result = await conn.exec_driver_sql("PRAGMA table_info(wrong_questions)")
            wq_cols = {row[1] for row in wq_result.fetchall()}
            if "reviewed" not in wq_cols:
                await conn.exec_driver_sql(
                    "ALTER TABLE wrong_questions ADD COLUMN reviewed BOOLEAN DEFAULT 0"
                )
            if "notes" not in wq_cols:
                await conn.exec_driver_sql(
                    "ALTER TABLE wrong_questions ADD COLUMN notes TEXT"
                )
            for col, typ in (
                ("answer_text", "TEXT"),
                ("question_text", "TEXT"),
                ("image_data", "BLOB"),
                ("image_content_type", "VARCHAR(64)"),
            ):
                if col not in wq_cols:
                    await conn.exec_driver_sql(
                        f"ALTER TABLE wrong_questions ADD COLUMN {col} {typ}"
                    )
        except Exception:
            # If introspection/ALTER fails, rely on fresh DB schema via create_all.
            pass
        try:
            # checkins: add checked, total_tasks, completed_tasks, updated_at (Task 16 redesign)
            ck_result = await conn.exec_driver_sql("PRAGMA table_info(checkins)")
            ck_cols = {row[1] for row in ck_result.fetchall()}
            if "checked" not in ck_cols:
                await conn.exec_driver_sql(
                    "ALTER TABLE checkins ADD COLUMN checked BOOLEAN NOT NULL DEFAULT 0"
                )
            if "total_tasks" not in ck_cols:
                await conn.exec_driver_sql(
                    "ALTER TABLE checkins ADD COLUMN total_tasks INTEGER"
                )
            if "completed_tasks" not in ck_cols:
                await conn.exec_driver_sql(
                    "ALTER TABLE checkins ADD COLUMN completed_tasks INTEGER"
                )
            if "updated_at" not in ck_cols:
                await conn.exec_driver_sql(
                    "ALTER TABLE checkins ADD COLUMN updated_at DATETIME"
                )
        except Exception:
            # If introspection/ALTER fails, rely on fresh DB schema via create_all.
            pass
        try:
            # materials: add file_size (material-detail-enhancement)
            mat_result = await conn.exec_driver_sql("PRAGMA table_info(materials)")
            mat_cols = {row[1] for row in mat_result.fetchall()}
            if "file_size" not in mat_cols:
                await conn.exec_driver_sql(
                    "ALTER TABLE materials ADD COLUMN file_size INTEGER"
                )
        except Exception:
            pass
        try:
            # user_profiles: add theme (navigation-unification / dark mode)
            up_result = await conn.exec_driver_sql("PRAGMA table_info(user_profiles)")
            up_cols = {row[1] for row in up_result.fetchall()}
            if "theme" not in up_cols:
                await conn.exec_driver_sql(
                    "ALTER TABLE user_profiles ADD COLUMN theme VARCHAR(16) DEFAULT 'light'"
                )
        except Exception:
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
