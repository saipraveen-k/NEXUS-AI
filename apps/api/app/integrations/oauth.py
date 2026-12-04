"""OAuth 2.0 clients for third-party providers (Google Workspace, Slack).

Security:
* Authorization uses a random, single-use ``state`` (stored server-side, bound to the user and
  organization that started it, 10-minute lifetime) and, for Google, PKCE (S256).
* Client secrets and tokens stay on the API server; tokens are stored Fernet-encrypted.
* Only fixed, documented provider endpoints are called, with redirects disabled.
* Provider error bodies are never shown verbatim; callers get a short, safe message.
"""

import base64
import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlencode

import httpx2

from app.core.config import Settings

USER_AGENT = "NEXUS-AI-Integrations/1.0"

# Tests replace this with an httpx2.MockTransport; production uses the network.
_transport: httpx2.AsyncBaseTransport | None = None


def set_transport(transport: httpx2.AsyncBaseTransport | None) -> None:
    global _transport
    _transport = transport


def client(settings: Settings) -> httpx2.AsyncClient:
    return httpx2.AsyncClient(
        timeout=settings.integration_timeout_seconds,
        follow_redirects=False,
        transport=_transport,
        headers={"User-Agent": USER_AGENT},
    )


class ProviderError(Exception):
    """The provider refused or failed a request. ``message`` is safe to show."""

    def __init__(self, message: str, *, reauthorize: bool = False) -> None:
        super().__init__(message)
        self.message = message
        # True when the stored grant is no longer valid and an admin must reconnect.
        self.reauthorize = reauthorize


@dataclass(frozen=True, slots=True)
class Provider:
    key: str
    name: str
    authorize_url: str
    token_url: str
    revoke_url: str | None
    scopes: tuple[str, ...]
    scope_separator: str
    pkce: bool
    client_id_env: str
    client_secret_env: str

    def credentials(self, settings: Settings) -> tuple[str, str] | None:
        if self.key == "google_workspace":
            cid, secret = settings.google_oauth_client_id, settings.google_oauth_client_secret
        else:
            cid, secret = settings.slack_client_id, settings.slack_client_secret
        if not cid or secret is None or not secret.get_secret_value():
            return None
        return cid, secret.get_secret_value()

    def redirect_uri(self, settings: Settings) -> str:
        base = settings.public_api_url.rstrip("/")
        return f"{base}/api/v1/integrations/oauth/{self.key}/callback"


GOOGLE = Provider(
    key="google_workspace",
    name="Google Workspace",
    authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
    token_url="https://oauth2.googleapis.com/token",  # noqa: S106 - a URL, not a secret
    revoke_url="https://oauth2.googleapis.com/revoke",
    scopes=(
        "openid",
        "email",
        "https://www.googleapis.com/auth/gmail.readonly",
        "https://www.googleapis.com/auth/gmail.send",
        "https://www.googleapis.com/auth/calendar.events",
    ),
    scope_separator=" ",
    pkce=True,
    client_id_env="GOOGLE_OAUTH_CLIENT_ID",
    client_secret_env="GOOGLE_OAUTH_CLIENT_SECRET",  # noqa: S106 - an env var name
)

SLACK = Provider(
    key="slack",
    name="Slack",
    authorize_url="https://slack.com/oauth/v2/authorize",
    token_url="https://slack.com/api/oauth.v2.access",  # noqa: S106
    revoke_url="https://slack.com/api/auth.revoke",
    scopes=("channels:read", "channels:history", "groups:read", "groups:history", "chat:write"),
    scope_separator=",",
    pkce=False,
    client_id_env="SLACK_CLIENT_ID",
    client_secret_env="SLACK_CLIENT_SECRET",  # noqa: S106
)

PROVIDERS: dict[str, Provider] = {GOOGLE.key: GOOGLE, SLACK.key: SLACK}


def new_state() -> str:
    return secrets.token_urlsafe(32)


def new_verifier() -> str:
    return secrets.token_urlsafe(64)


def challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode()).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


def authorize_url(
    provider: Provider, settings: Settings, *, state: str, verifier: str | None
) -> str:
    creds = provider.credentials(settings)
    assert creds is not None  # noqa: S101 - callers check configuration first
    params: dict[str, str] = {
        "client_id": creds[0],
        "redirect_uri": provider.redirect_uri(settings),
        "response_type": "code",
        "scope": provider.scope_separator.join(provider.scopes),
        "state": state,
    }
    if provider.key == "google_workspace":
        # Offline access returns a refresh token; consent makes Google send it on reconnects.
        params.update(access_type="offline", prompt="consent", include_granted_scopes="true")
    if provider.pkce and verifier:
        params.update(code_challenge=challenge(verifier), code_challenge_method="S256")
    return f"{provider.authorize_url}?{urlencode(params)}"


