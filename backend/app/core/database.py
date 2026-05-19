from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from app.core.config import settings


_is_sqlite = settings.DATABASE_URL.startswith("sqlite")

engine_kwargs = dict(echo=settings.DEBUG)
if not _is_sqlite:
    engine_kwargs.update(pool_size=20, max_overflow=10)

engine = create_async_engine(settings.DATABASE_URL, **engine_kwargs)

async_session = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    async with async_session() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
        # Add columns that may be missing in existing SQLite tables
        if _is_sqlite:
            await _add_missing_columns(conn)


async def _add_missing_columns(conn):
    """Safely add new columns to existing SQLite tables (idempotent)."""
    from sqlalchemy import text
    alterations = [
        ("spaces", "ai_summary", "TEXT"),
        ("spaces", "ai_summary_updated_at", "DATETIME"),
        ("spaces", "pages_hash", "VARCHAR(64)"),
        ("sections", "ai_summary", "TEXT"),
        ("sections", "ai_summary_updated_at", "DATETIME"),
        ("sections", "pages_hash", "VARCHAR(64)"),
    ]
    for table, column, col_type in alterations:
        try:
            await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}"))
        except Exception:
            pass  # Column already exists
