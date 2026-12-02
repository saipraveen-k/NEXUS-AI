"""Signed outbound webhooks.

Security:
* SSRF protection: the target host is resolved and every address must be public
  (no loopback, private, link-local, multicast, reserved or unspecified ranges),
  unless ALLOW_PRIVATE_WEBHOOK_TARGETS is enabled for local development.
  Redirects are never followed.
* Only https is accepted outside development.
* Every request is signed: ``X-Nexus-Signature: t=<unix>,v1=<hex hmac-sha256>``
  over ``"<t>.<raw body>"`` with the endpoint secret, so receivers can verify
  origin and reject replays.
* ``Idempotency-Key`` lets receivers de-duplicate retries of the same action.
"""

import asyncio
import hashlib
import hmac
import ipaddress
import json
import secrets
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

import httpx2

from app.core.config import Settings
from app.core.errors import AppError

USER_AGENT = "NEXUS-AI-Webhooks/1.0"
MAX_RESPONSE_PREVIEW = 500


class WebhookTargetError(AppError):
    status_code = 422
    code = "invalid_webhook_target"


class WebhookDeliveryError(Exception):
    pass


def generate_secret() -> str:
    return "whsec_" + secrets.token_urlsafe(32)


def sign(secret: str, timestamp: int, body: bytes) -> str:
    digest = hmac.new(secret.encode(), f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
    return f"t={timestamp},v1={digest}"


def verify(secret: str, header: str, body: bytes, *, tolerance_seconds: int = 300) -> bool:
    """Reference verifier for receivers (and tests)."""
    try:
        parts = dict(item.split("=", 1) for item in header.split(","))
        timestamp = int(parts["t"])
    except (ValueError, KeyError):
        return False
    if abs(time.time() - timestamp) > tolerance_seconds:
        return False
    return hmac.compare_digest(sign(secret, timestamp, body), header)


def validate_url_syntax(url: str, settings: Settings) -> str:
    parts = urlsplit(url.strip())
    allowed_schemes = (
        {"https"} if settings.environment not in ("development", "test") else {"https", "http"}
    )
    if parts.scheme not in allowed_schemes:
        raise WebhookTargetError("Webhook URLs must use https.")
    if not parts.hostname:
        raise WebhookTargetError("Webhook URL has no host.")
    if parts.username or parts.password:
        raise WebhookTargetError("Webhook URLs must not contain credentials.")
    return url.strip()


def _is_public(address: str) -> bool:
    ip = ipaddress.ip_address(address)
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


async def ensure_public_target(url: str, settings: Settings) -> None:
    """Reject URLs whose host resolves to a non-public address (SSRF)."""
    if settings.allow_private_webhook_targets:
        return
    parts = urlsplit(url)
    host = parts.hostname or ""
    port = parts.port or (443 if parts.scheme == "https" else 80)
    try:
        infos = await asyncio.get_running_loop().getaddrinfo(host, port)
    except OSError as exc:
        raise WebhookTargetError("The webhook host could not be resolved.") from exc
    addresses = {str(info[4][0]) for info in infos}
    if not addresses or not all(_is_public(a) for a in addresses):
        raise WebhookTargetError("Webhook targets must be public internet addresses.")


@dataclass(frozen=True, slots=True)
class DeliveryResult:
    status_code: int
    duration_ms: int
    response_preview: str


async def deliver(
    *,
    url: str,
    secret: str,
    payload: dict[str, Any],
    idempotency_key: str,
    settings: Settings,
    transport: httpx2.AsyncBaseTransport | None = None,
) -> DeliveryResult:
    validate_url_syntax(url, settings)
    await ensure_public_target(url, settings)
    body = json.dumps(payload, separators=(",", ":"), sort_keys=True, default=str).encode()
    timestamp = int(time.time())
    headers = {
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
        "X-Nexus-Signature": sign(secret, timestamp, body),
        "Idempotency-Key": idempotency_key,
    }
    started = time.perf_counter()
    try:
        async with httpx2.AsyncClient(
            timeout=settings.webhook_timeout_seconds, follow_redirects=False, transport=transport
        ) as client:
            response = await client.post(url, content=body, headers=headers)
    except httpx2.TimeoutException as exc:
        raise WebhookDeliveryError("The webhook receiver did not respond in time.") from exc
    except httpx2.HTTPError as exc:
        raise WebhookDeliveryError(
            f"Could not deliver the webhook ({type(exc).__name__})."
        ) from exc
    duration_ms = round((time.perf_counter() - started) * 1000)
    preview = response.text[:MAX_RESPONSE_PREVIEW]
    if response.status_code >= 300:
        raise WebhookDeliveryError(f"The receiver answered HTTP {response.status_code}.")
    return DeliveryResult(response.status_code, duration_ms, preview)
