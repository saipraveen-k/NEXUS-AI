"""OAuth 2.0 clients for third-party providers.

Google Workspace, Microsoft 365, Slack, HubSpot and QuickBooks.

Security:
* Authorization uses a random, single-use ``state`` (stored server-side, bound to the user and
  organization that started it, 10-minute lifetime) and, for Google and Microsoft, PKCE (S256).
* Client secrets and tokens stay on the API server; tokens are stored Fernet-encrypted.
* Only fixed, documented provider endpoints are called, with redirects disabled.
* Provider error bodies are never shown verbatim; callers get a short, safe message.
"""

import base64
import hashlib
import re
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
    # Send client credentials as HTTP Basic auth (Intuit) instead of in the form body.
    basic_auth: bool = False

    def credentials(self, settings: Settings) -> tuple[str, str] | None:
        cid = getattr(settings, self.client_id_env.lower())
        secret = getattr(settings, self.client_secret_env.lower())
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

# Multi-tenant ("common") endpoint: work, school and personal Microsoft accounts.
MICROSOFT = Provider(
    key="microsoft_365",
    name="Microsoft 365",
    authorize_url="https://login.microsoftonline.com/common/oauth2/v2.0/authorize",
    token_url="https://login.microsoftonline.com/common/oauth2/v2.0/token",  # noqa: S106
    # Microsoft has no endpoint for an app to revoke one grant; users remove the app at
    # https://myapps.microsoft.com (or account.live.com/consent for personal accounts).
    revoke_url=None,
    scopes=(
        "openid",
        "email",
        "offline_access",
        "User.Read",
        "Mail.Read",
        "Mail.Send",
        "Calendars.ReadWrite",
    ),
    scope_separator=" ",
    pkce=True,
    client_id_env="MICROSOFT_OAUTH_CLIENT_ID",
    client_secret_env="MICROSOFT_OAUTH_CLIENT_SECRET",  # noqa: S106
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

HUBSPOT = Provider(
    key="hubspot",
    name="HubSpot CRM",
    authorize_url="https://app.hubspot.com/oauth/authorize",
    token_url="https://api.hubapi.com/oauth/v1/token",  # noqa: S106
    revoke_url="https://api.hubapi.com/oauth/v1/refresh-tokens",
    scopes=("oauth", "crm.objects.contacts.read", "crm.objects.deals.read"),
    scope_separator=" ",
    pkce=False,
    client_id_env="HUBSPOT_CLIENT_ID",
    client_secret_env="HUBSPOT_CLIENT_SECRET",  # noqa: S106
)

QUICKBOOKS = Provider(
    key="quickbooks",
    name="QuickBooks Online",
    authorize_url="https://appcenter.intuit.com/connect/oauth2",
    token_url="https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer",  # noqa: S106
    revoke_url="https://developer.api.intuit.com/v2/oauth2/tokens/revoke",
    scopes=("com.intuit.quickbooks.accounting",),
    scope_separator=" ",
    pkce=False,
    client_id_env="QUICKBOOKS_CLIENT_ID",
    client_secret_env="QUICKBOOKS_CLIENT_SECRET",  # noqa: S106
    basic_auth=True,
)

PROVIDERS: dict[str, Provider] = {p.key: p for p in (GOOGLE, MICROSOFT, SLACK, HUBSPOT, QUICKBOOKS)}
HUBSPOT_API = "https://api.hubapi.com"
GRAPH_API = "https://graph.microsoft.com/v1.0"
# Scopes granted implicitly or not echoed back by every provider.
IMPLICIT_SCOPES = frozenset({"openid", "email", "offline_access", "profile"})


def _scopes(provider: Provider, raw: Any) -> list[str]:
    scopes = [s for s in str(raw or "").split(" ") if s]
    if provider.key == "microsoft_365":
        # Microsoft may return Graph scopes as full URLs; store the short names we request.
        scopes = [s.removeprefix("https://graph.microsoft.com/") for s in scopes]
    return scopes


_REALM = re.compile(r"^[0-9]{1,30}$")


def quickbooks_api(settings: Settings) -> str:
    if settings.quickbooks_environment == "production":
        return "https://quickbooks.api.intuit.com"
    return "https://sandbox-quickbooks.api.intuit.com"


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


async def _token_request(
    http: httpx2.AsyncClient, provider: Provider, creds: tuple[str, str], data: dict[str, str]
) -> tuple[int, dict[str, Any]]:
    if provider.basic_auth:
        auth = base64.b64encode(f"{creds[0]}:{creds[1]}".encode()).decode()
        headers = {"Authorization": f"Basic {auth}", "Accept": "application/json"}
    else:
        data = {**data, "client_id": creds[0], "client_secret": creds[1]}
        headers = {"Accept": "application/json"}
    try:
        response = await http.post(provider.token_url, data=data, headers=headers)
        body: dict[str, Any] = response.json()
    except (httpx2.HTTPError, ValueError) as exc:
        raise ProviderError(f"Could not reach {provider.name}.") from exc
    return response.status_code, body


async def _get_json(http: httpx2.AsyncClient, url: str, token: str, what: str) -> dict[str, Any]:
    try:
        response = await http.get(
            url, headers={"Authorization": f"Bearer {token}", "Accept": "application/json"}
        )
        body: dict[str, Any] = response.json()
    except (httpx2.HTTPError, ValueError) as exc:
        raise ProviderError(f"Could not read the {what}.") from exc
    if response.status_code != 200:
        raise ProviderError(f"Could not read the {what}.")
    return body


async def exchange_code(
    provider: Provider,
    settings: Settings,
    *,
    code: str,
    verifier: str | None,
    realm_id: str | None = None,
) -> Grant:
    creds = provider.credentials(settings)
    if creds is None:
        raise ProviderError(f"{provider.name} is not configured on this server.")
    data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": provider.redirect_uri(settings),
    }
    if provider.pkce and verifier:
        data["code_verifier"] = verifier
    async with client(settings) as http:
        status, body = await _token_request(http, provider, creds, data)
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
        if status != 200 or "access_token" not in body:
            raise ProviderError(f"{provider.name} did not accept the authorization.")
        access_token = str(body["access_token"])
        refresh_token = body.get("refresh_token")
        if provider.key == "hubspot":
            info = await _get_json(
                http,
                f"{HUBSPOT_API}/oauth/v1/access-tokens/{access_token}",
                access_token,
                "HubSpot account",
            )
            if not info.get("hub_id"):
                raise ProviderError("Could not read the HubSpot account.")
            return Grant(
                access_token=access_token,
                refresh_token=refresh_token,
                expires_at=_expiry(body),
                scopes=[str(s) for s in info.get("scopes", [])],
                account_id=str(info["hub_id"]),
                account_name=str(info.get("hub_domain") or f"HubSpot {info['hub_id']}"),
            )
        if provider.key == "quickbooks":
            if realm_id is None or not _REALM.match(realm_id):
                raise ProviderError("QuickBooks did not say which company was connected.")
            info = await _get_json(
                http,
                f"{quickbooks_api(settings)}/v3/company/{realm_id}/companyinfo/{realm_id}",
                access_token,
                "QuickBooks company",
            )
            company = info.get("CompanyInfo") or {}
            return Grant(
                access_token=access_token,
                refresh_token=refresh_token,
                expires_at=_expiry(body),
                scopes=[s for s in str(body.get("scope", "")).split(" ") if s]
                or list(provider.scopes),
                account_id=realm_id,
                account_name=str(company.get("CompanyName") or f"Company {realm_id}"),
            )
        if provider.key == "microsoft_365":
            me = await _get_json(http, f"{GRAPH_API}/me", access_token, "Microsoft account")
            if not me.get("id"):
                raise ProviderError("Could not read the Microsoft account.")
            return Grant(
                access_token=access_token,
                refresh_token=refresh_token,
                expires_at=_expiry(body),
                scopes=_scopes(provider, body.get("scope")),
                account_id=str(me["id"]),
                account_name=str(me.get("mail") or me.get("userPrincipalName") or me["id"]),
            )
        identity = await _get_json(
            http,
            "https://openidconnect.googleapis.com/v1/userinfo",
            access_token,
            "Google account",
        )
        if not identity.get("sub"):
            raise ProviderError("Could not read the Google account.")
        return Grant(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_at=_expiry(body),
            scopes=[s for s in str(body.get("scope", "")).split(" ") if s],
            account_id=str(identity["sub"]),
            account_name=str(identity.get("email") or identity["sub"]),
        )


