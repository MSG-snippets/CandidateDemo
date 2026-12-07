from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from app.config import get_settings

DATABASE_URL = get_settings().database_url

if DATABASE_URL.startswith("sqlite+aiosqlite:"):
    engine = create_async_engine(DATABASE_URL)
else:
    # PostgreSQL/server-database pooling retained for DATABASE_URL overrides.
    engine = create_async_engine(
        DATABASE_URL, pool_pre_ping=True, pool_size=10, max_overflow=20
    )

AsyncSessionLocal = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    from app import models  # noqa: ensure models registered
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
