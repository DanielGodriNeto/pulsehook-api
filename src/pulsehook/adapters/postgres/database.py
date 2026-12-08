"""Async SQLAlchemy engine and session lifecycle management."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool


class DatabaseSessionManager:
    """Manages an async SQLAlchemy engine and session factory."""

    def __init__(self, database_url: str, *, use_null_pool: bool = False) -> None:
        if use_null_pool:
            self._engine: AsyncEngine = create_async_engine(
                database_url,
                poolclass=NullPool,
            )
        else:
            self._engine = create_async_engine(
                database_url,
                pool_pre_ping=True,
                pool_size=5,
                max_overflow=10,
            )
        self._sessionmaker: async_sessionmaker[AsyncSession] = async_sessionmaker(
            self._engine,
            expire_on_commit=False,
        )

    @property
    def engine(self) -> AsyncEngine:
        """Expose underlying AsyncEngine for inspection or diagnostics."""
        return self._engine

    @asynccontextmanager
    async def session(self) -> AsyncIterator[AsyncSession]:
        """Yield an AsyncSession and ensure proper cleanup."""
        async with self._sessionmaker() as session:
            yield session

    async def close(self) -> None:
        """Dispose all pooled database connections on shutdown."""
        await self._engine.dispose()