async def refresh(provider: Provider, settings: Settings, *, refresh_token: str) -> Grant:
    """New access token from a refresh token. Account fields are left empty."""
    creds = provider.credentials(settings)
    if creds is None:
        raise ProviderError(f"{provider.name} is not configured on this server.")
    data = {"grant_type": "refresh_token", "refresh_token": refresh_token}
    if provider.key == "microsoft_365":
        data["scope"] = " ".join(provider.scopes)
    if provider.key == "hubspot":
        data["redirect_uri"] = provider.redirect_uri(settings)
    async with client(settings) as http:
        status, body = await _token_request(http, provider, creds, data)
    error = str(body.get("error") or body.get("status") or "")
    if error in ("invalid_grant", "BAD_REFRESH_TOKEN"):
        raise ProviderError(
            f"{provider.name} no longer accepts this connection. An admin needs to reconnect it.",
            reauthorize=True,
        )
    if status != 200 or "access_token" not in body:
        raise ProviderError(f"{provider.name} did not refresh the connection.")
    return Grant(
        access_token=str(body["access_token"]),
        # Intuit and HubSpot may rotate the refresh token; the new one must be kept.
        refresh_token=body.get("refresh_token"),
        expires_at=_expiry(body),
        scopes=_scopes(provider, body.get("scope")),
        account_id="",
        account_name="",
    )


async def revoke(provider: Provider, settings: Settings, *, token: str) -> bool:
    """Best effort: ask the provider to revoke the grant. Returns whether it confirmed."""
    if provider.revoke_url is None:
        return False
    creds = provider.credentials(settings)
    async with client(settings) as http:
        try:
            if provider.key == "slack":
                response = await http.post(
                    provider.revoke_url, headers={"Authorization": f"Bearer {token}"}
                )
                return bool(response.json().get("ok"))
            if provider.key == "hubspot":
                response = await http.delete(f"{provider.revoke_url}/{token}")
                return response.status_code in (200, 204)
            if provider.key == "quickbooks":
                if creds is None:
                    return False
                auth = base64.b64encode(f"{creds[0]}:{creds[1]}".encode()).decode()
                response = await http.post(
                    provider.revoke_url,
                    json={"token": token},
                    headers={"Authorization": f"Basic {auth}", "Accept": "application/json"},
                )
                return response.status_code == 200
            response = await http.post(provider.revoke_url, data={"token": token})
            return response.status_code == 200
        except (httpx2.HTTPError, ValueError):
            return False