@dataclass(frozen=True, slots=True)
class Grant:
    access_token: str
    refresh_token: str | None
    expires_at: datetime | None
    scopes: list[str]
    account_id: str
    account_name: str


def _expiry(body: dict[str, Any]) -> datetime | None:
    seconds = body.get("expires_in")
    if isinstance(seconds, int) and seconds > 0:
        return datetime.now(UTC) + timedelta(seconds=seconds)
    return None


async def exchange_code(
    provider: Provider, settings: Settings, *, code: str, verifier: str | None
) -> Grant:
    creds = provider.credentials(settings)
    if creds is None:
        raise ProviderError(f"{provider.name} is not configured on this server.")
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": provider.redirect_uri(settings),
        "client_id": creds[0],
        "client_secret": creds[1],
    }
    if provider.pkce and verifier:
        data["code_verifier"] = verifier
    async with client(settings) as http:
        try:
            response = await http.post(provider.token_url, data=data)
            body: dict[str, Any] = response.json()
        except (httpx2.HTTPError, ValueError) as exc:
            raise ProviderError(f"Could not reach {provider.name}.") from exc
        if provider.key == "slack":
            if not body.get("ok") or not body.get("access_token"):
                raise ProviderError("Slack did not accept the authorization.")
            team = body.get("team") or {}
            return Grant(
                access_token=str(body["access_token"]),
                refresh_token=body.get("refresh_token"),
                expires_at=_expiry(body),
                scopes=[s for s in str(body.get("scope", "")).split(",") if s],
                account_id=str(team.get("id", "")),
                account_name=str(team.get("name") or "Slack workspace"),
            )
        if response.status_code != 200 or "access_token" not in body:
            raise ProviderError("Google did not accept the authorization.")
        access_token = str(body["access_token"])
        try:
            info = await http.get(
                "https://openidconnect.googleapis.com/v1/userinfo",
                headers={"Authorization": f"Bearer {access_token}"},
            )
            identity: dict[str, Any] = info.json()
        except (httpx2.HTTPError, ValueError) as exc:
            raise ProviderError("Could not read the Google account.") from exc
        if info.status_code != 200 or not identity.get("sub"):
            raise ProviderError("Could not read the Google account.")
        return Grant(
            access_token=access_token,
            refresh_token=body.get("refresh_token"),
            expires_at=_expiry(body),
            scopes=[s for s in str(body.get("scope", "")).split(" ") if s],
            account_id=str(identity["sub"]),
            account_name=str(identity.get("email") or identity["sub"]),
        )


async def refresh(provider: Provider, settings: Settings, *, refresh_token: str) -> Grant:
    """New access token from a refresh token (Google). Account fields are left empty."""
    creds = provider.credentials(settings)
    if creds is None:
        raise ProviderError(f"{provider.name} is not configured on this server.")
    async with client(settings) as http:
        try:
            response = await http.post(
                provider.token_url,
                data={
                    "grant_type": "refresh_token",
                    "refresh_token": refresh_token,
                    "client_id": creds[0],
                    "client_secret": creds[1],
                },
            )
            body: dict[str, Any] = response.json()
        except (httpx2.HTTPError, ValueError) as exc:
            raise ProviderError(f"Could not reach {provider.name}.") from exc
    if body.get("error") == "invalid_grant":
        raise ProviderError(
            f"{provider.name} no longer accepts this connection. An admin needs to reconnect it.",
            reauthorize=True,
        )
    if response.status_code != 200 or "access_token" not in body:
        raise ProviderError(f"{provider.name} did not refresh the connection.")
    scopes = [s for s in str(body.get("scope", "")).split(" ") if s]
    return Grant(
        access_token=str(body["access_token"]),
        refresh_token=body.get("refresh_token"),
        expires_at=_expiry(body),
        scopes=scopes,
        account_id="",
        account_name="",
    )


async def revoke(provider: Provider, settings: Settings, *, token: str) -> bool:
    """Best effort: ask the provider to revoke the grant. Returns whether it confirmed."""
    if provider.revoke_url is None:
        return False
    async with client(settings) as http:
        try:
            if provider.key == "slack":
                response = await http.post(
                    provider.revoke_url, headers={"Authorization": f"Bearer {token}"}
                )
                return bool(response.json().get("ok"))
            response = await http.post(provider.revoke_url, data={"token": token})
            return response.status_code == 200
        except (httpx2.HTTPError, ValueError):
            return False
