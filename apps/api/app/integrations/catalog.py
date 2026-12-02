"""Integration catalog with honest status.

An integration is only "available" when NEXUS AI can actually connect to it
with the server's current configuration. OAuth-based integrations need an
OAuth application registered with the provider; until its client credentials
are configured, the status says exactly that.
"""

from typing import Any

from app.core.config import Settings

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
        "description": "Gmail, Calendar and Drive.",
        "requires": ["GOOGLE_OAUTH_CLIENT_ID", "GOOGLE_OAUTH_CLIENT_SECRET"],
    },
    {
        "key": "microsoft_365",
        "name": "Microsoft 365",
        "category": "Productivity",
        "description": "Outlook mail, calendar and OneDrive.",
        "requires": ["MICROSOFT_OAUTH_CLIENT_ID", "MICROSOFT_OAUTH_CLIENT_SECRET"],
    },
    {
        "key": "slack",
        "name": "Slack",
        "category": "Communication",
        "description": "Read channels and post messages (with approval).",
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
        "description": "Sync contacts, companies and deals.",
        "requires": ["HUBSPOT_CLIENT_ID", "HUBSPOT_CLIENT_SECRET"],
    },
    {
        "key": "quickbooks",
        "name": "QuickBooks Online",
        "category": "Accounting",
        "description": "Import invoices, bills and transactions for finance intelligence.",
        "requires": ["QUICKBOOKS_CLIENT_ID", "QUICKBOOKS_CLIENT_SECRET"],
    },
]


def integration_status(
    item: dict[str, Any], settings: Settings, webhook_count: int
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
    missing = ", ".join(item["requires"])
    return {
        "status": "not_configured",
        "detail": f"Requires an OAuth app registered with the provider ({missing}).",
        "connected_count": 0,
    }
