"""Authentication: registration, sign-in (with optional two-factor codes), refresh-token
rotation, sign-out, email verification and password reset.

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

from app.core import crypto, mailer, totp
from app.core.config import Settings
from app.core.errors import (
    AppError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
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
from app.models.auth_session import AuthSession, RefreshToken, UserMfa, UserToken
from app.models.user import User
from app.schemas.auth import SessionOut
from app.services import audit

if TYPE_CHECKING:
    from app.api.deps import RequestContext

logger = get_logger("nexus.auth")

INVALID_CREDENTIALS = "Invalid email or password."
INVALID_SESSION = "Your session is invalid or has expired."
REGISTER_LIMIT_PER_HOUR = 10
INVALID_LINK = "This link is invalid, was already used or has expired. Request a new one."
VERIFY_EMAIL = "verify_email"
RESET_PASSWORD = "reset_password"  # noqa: S105 - a token purpose, not a secret
MFA_LOGIN = "mfa_login"
MFA_CHALLENGE_TTL = timedelta(minutes=5)
MFA_ISSUER = "NEXUS AI"
INVALID_CODE = (
    "That code is not valid. Use the current code from your authenticator app "
    "or an unused recovery code."
)


class InvalidLinkError(AppError):
    status_code = 400
    code = "invalid_link"


class WrongPasswordError(AppError):
    status_code = 400
    code = "wrong_password"


class InvalidCodeError(AppError):
    status_code = 400
    code = "invalid_code"


@dataclass(frozen=True, slots=True)
class MfaChallenge:
    """The password was right; a second-factor code is needed to finish signing in."""

    token: str
    expires_in_seconds: int


@dataclass(frozen=True, slots=True)
class MfaSetup:
    secret: str
    otpauth_uri: str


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
            link = await self._issue_link(session, user.id, VERIFY_EMAIL)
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
        await mailer.send(self._settings, self._verification_email(email, full_name, link))
        return tokens

    # -- email verification ----------------------------------------------------

    def _verification_email(self, email: str, full_name: str, token: str) -> mailer.Email:
        url = f"{self._settings.public_web_url.rstrip('/')}/verify-email?token={token}"
        hours = self._settings.email_verification_ttl_hours
        return mailer.Email(
            to=email,
            subject="Confirm your email address for NEXUS AI",
            text=(
                f"Hi {full_name},\n\nConfirm that this is your email address:\n{url}\n\n"
                f"The link works once and expires in {hours} hours. If you didn't create a "
                "NEXUS AI account, you can ignore this email.\n"
            ),
        )

    async def resend_verification(self, *, user_id: uuid.UUID, ctx: "RequestContext") -> bool:
        """Send a new verification link. Returns whether the email was handed to SMTP."""
        await self._enforce_limit(f"verify:user:{user_id}", 5, 3600)
        async with system_session(self._factory) as session:
            user = await session.get(User, user_id)
            if user is None or not user.is_active:
                raise UnauthorizedError(INVALID_SESSION)
            if user.email_verified_at is not None:
                raise ConflictError("Your email address is already verified.")
            token = await self._issue_link(session, user.id, VERIFY_EMAIL)
            audit.record(session, action="auth.verification_sent", ctx=ctx, actor_user_id=user.id)
            await session.commit()
            email = self._verification_email(user.email, user.full_name, token)
        return await mailer.send(self._settings, email)

    async def verify_email(self, *, token: str, ctx: "RequestContext") -> None:
        async with system_session(self._factory) as session:
            row = await self._consume_link(session, token, VERIFY_EMAIL)
            user = await session.get(User, row.user_id)
            if user is None or not user.is_active:
                raise InvalidLinkError(INVALID_LINK)
            if user.email_verified_at is None:
                user.email_verified_at = datetime.now(UTC)
            audit.record(session, action="auth.email_verified", ctx=ctx, actor_user_id=user.id)
            await session.commit()

    # -- passwords ---------------------------------------------------------------

    async def forgot_password(self, *, email: str, ctx: "RequestContext") -> mailer.Email | None:
        """Issue a reset link if the account exists. The caller sends the returned email in
        the background and answers the same way either way, so the response reveals
        nothing about which addresses have accounts."""
        await self._enforce_limit(f"reset:ip:{ctx.ip_address}", 10, 3600)
        await self._enforce_limit(f"reset:email:{_email_key(email)}", 3, 3600)
        async with system_session(self._factory) as session:
            user = await session.scalar(select(User).where(User.email == email))
            if user is None or not user.is_active:
                return None
            token = await self._issue_link(session, user.id, RESET_PASSWORD)
            audit.record(
                session, action="auth.password_reset_requested", ctx=ctx, actor_user_id=user.id
            )
            await session.commit()
            url = f"{self._settings.public_web_url.rstrip('/')}/reset-password?token={token}"
            minutes = self._settings.password_reset_ttl_minutes
            return mailer.Email(
                to=user.email,
                subject="Reset your NEXUS AI password",
                text=(
                    f"Hi {user.full_name},\n\nSomeone asked to reset the password for this "
                    f"NEXUS AI account. To choose a new password, open:\n{url}\n\n"
                    f"The link works once and expires in {minutes} minutes. If it wasn't you, "
                    "ignore this email; your password stays the same.\n"
                ),
            )

    async def reset_password(self, *, token: str, password: str, ctx: "RequestContext") -> None:
        async with system_session(self._factory) as session:
            row = await self._consume_link(session, token, RESET_PASSWORD)
            user = await session.get(User, row.user_id)
            if user is None or not user.is_active:
                raise InvalidLinkError(INVALID_LINK)
            now = datetime.now(UTC)
            user.password_hash = hash_password(password)
            # Opening a link sent to the address proves control of it.
            user.email_verified_at = user.email_verified_at or now
            await self._supersede_links(session, user.id, RESET_PASSWORD)
            # A sign-in half-done with the old password must not finish afterwards.
            await self._supersede_links(session, user.id, MFA_LOGIN)
            revoked = await self._revoke_sessions(
                session, user.id, keep=None, reason="password_reset"
            )
            audit.record(
                session,
                action="auth.password_reset",
                ctx=ctx,
                actor_user_id=user.id,
                details={"sessions_signed_out": revoked},
            )
            await session.commit()
            notice = self._password_notice(user)
        await mailer.send(self._settings, notice)

    async def change_password(
        self,
        *,
        user_id: uuid.UUID,
        session_id: uuid.UUID,
        current_password: str,
        new_password: str,
        ctx: "RequestContext",
    ) -> int:
        """Change the password and sign out every other device. Returns how many."""
        await self._enforce_limit(f"password:user:{user_id}", 10, 3600)
        async with system_session(self._factory) as session:
            user = await session.get(User, user_id)
            if user is None or not user.is_active:
                raise UnauthorizedError(INVALID_SESSION)
            if not verify_password(user.password_hash, current_password):
                audit.record(
                    session, action="auth.password_change_failed", ctx=ctx, actor_user_id=user.id
                )
                await session.commit()
                raise WrongPasswordError("The current password is incorrect.")
            user.password_hash = hash_password(new_password)
            await self._supersede_links(session, user.id, RESET_PASSWORD)
            # A sign-in half-done with the old password must not finish afterwards.
            await self._supersede_links(session, user.id, MFA_LOGIN)
            revoked = await self._revoke_sessions(
                session, user.id, keep=session_id, reason="password_changed"
            )
            audit.record(
                session,
                action="auth.password_changed",
                ctx=ctx,
                actor_user_id=user.id,
                details={"sessions_signed_out": revoked},
            )
            await session.commit()
            notice = self._password_notice(user)
        await mailer.send(self._settings, notice)
        return revoked

    def _password_notice(self, user: User) -> mailer.Email:
        url = f"{self._settings.public_web_url.rstrip('/')}/forgot-password"
        return mailer.Email(
            to=user.email,
            subject="Your NEXUS AI password was changed",
            text=(
                f"Hi {user.full_name},\n\nThe password for your NEXUS AI account was just "
                "changed, and other devices were signed out. If this wasn't you, reset your "
                f"password now: {url}\n"
            ),
        )

    async def login(
        self, *, email: str, password: str, ctx: "RequestContext"
    ) -> IssuedTokens | MfaChallenge:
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
            if user.mfa_enabled_at is not None:
                challenge = await self._issue_link(session, user.id, MFA_LOGIN)
                audit.record(session, action="auth.mfa_challenged", ctx=ctx, actor_user_id=user.id)
                await session.commit()
                return MfaChallenge(
                    token=challenge,
                    expires_in_seconds=int(MFA_CHALLENGE_TTL.total_seconds()),
                )
            user.last_login_at = datetime.now(UTC)
            tokens = await self._start_session(session, user, ctx)
            audit.record(session, action="auth.login", ctx=ctx, actor_user_id=user.id)
            await session.commit()
        return tokens

    # -- two-factor sign-in --------------------------------------------------------

    async def complete_mfa_login(
        self, *, challenge: str, code: str, ctx: "RequestContext"
    ) -> IssuedTokens:
        """Second step of sign-in: a current authenticator code or an unused recovery code."""
        await self._enforce_limit(f"mfa:challenge:{hash_token(challenge)[:32]}", 5, 300)
        async with system_session(self._factory) as session:
            row = await session.scalar(
                select(UserToken)
                .where(
                    UserToken.token_hash == hash_token(challenge), UserToken.purpose == MFA_LOGIN
                )
                .with_for_update()
            )
            if row is None or row.used_at is not None or row.expires_at <= datetime.now(UTC):
                raise InvalidLinkError("This sign-in attempt has expired. Sign in again.")
            await self._enforce_limit(f"mfa:user:{row.user_id}", 10, 900)
            user = await session.get(User, row.user_id)
            mfa = await session.get(UserMfa, row.user_id, with_for_update=True)
            if user is None or not user.is_active or mfa is None or mfa.enabled_at is None:
                raise InvalidLinkError("This sign-in attempt has expired. Sign in again.")
            method = self._check_second_factor(mfa, code)
            if method is None:
                audit.record(session, action="auth.mfa_failed", ctx=ctx, actor_user_id=user.id)
                await session.commit()
                raise InvalidCodeError(INVALID_CODE)
            row.used_at = datetime.now(UTC)
            user.last_login_at = datetime.now(UTC)
            tokens = await self._start_session(session, user, ctx)
            audit.record(
                session,
                action="auth.login",
                ctx=ctx,
                actor_user_id=user.id,
                details={
                    "second_factor": method,
                    "recovery_codes_left": len(mfa.recovery_code_hashes),
                },
            )
            await session.commit()
        return tokens

    def _check_second_factor(self, mfa: UserMfa, code: str) -> str | None:
        """Accept a TOTP code (once per time step) or consume a recovery code."""
        if totp.looks_like_recovery_code(code):
            digest = totp.hash_recovery_code(code)
            if digest in mfa.recovery_code_hashes:
                mfa.recovery_code_hashes = [h for h in mfa.recovery_code_hashes if h != digest]
                return "recovery_code"
            return None
        step = totp.verify(crypto.decrypt(mfa.secret_encrypted), code, last_step=mfa.last_step)
        if step is None:
            return None
        mfa.last_step = step
        return "totp"

    async def _verified_user(
        self, session: AsyncSession, user_id: uuid.UUID, password: str, ctx: "RequestContext"
    ) -> User:
        await self._enforce_limit(f"mfa:manage:{user_id}", 10, 3600)
        user = await session.get(User, user_id, with_for_update=True)
        if user is None or not user.is_active:
            raise UnauthorizedError(INVALID_SESSION)
        if not verify_password(user.password_hash, password):
            audit.record(session, action="auth.mfa_password_failed", ctx=ctx, actor_user_id=user.id)
            await session.commit()
            raise WrongPasswordError("The password is incorrect.")
        return user

    async def start_mfa_setup(
        self, *, user_id: uuid.UUID, password: str, ctx: "RequestContext"
    ) -> MfaSetup:
        """Create a new authenticator secret. It takes effect only once a code confirms it."""
        async with system_session(self._factory) as session:
            user = await self._verified_user(session, user_id, password, ctx)
            if user.mfa_enabled_at is not None:
                raise ConflictError("Two-factor sign-in is already on. Turn it off first.")
            secret = totp.generate_secret()
            encrypted = crypto.encrypt(secret)  # 503 if credential storage isn't configured
            mfa = await session.get(UserMfa, user.id, with_for_update=True)
            if mfa is None:
                session.add(
                    UserMfa(
                        user_id=user.id,
                        secret_encrypted=encrypted,
                        recovery_code_hashes=[],
                        created_at=datetime.now(UTC),
                    )
                )
            else:
                mfa.secret_encrypted = encrypted
                mfa.last_step = None
                mfa.recovery_code_hashes = []
            audit.record(session, action="auth.mfa_setup_started", ctx=ctx, actor_user_id=user.id)
            await session.commit()
            uri = totp.provisioning_uri(secret, account=user.email, issuer=MFA_ISSUER)
        return MfaSetup(secret=secret, otpauth_uri=uri)

    async def enable_mfa(
        self, *, user_id: uuid.UUID, code: str, ctx: "RequestContext"
    ) -> list[str]:
        """Confirm the setup with a code from the app. Returns recovery codes, shown once."""
        await self._enforce_limit(f"mfa:manage:{user_id}", 10, 3600)
        async with system_session(self._factory) as session:
            user = await session.get(User, user_id, with_for_update=True)
            mfa = await session.get(UserMfa, user_id, with_for_update=True)
            if user is None or not user.is_active:
                raise UnauthorizedError(INVALID_SESSION)
            if user.mfa_enabled_at is not None:
                raise ConflictError("Two-factor sign-in is already on.")
            if mfa is None:
                raise ConflictError("Start the setup first.")
            step = totp.verify(crypto.decrypt(mfa.secret_encrypted), code, last_step=None)
            if step is None:
                raise InvalidCodeError(
                    "That code doesn't match. Check the time on your phone and try the newest code."
                )
            codes = totp.generate_recovery_codes()
            now = datetime.now(UTC)
            mfa.enabled_at = now
            mfa.last_step = step
            mfa.recovery_code_hashes = [totp.hash_recovery_code(c) for c in codes]
            user.mfa_enabled_at = now
            audit.record(session, action="auth.mfa_enabled", ctx=ctx, actor_user_id=user.id)
            await session.commit()
            notice = self._mfa_notice(user, enabled=True)
        await mailer.send(self._settings, notice)
        return codes

    async def disable_mfa(
        self, *, user_id: uuid.UUID, password: str, code: str, ctx: "RequestContext"
    ) -> None:
        async with system_session(self._factory) as session:
            user = await self._verified_user(session, user_id, password, ctx)
            mfa = await session.get(UserMfa, user_id, with_for_update=True)
            if user.mfa_enabled_at is None or mfa is None or mfa.enabled_at is None:
                raise ConflictError("Two-factor sign-in is not on.")
            if self._check_second_factor(mfa, code) is None:
                audit.record(session, action="auth.mfa_failed", ctx=ctx, actor_user_id=user.id)
                await session.commit()
                raise InvalidCodeError(INVALID_CODE)
            await session.delete(mfa)
            user.mfa_enabled_at = None
            await self._supersede_links(session, user.id, MFA_LOGIN)
            audit.record(session, action="auth.mfa_disabled", ctx=ctx, actor_user_id=user.id)
            await session.commit()
            notice = self._mfa_notice(user, enabled=False)
        await mailer.send(self._settings, notice)

    async def regenerate_recovery_codes(
        self, *, user_id: uuid.UUID, password: str, code: str, ctx: "RequestContext"
    ) -> list[str]:
        async with system_session(self._factory) as session:
            user = await self._verified_user(session, user_id, password, ctx)
            mfa = await session.get(UserMfa, user_id, with_for_update=True)
            if user.mfa_enabled_at is None or mfa is None or mfa.enabled_at is None:
                raise ConflictError("Two-factor sign-in is not on.")
            if self._check_second_factor(mfa, code) is None:
                audit.record(session, action="auth.mfa_failed", ctx=ctx, actor_user_id=user.id)
                await session.commit()
                raise InvalidCodeError(INVALID_CODE)
            codes = totp.generate_recovery_codes()
            mfa.recovery_code_hashes = [totp.hash_recovery_code(c) for c in codes]
            audit.record(
                session, action="auth.mfa_recovery_codes_replaced", ctx=ctx, actor_user_id=user.id
            )
            await session.commit()
        return codes

    def _mfa_notice(self, user: User, *, enabled: bool) -> mailer.Email:
        state = "turned on" if enabled else "turned off"
        return mailer.Email(
            to=user.email,
            subject=f"Two-factor sign-in was {state} for NEXUS AI",
            text=(
                f"Hi {user.full_name},\n\nTwo-factor sign-in was just {state} for your NEXUS AI "
                "account. If this wasn't you, reset your password and contact your administrator.\n"
            ),
        )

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

    # -- signed-in devices ---------------------------------------------------

    async def list_sessions(
        self, *, user_id: uuid.UUID, current_session_id: uuid.UUID
    ) -> list[SessionOut]:
        """The caller's own active sessions, most recently used first."""
        now = datetime.now(UTC)
        async with system_session(self._factory) as session:
            rows = (
                await session.scalars(
                    select(AuthSession)
                    .where(
                        AuthSession.user_id == user_id,
                        AuthSession.revoked_at.is_(None),
                        AuthSession.expires_at > now,
                    )
                    .order_by(AuthSession.last_used_at.desc().nulls_last())
                )
            ).all()
        return [
            SessionOut(
                id=row.id,
                created_at=row.created_at,
                last_used_at=row.last_used_at,
                expires_at=row.expires_at,
                ip_address=row.ip_address,
                user_agent=row.user_agent,
                current=row.id == current_session_id,
            )
            for row in rows
        ]

    async def revoke_session(
        self, *, user_id: uuid.UUID, session_id: uuid.UUID, ctx: "RequestContext"
    ) -> None:
        """Sign out one of the caller's own devices (404 for anyone else's)."""
        async with system_session(self._factory) as session:
            result = await session.execute(
                update(AuthSession)
                .where(
                    AuthSession.id == session_id,
                    AuthSession.user_id == user_id,
                    AuthSession.revoked_at.is_(None),
                )
                .values(revoked_at=datetime.now(UTC), revoked_reason="revoked_by_user")
                .returning(AuthSession.id)
            )
            if result.scalar_one_or_none() is None:
                raise NotFoundError("That session doesn't exist or has already ended.")
            audit.record(
                session,
                action="auth.session_revoked",
                ctx=ctx,
                actor_user_id=user_id,
                resource_type="auth_session",
                resource_id=session_id,
            )
            await session.commit()

    async def revoke_other_sessions(
        self, *, user_id: uuid.UUID, keep: uuid.UUID, ctx: "RequestContext"
    ) -> int:
        async with system_session(self._factory) as session:
            count = await self._revoke_sessions(
                session, user_id, keep=keep, reason="revoked_by_user"
            )
            audit.record(
                session,
                action="auth.other_sessions_revoked",
                ctx=ctx,
                actor_user_id=user_id,
                details={"sessions_signed_out": count},
            )
            await session.commit()
        return count

    # -- internals -----------------------------------------------------------

    async def _supersede_links(
        self, session: AsyncSession, user_id: uuid.UUID, purpose: str
    ) -> None:
        await session.execute(
            update(UserToken)
            .where(
                UserToken.user_id == user_id,
                UserToken.purpose == purpose,
                UserToken.used_at.is_(None),
            )
            .values(used_at=datetime.now(UTC))
        )

    async def _issue_link(self, session: AsyncSession, user_id: uuid.UUID, purpose: str) -> str:
        await self._supersede_links(session, user_id, purpose)
        ttl = (
            timedelta(hours=self._settings.email_verification_ttl_hours)
            if purpose == VERIFY_EMAIL
            else MFA_CHALLENGE_TTL
            if purpose == MFA_LOGIN
            else timedelta(minutes=self._settings.password_reset_ttl_minutes)
        )
        token = generate_refresh_token()
        session.add(
            UserToken(
                user_id=user_id,
                purpose=purpose,
                token_hash=hash_token(token),
                expires_at=datetime.now(UTC) + ttl,
            )
        )
        await session.flush()
        return token

    async def _consume_link(self, session: AsyncSession, token: str, purpose: str) -> UserToken:
        row = await session.scalar(
            select(UserToken)
            .where(UserToken.token_hash == hash_token(token), UserToken.purpose == purpose)
            .with_for_update()
        )
        if row is None or row.used_at is not None or row.expires_at <= datetime.now(UTC):
            raise InvalidLinkError(INVALID_LINK)
        row.used_at = datetime.now(UTC)
        return row

    async def _revoke_sessions(
        self, session: AsyncSession, user_id: uuid.UUID, *, keep: uuid.UUID | None, reason: str
    ) -> int:
        query = update(AuthSession).where(
            AuthSession.user_id == user_id, AuthSession.revoked_at.is_(None)
        )
        if keep is not None:
            query = query.where(AuthSession.id != keep)
        result = await session.execute(
            query.values(revoked_at=datetime.now(UTC), revoked_reason=reason).returning(
                AuthSession.id
            )
        )
        return len(result.all())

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
