"""Database engine and sessions (SQLAlchemy 2 async + psycopg 3).

Two kinds of session exist, and the difference is a security boundary:

* **Tenant sessions** (``tenant_session``). Every transaction runs
  ``SET LOCAL ROLE nexus_app`` and sets ``app.user_id`` / ``app.org_id``, so
  PostgreSQL row-level security decides which rows are visible. The context
  is re-applied on *every* transaction begin, so it survives commits.
  All request handlers use these.
* **System sessions** (``system_session``). They run as the connecting role and
  bypass RLS. Use them only where no single tenant context exists yet:

  - authentication (sign-up, sign-in, token refresh, session validation);
  - invitation preview and accept, and the workflow-webhook token lookup;
  - worker jobs that span organizations: claiming tasks, reaping expired
    leases, starting due workflow schedules, polling inboxes and Slack, and
    running scheduled imports;
  - loading a task before the executor runs it as its creator;
  - the operator CLI.

  Agent work itself always runs in tenant sessions.
"""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from sqlalchemy import Connection, event, text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import Session, SessionTransaction

APP_DB_ROLE = "nexus_app"
CONNECT_TIMEOUT_SECONDS = 10


def create_engine(database_url: str) -> AsyncEngine:
    return create_async_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=10,
        max_overflow=10,
        pool_timeout=10,
        connect_args={"connect_timeout": CONNECT_TIMEOUT_SECONDS},
    )


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False, autoflush=False)


@asynccontextmanager
async def system_session(
    factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    """RLS-bypassing session. Use only for authentication flows."""
    async with factory() as session:
        yield session


@asynccontextmanager
async def tenant_session(
    factory: async_sessionmaker[AsyncSession],
    *,
    user_id: uuid.UUID,
    organization_id: uuid.UUID | None = None,
) -> AsyncIterator[AsyncSession]:
    """Session whose every transaction is confined by RLS to ``user_id`` / ``organization_id``."""
    async with factory() as session:
        _bind_tenant_context(session, user_id=user_id, organization_id=organization_id)
        yield session


def _bind_tenant_context(
    session: AsyncSession, *, user_id: uuid.UUID, organization_id: uuid.UUID | None
) -> None:
    params = {"user_id": str(user_id), "org_id": str(organization_id) if organization_id else ""}

    def apply(_session: Session, _transaction: SessionTransaction, connection: Connection) -> None:
        connection.exec_driver_sql(f"SET LOCAL ROLE {APP_DB_ROLE}")
        connection.execute(
            text(
                "SELECT set_config('app.user_id', :user_id, true), "
                "set_config('app.org_id', :org_id, true)"
            ),
            params,
        )

    event.listen(session.sync_session, "after_begin", apply)


async def current_db_role(session: AsyncSession) -> Any:
    """Diagnostic helper used by tests to prove which role a session runs as."""
    return (await session.execute(text("SELECT current_user"))).scalar_one()
