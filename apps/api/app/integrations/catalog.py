"""Integration catalog with honest status.

An integration is only "available" when NEXUS AI can actually connect to it
with the server's current configuration. OAuth-based integrations need an
OAuth application registered with the provider; until its client credentials
are configured, the status says exactly that and how to set it up. Integrations
that are not built yet are "planned", whatever the configuration.
"""

from typing import TYPE_CHECKING, Any

from app.core.config import Settings
from app.integrations.oauth import PROVIDERS

if TYPE_CHECKING:
    from app.models.integration import IntegrationConnection

INTEGRATIONS: list[dict[str, Any]] = [
    {
        "key": "webhooks",
        "name": "Outbound webhooks",
        "category": "Automation",
        "description": "Send signed messages to Slack, Zapier, Make or your own systems. Every "
        "agent-initiated send requires approval.",
        "requires": [],
    },
    {
        "key": "google_workspace",
        "name": "Google Workspace",
        "category": "Productivity",
        "description": "Read and search Gmail, read the calendar; sending email and creating "
        "events always need approval.",
        "requires": ["GOOGLE_OAUTH_CLIENT_ID", "GOOGLE_OAUTH_CLIENT_SECRET"],
    },
    {
        "key": "microsoft_365",
        "name": "Microsoft 365",
        "category": "Productivity",
        "description": "Read and search Outlook mail, read the calendar; sending email and "
        "creating events always need approval.",
        "requires": ["MICROSOFT_OAUTH_CLIENT_ID", "MICROSOFT_OAUTH_CLIENT_SECRET"],
    },
    {
        "key": "slack",
        "name": "Slack",
        "category": "Communication",
        "description": "List and read channels; every message an agent posts needs approval.",
        "requires": ["SLACK_CLIENT_ID", "SLACK_CLIENT_SECRET"],
    },
    {
        "key": "whatsapp_business",
        "name": "WhatsApp Business",
        "category": "Communication",
        "description": "Customer conversations through the WhatsApp Business Platform.",
        "requires": ["WHATSAPP_APP_ID", "WHATSAPP_APP_SECRET"],
    },
    {
        "key": "hubspot",
        "name": "HubSpot CRM",
        "category": "CRM",
        "description": "Import contacts and deals into the CRM. Import adds records and fills "
        "empty fields; it never overwrites what is already in NEXUS.",
        "requires": ["HUBSPOT_CLIENT_ID", "HUBSPOT_CLIENT_SECRET"],
    },
    {
        "key": "quickbooks",
        "name": "QuickBooks Online",
        "category": "Accounting",
        "description": "Import customer payments, sales receipts and expenses into the "
        "Finance ledger, once each.",
        "requires": ["QUICKBOOKS_CLIENT_ID", "QUICKBOOKS_CLIENT_SECRET"],
    },
]


def integration_status(
    item: dict[str, Any],
    settings: Settings,
    webhook_count: int,
    connection: "IntegrationConnection | None" = None,
) -> dict[str, Any]:
    if item["key"] == "webhooks":
        if settings.credentials_encryption_key is None:
            return {
                "status": "not_configured",
                "detail": (
                    "Set CREDENTIALS_ENCRYPTION_KEY on the API server to store webhook secrets."
                ),
                "connected_count": 0,
            }
        return {
            "status": "connected" if webhook_count else "available",
            "detail": f"{webhook_count} active endpoint(s)."
            if webhook_count
            else "Ready to add endpoints.",
            "connected_count": webhook_count,
        }
    provider = PROVIDERS.get(item["key"])
    if provider is None:
        return {
            "status": "planned",
            "detail": "Not built yet. It will appear here when NEXUS AI can actually connect.",
            "connected_count": 0,
        }
    if connection is not None and connection.status == "error":
        return {
            "status": "error",
            "detail": f"Connected as {connection.account_name}, but {provider.name} rejected "
            "the stored access. An admin needs to reconnect.",
            "connected_count": 0,
        }
    if connection is not None:
        return {
            "status": "connected",
            "detail": f"Connected as {connection.account_name}.",
            "connected_count": 1,
        }
    if provider.credentials(settings) is None:
        return {
            "status": "not_configured",
            "detail": (
                f"Register an OAuth app with {provider.name}, add the redirect URI "
                f"{provider.redirect_uri(settings)}, then set {provider.client_id_env} and "
                f"{provider.client_secret_env} on the API server."
            ),
            "connected_count": 0,
        }
    if settings.credentials_encryption_key is None:
        return {
            "status": "not_configured",
            "detail": "Set CREDENTIALS_ENCRYPTION_KEY on the API server to store access tokens.",
            "connected_count": 0,
        }
    return {"status": "available", "detail": "Ready to connect.", "connected_count": 0}
