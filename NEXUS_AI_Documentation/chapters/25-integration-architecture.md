# Integration Architecture

An agent platform is only as useful as the systems it can reach. NEXUS AI connects to email and calendars (Google Workspace, Microsoft 365), team chat (Slack), a CRM (HubSpot), accounting (QuickBooks Online) and any system that accepts webhooks. This chapter describes how connections are made and secured, what agents can do through each one, how imports work, and — honestly — which integrations have actually been exercised.

> **Internal evidence.** None of the OAuth providers has been connected in the local environment used for this book, because no OAuth client credentials are configured. Every OAuth integration is therefore classified **Implemented but not independently verified** and **Requires external credentials or configuration**. They are covered by integration tests with fake provider clients (21 tests across `test_connections.py`, `test_microsoft.py`, `test_imports.py` and `test_sync_schedules.py`, plus the inbound-trigger tests).

## The integration ecosystem

![Integration ecosystem: NEXUS AI's API and worker connect to Google Workspace (Gmail, Calendar), Microsoft 365 (Outlook mail and calendar), Slack, HubSpot and QuickBooks Online through OAuth, and to any HTTPS endpoint through signed webhooks; read tools run directly, write tools pass the approval gateway, and HubSpot and QuickBooks are imported by admins rather than used by agents. Source: `apps/api/app/integrations/`, `apps/api/app/tools/`.](../diagrams/svg/new-integration-ecosystem.svg "Integration ecosystem")

Table: Integrations and what they enable

| Integration | Connection | Agent tools (level) | Other uses | Requires |
| --- | --- | --- | --- | --- |
| Outbound webhooks | Admin-registered HTTPS endpoints, HMAC secret | `webhook.send` (2) | — | Nothing external |
| Google Workspace | OAuth 2.0 with PKCE | `gmail.search`, `gmail.read`, `calendar.list_events` (0); `gmail.send`, `calendar.create_event` (2) | Inbox workflow trigger | Google OAuth client |
| Microsoft 365 | OAuth 2.0 with PKCE, "common" tenant | `outlook.search_mail`, `outlook.read_mail`, `outlook.list_events` (0); `outlook.send_mail`, `outlook.create_event` (2) | Inbox workflow trigger | Microsoft Entra app |
| Slack | OAuth 2.0 | `slack.list_channels`, `slack.read_channel` (0); `slack.post_message` (2) | Slack workflow trigger | Slack app |
| HubSpot | OAuth 2.0, read-only scopes | None | Admin import of contacts and deals, on demand or scheduled | HubSpot app |
| QuickBooks Online | OAuth 2.0 | None | Admin import of payments, sales receipts and purchases | Intuit app and company id |
| WhatsApp Business | — | — | Listed as "planned" in the catalog | Not built |

## An honest catalog

`integrations/catalog.py` computes each integration's **status** from reality. Its header states the rule: an integration is only "available" when NEXUS AI can actually connect to it; if the server lacks the OAuth client settings, the status is `not_configured` with instructions; integrations that are not built are `planned`, whatever the configuration. A connection that failed shows `error` with the reason.

![The Integrations page: each integration with its status — connected, available, not configured (with what is needed), error or planned — and the actions to connect, disconnect, import and schedule imports. Captured from the local development build on 2026-12-08 (dark theme); OAuth integrations show "not configured" because no client credentials are set.](../assets/screenshots/25-3-integrations.png "Integrations page")

![The integration marketplace view: integrations grouped by category with their capabilities and the agent tools each one enables. Captured on 2026-12-08.](../assets/screenshots/25-3b-marketplace.png "Integration marketplace")

## Connecting with OAuth

![Connecting an integration with OAuth: an admin starts the connection; the API creates a single-use `state` bound to the admin and organization (10 minutes) and a PKCE verifier, and redirects to the provider; the provider redirects back with a code; the API checks the state, exchanges the code with the verifier, encrypts the tokens with MultiFernet and stores the connection; the action is audited. Source: `docs/architecture/flows.md` ("Connecting an integration (OAuth)"), rendered unchanged.](../diagrams/svg/repo-flows-connecting-an-integration-oauth.svg "Connecting an integration (OAuth)")

The flow (`integrations/oauth.py`, `routes/connections.py`) follows OAuth security best practice [E120]:

- only **admins** can connect or disconnect;
- the `state` parameter is random, single-use, bound to the admin and the organization, and expires after 10 minutes — preventing login CSRF and cross-organization mix-ups;
- **PKCE** [E122] is used for Google and Microsoft;
- redirects are not followed when exchanging codes;
- access and refresh tokens are **encrypted** with MultiFernet before storage, with key rotation supported by the `rotate-credentials` command;
- disconnecting asks the provider to **revoke** the tokens, then deletes them;
- every connect, disconnect and failure is audited (`integration.connected`, `integration.disconnected`).

Agents never see tokens. A tool handler receives a `ToolContext` and asks the integration layer for a client for the organization's connection; the token is decrypted in memory for the call.

## Acting through integrations

All **reads** are Level 0 and run immediately, in the tenant context, as the task's creator. All **sends** — email, calendar events, Slack messages, webhooks — are **Level 2** and always become approvals showing the exact payload (Chapter 11). When approved, they run **as the approver**, with the approval id as an idempotency key, using each provider's own mechanism to avoid duplicates:

Table: How each connector makes an approved action run once

| Connector | Idempotency mechanism |
| --- | --- |
| Gmail send | A deterministic `Message-ID` derived from the approval id |
| Google Calendar | Event id derived from the approval id (a repeat insert is rejected by Google) |
| Outlook send | Looks for an existing sent item or draft carrying the key before sending |
| Outlook event | Graph `transactionId` set to the key |
| Webhook | `Idempotency-Key` header, plus HMAC signature over timestamp and body |
| Slack | **None** — Slack's API has no idempotency key; a manual retry after an uncertain failure could post twice |

Mail bodies read by agents are capped at 15,000 characters per message (`MAX_BODY_CHARS`), and all mail, calendar and Slack content is returned to the model as untrusted data.

## Outbound webhooks

Webhooks let NEXUS AI notify any other system — a ticketing tool, Zapier, an internal service. Admins register endpoints (`webhook_endpoints`); each has a secret used to sign deliveries with **HMAC-SHA256 over the timestamp and body**, which receivers verify within a 300-second tolerance; secrets can be rotated, and a test delivery can be sent. Targets must be public addresses: the SSRF guard resolves the host and refuses private, loopback, link-local and cloud-metadata addresses (with the DNS-rebinding caveat noted in Chapter 24).

## Imports from HubSpot and QuickBooks

![HubSpot and QuickBooks imports: an admin runs an import or a schedule triggers it; the worker reads records from the provider (at most 2,000 per object type per run; QuickBooks at most 366 days); records are matched by external id; new records are added and empty fields filled, never overwriting existing values; QuickBooks transactions are added once to the append-only ledger; differences are counted and reported; each run is one transaction. Source: `docs/architecture/flows.md` ("HubSpot and QuickBooks imports"), rendered unchanged.](../diagrams/svg/repo-flows-hubspot-and-quickbooks-imports.svg "HubSpot and QuickBooks imports")

HubSpot and QuickBooks are not exposed to agents. They are **data sources** that admins import into NEXUS AI's own CRM and ledger, so that agents then work on NEXUS AI's exact, tenant-isolated records. The import rules (`services/imports.py`) are written to ensure that imported data is "never invented or silently changed":

- records are matched by the source system's id, so re-importing never duplicates;
- imports **add and fill, never overwrite**; differences are reported;
- money is parsed exactly into minor units; a deal with an amount but no known currency is imported without an amount and counted;
- the ledger stays append-only: a QuickBooks transaction is imported once; later changes in QuickBooks are reported, not re-applied;
- each run is a single transaction — all or nothing.

Imports can be **scheduled** every 6 to 168 hours (default 24; `integration_sync_schedules`), and the worker runs due schedules in small batches.

## Inbound triggers

Gmail, Outlook and Slack also act as workflow **triggers**, polled by the worker every 120 seconds by default (Chapter 12). Polling was chosen over push subscriptions because it needs no public URL and no provider-side webhook registration — a sensible choice for a self-hosted product used by small teams.

## Status

Table: Integration capabilities and their status

| Capability | Status |
| --- | --- |
| Outbound signed webhooks with SSRF guard | Implemented and verified (tests) |
| Google Workspace, Microsoft 365, Slack connections and tools | Implemented but not independently verified; requires external credentials |
| HubSpot and QuickBooks imports with schedules | Implemented but not independently verified; requires external credentials |
| Honest integration catalog | Implemented and verified (screenshots) |
| WhatsApp Business | Planned |
| Xero, bank feeds, Stripe, Shopify, social networks | Not implemented; proposed future enhancement |
| Model Context Protocol (MCP) server support | Proposed future enhancement (Chapter 41) |
