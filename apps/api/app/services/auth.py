"""Authentication: registration, sign-in, refresh-token rotation and sign-out.

Runs on *system* sessions (RLS bypass) because no tenant context exists before
a user is identified. Keep this module small and audited.
"""

import hashlib
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

from redis.exceptions import RedisError
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.core.errors import (
    ConflictError,
    ForbiddenError,
    RateLimitedError,
    ServiceUnavailableError,
    UnauthorizedError,
)
from app.core.logging import get_logger
from app.core.rate_limit import RateLimiter
from app.core.security import (
    AccessTokenClaims,
    burn_password_check,
    create_access_token,
    generate_refresh_token,
    hash_password,
    hash_token,
    password_needs_rehash,
    verify_password,
)
from app.db.session import system_session
from app.models.auth_session import AuthSession, RefreshToken
from app.models.user import User
from app.services import audit

if TYPE_CHECKING:
    from app.api.deps import RequestContext

logger = get_logger("nexus.auth")

INVALID_CREDENTIALS = "Invalid email or password."
INVALID_SESSION = "Your session is invalid or has expired."
REGISTER_LIMIT_PER_HOUR = 10


@dataclass(frozen=True, slots=True)
class IssuedTokens:
    access_token: str
    refresh_token: str
    refresh_expires_at: datetime
    session_id: uuid.UUID
    user_id: uuid.UUID


def _email_key(email: str) -> str:
    # Never put raw email addresses into Redis keys.
    return hashlib.sha256(email.encode()).hexdigest()[:32]


