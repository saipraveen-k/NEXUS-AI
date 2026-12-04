"""OAuth connections: connect, disconnect, status, and access tokens for agent tools."""

import json
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Any

from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.crypto import CredentialsUnavailableError, decrypt, encrypt
from app.core.errors import AppError, NotFoundError
from app.integrations import oauth
from app.integrations.oauth import PROVIDERS, Grant, Provider, ProviderError
from app.models.integration import IntegrationConnection
from app.services import audit

if TYPE_CHECKING:
    from app.api.deps import OrgContext, RequestContext

STATE_TTL_SECONDS = 600
REFRESH_MARGIN = timedelta(seconds=60)


class IntegrationNotConfiguredError(AppError):
    status_code = 409
    code = "not_configured"


class IntegrationUnavailableError(AppError):
    """An agent tool needs a connection that is missing, broken or lacks a permission."""

    status_code = 409
    code = "integration_unavailable"


def get_provider(key: str) -> Provider:
    provider = PROVIDERS.get(key)
    if provider is None:
        raise NotFoundError("Unknown integration.")
    return provider


def _state_key(state: str) -> str:
    return f"oauth:state:{state}"


async def start_connect(
    redis: Redis, *, provider: Provider, org: "OrgContext", settings: Settings
) -> str:
    if provider.credentials(settings) is None:
        raise IntegrationNotConfiguredError(
            f"{provider.name} is not configured on this server. Set {provider.client_id_env} "
            f"and {provider.client_secret_env}."
        )
    if settings.credentials_encryption_key is None:
        raise CredentialsUnavailableError(
            "Credential storage is not configured. Set CREDENTIALS_ENCRYPTION_KEY on the API "
            "server."
        )
    state = oauth.new_state()
    verifier = oauth.new_verifier() if provider.pkce else None
    await redis.set(
        _state_key(state),
        json.dumps(
            {
                "provider": provider.key,
                "organization_id": str(org.organization_id),
                "user_id": str(org.principal.user_id),
                "verifier": verifier,
            }
        ),
        ex=STATE_TTL_SECONDS,
    )
    return oauth.authorize_url(provider, settings, state=state, verifier=verifier)


@dataclass(frozen=True, slots=True)
class PendingConnect:
    provider: str
    organization_id: uuid.UUID
    user_id: uuid.UUID
    verifier: str | None


async def consume_state(redis: Redis, state: str) -> PendingConnect | None:
    """Single use: the state is deleted as it is read."""
    if not state or len(state) > 200:
        return None
    raw = await redis.getdel(_state_key(state))
    if raw is None:
        return None
    data: dict[str, Any] = json.loads(raw)
    return PendingConnect(
        provider=data["provider"],
        organization_id=uuid.UUID(data["organization_id"]),
        user_id=uuid.UUID(data["user_id"]),
        verifier=data.get("verifier"),
    )


async def save_connection(
    session: AsyncSession,
    *,
    provider: Provider,
    grant: Grant,
    org: "OrgContext",
    ctx: "RequestContext",
) -> IntegrationConnection:
    connection = await session.scalar(
        select(IntegrationConnection).where(IntegrationConnection.provider == provider.key)
    )
    reconnected = connection is not None
    if connection is not None and connection.account_id != grant.account_id:
        # A different account: replace the row rather than re-point the old one.
        await session.delete(connection)
        await session.flush()
        connection = None
    if connection is None:
        connection = IntegrationConnection(
            organization_id=org.organization_id,
            provider=provider.key,
            account_id=grant.account_id,
        )
        session.add(connection)
    connection.status = "active"
    connection.account_name = grant.account_name[:320]
    connection.scopes = grant.scopes
    connection.access_token_encrypted = encrypt(grant.access_token)
    if grant.refresh_token or not reconnected:
        connection.refresh_token_encrypted = (
            encrypt(grant.refresh_token) if grant.refresh_token else None
        )
    connection.expires_at = grant.expires_at
    connection.last_error = None
    connection.connected_by_id = org.principal.user_id
    await session.flush()
    audit.record(
        session,
        action="integration.connected",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="integration_connection",
        resource_id=connection.id,
        details={
            "provider": provider.key,
            "account": connection.account_name,
            "scopes": grant.scopes,
            "reconnected": reconnected,
        },
    )
    await session.commit()
    return connection


async def disconnect(
    session: AsyncSession,
    *,
    provider: Provider,
    org: "OrgContext",
    settings: Settings,
    ctx: "RequestContext",
) -> bool:
    """Delete the stored tokens; ask the provider to revoke them (best effort)."""
    connection = await session.scalar(
        select(IntegrationConnection).where(IntegrationConnection.provider == provider.key)
    )
    if connection is None:
        raise NotFoundError(f"{provider.name} is not connected.")
    revoked = False
    try:
        token = decrypt(connection.refresh_token_encrypted or connection.access_token_encrypted)
        revoked = await oauth.revoke(provider, settings, token=token)
    except CredentialsUnavailableError:
        revoked = False
    account = connection.account_name
    connection_id = connection.id
    await session.delete(connection)
    await session.flush()
    audit.record(
        session,
        action="integration.disconnected",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="integration_connection",
        resource_id=connection_id,
        details={"provider": provider.key, "account": account, "revoked_by_provider": revoked},
    )
    await session.commit()
    return revoked


async def connections(session: AsyncSession) -> dict[str, IntegrationConnection]:
    rows = (await session.scalars(select(IntegrationConnection))).all()
    return {row.provider: row for row in rows}


async def access_token(
    session: AsyncSession,
    settings: Settings | None,
    *,
    provider_key: str,
    required_scopes: tuple[str, ...] = (),
) -> str:
    """A valid access token for an agent tool, refreshed if it is about to expire."""
    provider = get_provider(provider_key)
    connection = await session.scalar(
        select(IntegrationConnection).where(IntegrationConnection.provider == provider.key)
    )
    if connection is None:
        raise IntegrationUnavailableError(
            f"{provider.name} is not connected. An admin can connect it on the Integrations page."
        )
    if connection.status != "active":
        raise IntegrationUnavailableError(
            f"The {provider.name} connection needs to be reconnected by an admin "
            f"({connection.last_error or 'the provider rejected it'})."
        )
    missing = [s for s in required_scopes if s not in connection.scopes]
    if missing:
        raise IntegrationUnavailableError(
            f"The {provider.name} connection does not include the permission this action needs. "
            "An admin can reconnect it and grant every requested permission."
        )
    now = datetime.now(UTC)
    if connection.expires_at is None or connection.expires_at - REFRESH_MARGIN > now:
        return decrypt(connection.access_token_encrypted)
    if connection.refresh_token_encrypted is None or settings is None:
        raise IntegrationUnavailableError(
            f"The {provider.name} access has expired. An admin needs to reconnect it."
        )
    try:
        grant = await oauth.refresh(
            provider, settings, refresh_token=decrypt(connection.refresh_token_encrypted)
        )
    except ProviderError as exc:
        if exc.reauthorize:
            connection.status = "error"
            connection.last_error = exc.message[:500]
            await session.commit()
        raise IntegrationUnavailableError(exc.message) from exc
    connection.access_token_encrypted = encrypt(grant.access_token)
    if grant.refresh_token:
        connection.refresh_token_encrypted = encrypt(grant.refresh_token)
    connection.expires_at = grant.expires_at
    if grant.scopes:
        connection.scopes = grant.scopes
    await session.commit()
    return grant.access_token
