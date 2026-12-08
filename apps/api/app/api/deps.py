"""Shared request dependencies: identity, organization context and database sessions.

Authorization is layered:
1. ``get_principal`` authenticates the caller (JWT plus a live server-side session).
2. ``get_org_context`` proves membership of the requested organization.
3. ``require_role`` enforces the minimum role for the endpoint.
4. Queries run in a tenant session, so PostgreSQL RLS enforces 1-3 again.
"""

import uuid
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, Request
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings, get_settings
from app.core.cookies import ACCESS_COOKIE
from app.core.errors import ForbiddenError, NotFoundError, UnauthorizedError
from app.core.rate_limit import RateLimiter
from app.core.security import InvalidTokenError, decode_access_token
from app.db.session import system_session, tenant_session
from app.models.organization import MembershipRole, Organization
from app.services import auth as auth_service
from app.services.memberships import find_membership_role

ORG_HEADER = "X-Organization-ID"


class TwoFactorRequiredError(ForbiddenError):
    code = "two_factor_required"


@dataclass(frozen=True, slots=True)
class RequestContext:
    ip_address: str | None
    user_agent: str | None
    request_id: str | None


@dataclass(frozen=True, slots=True)
class Principal:
    user_id: uuid.UUID
    session_id: uuid.UUID
    email: str
    email_verified: bool = False
    mfa_enabled: bool = False


@dataclass(frozen=True, slots=True)
class OrgContext:
    principal: Principal
    organization_id: uuid.UUID
    role: MembershipRole


SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_session_factory(request: Request) -> async_sessionmaker[AsyncSession]:
    factory: async_sessionmaker[AsyncSession] = request.app.state.db_session_factory
    return factory


def get_redis(request: Request) -> Redis:
    client: Redis = request.app.state.redis
    return client


def get_rate_limiter(redis: Annotated[Redis, Depends(get_redis)]) -> RateLimiter:
    return RateLimiter(redis)


def get_request_context(request: Request) -> RequestContext:
    user_agent = request.headers.get("user-agent")
    request_id = getattr(request.state, "request_id", None)
    return RequestContext(
        ip_address=request.client.host if request.client else None,
        user_agent=user_agent[:512] if user_agent else None,
        request_id=request_id if isinstance(request_id, str) else None,
    )


FactoryDep = Annotated[async_sessionmaker[AsyncSession], Depends(get_session_factory)]
RequestContextDep = Annotated[RequestContext, Depends(get_request_context)]


def _extract_token(request: Request) -> str | None:
    authorization = request.headers.get("authorization")
    if authorization:
        scheme, _, credentials = authorization.partition(" ")
        if scheme.lower() != "bearer" or not credentials.strip():
            raise UnauthorizedError("Malformed Authorization header.")
        return credentials.strip()
    return request.cookies.get(ACCESS_COOKIE)


async def get_principal(request: Request, settings: SettingsDep, factory: FactoryDep) -> Principal:
    token = _extract_token(request)
    if not token:
        raise UnauthorizedError("Authentication required.", headers={"WWW-Authenticate": "Bearer"})
    try:
        claims = decode_access_token(
            token,
            secret=settings.jwt_secret.get_secret_value(),
            issuer=settings.jwt_issuer,
            previous_secrets=settings.jwt_previous_secret_values,
        )
    except InvalidTokenError as exc:
        raise UnauthorizedError(
            "Your session is invalid or has expired.", headers={"WWW-Authenticate": "Bearer"}
        ) from exc

    async with system_session(factory) as session:
        user = await auth_service.load_session_user(session, claims)
    if user is None:
        raise UnauthorizedError(
            "Your session is invalid or has expired.", headers={"WWW-Authenticate": "Bearer"}
        )
    return Principal(
        user_id=user.id,
        session_id=claims.session_id,
        email=user.email,
        email_verified=user.email_verified_at is not None,
        mfa_enabled=user.mfa_enabled_at is not None,
    )


PrincipalDep = Annotated[Principal, Depends(get_principal)]


async def resolve_org_context(
    factory: async_sessionmaker[AsyncSession], principal: Principal, organization_id: uuid.UUID
) -> OrgContext:
    async with tenant_session(factory, user_id=principal.user_id) as session:
        role = await find_membership_role(session, organization_id, principal.user_id)
        settings = (
            await session.scalar(
                select(Organization.settings).where(Organization.id == organization_id)
            )
            if role is not None
            else None
        )
    if role is None:
        # 404, not 403: do not reveal whether another tenant's organization exists.
        raise NotFoundError("Organization not found.")
    if (settings or {}).get("require_two_factor") and not principal.mfa_enabled:
        raise TwoFactorRequiredError(
            "This organization requires two-factor sign-in. Turn it on in Preferences, "
            "then try again."
        )
    return OrgContext(principal=principal, organization_id=organization_id, role=role)


async def get_org_context(
    principal: PrincipalDep,
    factory: FactoryDep,
    x_organization_id: Annotated[str | None, Header(alias=ORG_HEADER)] = None,
) -> OrgContext:
    if not x_organization_id:
        raise NotFoundError(f"Select an organization with the {ORG_HEADER} header.")
    try:
        organization_id = uuid.UUID(x_organization_id)
    except ValueError as exc:
        raise NotFoundError("Organization not found.") from exc
    return await resolve_org_context(factory, principal, organization_id)


OrgContextDep = Annotated[OrgContext, Depends(get_org_context)]


def require_role(minimum: MembershipRole) -> Callable[[OrgContext], Awaitable[OrgContext]]:
    async def dependency(ctx: OrgContextDep) -> OrgContext:
        if not ctx.role.at_least(minimum):
            raise ForbiddenError(f"This action requires the {minimum.value} role or higher.")
        return ctx

    return dependency


async def get_user_db(principal: PrincipalDep, factory: FactoryDep) -> AsyncIterator[AsyncSession]:
    """Tenant session scoped to the caller (no organization selected)."""
    async with tenant_session(factory, user_id=principal.user_id) as session:
        yield session


async def get_org_db(ctx: OrgContextDep, factory: FactoryDep) -> AsyncIterator[AsyncSession]:
    """Tenant session scoped to the caller and the selected organization."""
    async with tenant_session(
        factory, user_id=ctx.principal.user_id, organization_id=ctx.organization_id
    ) as session:
        yield session


UserDbDep = Annotated[AsyncSession, Depends(get_user_db)]
OrgDbDep = Annotated[AsyncSession, Depends(get_org_db)]