class AuthService:
    def __init__(
        self,
        factory: async_sessionmaker[AsyncSession],
        settings: Settings,
        rate_limiter: RateLimiter,
    ) -> None:
        self._factory = factory
        self._settings = settings
        self._limiter = rate_limiter

    # -- public operations ---------------------------------------------------

    async def register(
        self, *, email: str, password: str, full_name: str, ctx: "RequestContext"
    ) -> IssuedTokens:
        if not self._settings.allow_registration:
            raise ForbiddenError("Registration is disabled.", code="registration_disabled")
        await self._enforce_limit(f"register:ip:{ctx.ip_address}", REGISTER_LIMIT_PER_HOUR, 3600)

        async with system_session(self._factory) as session:
            existing = await session.scalar(select(User.id).where(User.email == email))
            if existing is not None:
                raise ConflictError("An account with this email already exists.")
            user = User(email=email, password_hash=hash_password(password), full_name=full_name)
            session.add(user)
            try:
                await session.flush()
            except IntegrityError as exc:  # concurrent registration with the same email
                raise ConflictError("An account with this email already exists.") from exc
            tokens = await self._start_session(session, user, ctx)
            audit.record(
                session,
                action="auth.registered",
                ctx=ctx,
                actor_user_id=user.id,
                resource_type="user",
                resource_id=user.id,
            )
            await session.commit()
        logger.info("auth.registered", user_id=str(user.id))
        return tokens

    async def login(self, *, email: str, password: str, ctx: "RequestContext") -> IssuedTokens:
        window = self._settings.login_rate_limit_window_seconds
        attempts = self._settings.login_rate_limit_attempts
        await self._enforce_limit(f"login:ip:{ctx.ip_address}", attempts * 3, window)
        await self._enforce_limit(f"login:email:{_email_key(email)}", attempts, window)

        async with system_session(self._factory) as session:
            user = await session.scalar(select(User).where(User.email == email))
            if user is None:
                burn_password_check(password)  # equalise timing for unknown accounts
                await self._record_failed_login(session, ctx, user_id=None)
                raise UnauthorizedError(INVALID_CREDENTIALS)
            if not verify_password(user.password_hash, password) or not user.is_active:
                await self._record_failed_login(session, ctx, user_id=user.id)
                raise UnauthorizedError(INVALID_CREDENTIALS)

            if password_needs_rehash(user.password_hash):
                user.password_hash = hash_password(password)
            user.last_login_at = datetime.now(UTC)
            tokens = await self._start_session(session, user, ctx)
            audit.record(session, action="auth.login", ctx=ctx, actor_user_id=user.id)
            await session.commit()
        return tokens

    async def refresh(self, *, refresh_token: str, ctx: "RequestContext") -> IssuedTokens:
        now = datetime.now(UTC)
        async with system_session(self._factory) as session:
            row = (
                await session.execute(
                    select(RefreshToken, AuthSession, User)
                    .join(AuthSession, AuthSession.id == RefreshToken.session_id)
                    .join(User, User.id == AuthSession.user_id)
                    .where(RefreshToken.token_hash == hash_token(refresh_token))
                    .with_for_update(of=[RefreshToken, AuthSession])
                )
            ).one_or_none()
            if row is None:
                raise UnauthorizedError(INVALID_SESSION)
            token, auth_session, user = row

            if token.used_at is not None:
                # A rotated-out token came back: it was stolen or replayed. Kill the session.
                if auth_session.revoked_at is None:
                    auth_session.revoked_at = now
                    auth_session.revoked_reason = "refresh_token_reuse"
                    audit.record(
                        session,
                        action="auth.refresh_token_reuse_detected",
                        ctx=ctx,
                        actor_user_id=user.id,
                        resource_type="auth_session",
                        resource_id=auth_session.id,
                    )
                    await session.commit()
                logger.warning(
                    "auth.refresh_token_reuse", user_id=str(user.id), session=str(auth_session.id)
                )
                raise UnauthorizedError(INVALID_SESSION)

            if (
                auth_session.revoked_at is not None
                or auth_session.expires_at <= now
                or token.expires_at <= now
                or not user.is_active
            ):
                raise UnauthorizedError(INVALID_SESSION)

            token.used_at = now
            auth_session.last_used_at = now
            tokens = self._issue_tokens(session, user, auth_session)
            await session.commit()
        return tokens

    async def logout(
        self,
        *,
        session_id: uuid.UUID | None,
        refresh_token: str | None,
        ctx: "RequestContext",
    ) -> None:
        async with system_session(self._factory) as session:
            if session_id is None and refresh_token:
                session_id = await session.scalar(
                    select(RefreshToken.session_id).where(
                        RefreshToken.token_hash == hash_token(refresh_token)
                    )
                )
            if session_id is None:
                return
            result = await session.execute(
                update(AuthSession)
                .where(AuthSession.id == session_id, AuthSession.revoked_at.is_(None))
                .values(revoked_at=datetime.now(UTC), revoked_reason="logout")
                .returning(AuthSession.user_id)
            )
            user_id = result.scalar_one_or_none()
            if user_id is not None:
                audit.record(session, action="auth.logout", ctx=ctx, actor_user_id=user_id)
            await session.commit()

    # -- internals -----------------------------------------------------------

    async def _start_session(
        self, session: AsyncSession, user: User, ctx: "RequestContext"
    ) -> IssuedTokens:
        now = datetime.now(UTC)
        auth_session = AuthSession(
            user_id=user.id,
            expires_at=now + timedelta(seconds=self._settings.refresh_token_ttl_seconds),
            last_used_at=now,
            user_agent=ctx.user_agent,
            ip_address=ctx.ip_address,
        )
        session.add(auth_session)
        await session.flush()
        return self._issue_tokens(session, user, auth_session)

    def _issue_tokens(
        self, session: AsyncSession, user: User, auth_session: AuthSession
    ) -> IssuedTokens:
        refresh_token = generate_refresh_token()
        session.add(
            RefreshToken(
                session_id=auth_session.id,
                token_hash=hash_token(refresh_token),
                # Absolute session lifetime: rotation never extends it.
                expires_at=auth_session.expires_at,
            )
        )
        access_token = create_access_token(
            user_id=user.id,
            session_id=auth_session.id,
            secret=self._settings.jwt_secret.get_secret_value(),
            issuer=self._settings.jwt_issuer,
            ttl_seconds=self._settings.access_token_ttl_seconds,
        )
        return IssuedTokens(
            access_token=access_token,
            refresh_token=refresh_token,
            refresh_expires_at=auth_session.expires_at,
            session_id=auth_session.id,
            user_id=user.id,
        )

    async def _record_failed_login(
        self, session: AsyncSession, ctx: "RequestContext", *, user_id: uuid.UUID | None
    ) -> None:
        audit.record(
            session,
            action="auth.login_failed",
            ctx=ctx,
            actor_user_id=user_id,
            details={"reason": "invalid_credentials"},
        )
        await session.commit()

    async def _enforce_limit(self, key: str, limit: int, window_seconds: int) -> None:
        try:
            result = await self._limiter.hit(key, limit=limit, window_seconds=window_seconds)
        except RedisError as exc:
            # Fail closed: without rate limiting, credential stuffing is unbounded.
            logger.error("auth.rate_limiter_unavailable", error_type=type(exc).__name__)
            raise ServiceUnavailableError(
                "Sign-in is temporarily unavailable. Please try again shortly."
            ) from exc
        if not result.allowed:
            raise RateLimitedError(
                "Too many attempts. Please wait before trying again.",
                retry_after_seconds=result.retry_after_seconds,
            )


async def load_session_user(session: AsyncSession, claims: AccessTokenClaims) -> User | None:
    """The user behind a valid access token, if its session is still live."""
    now = datetime.now(UTC)
    return await session.scalar(
        select(User)
        .join(AuthSession, AuthSession.user_id == User.id)
        .where(
            AuthSession.id == claims.session_id,
            User.id == claims.user_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
            User.is_active.is_(True),
        )
    )
