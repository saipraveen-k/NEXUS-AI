# Appendix G — Integration Catalog

This appendix lists every integration with its status in code, what agents can do through it, its approval rule and what it needs to run for real. Chapter 25 explains the OAuth flow, token encryption, imports and the webhook security model. None of the OAuth providers has been connected in this environment.

## Integrations

Table: Integrations

| Integration       | Status in code (`apps/api/app/integrations/catalog.py`, `oauth.py`) | What agents can do                                                                                                             | Approval           | Needs                        |
| ----------------- | ------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------ | ------------------ | ---------------------------- |
| Outbound webhooks | Built (no OAuth)                                                    | `webhook.send`: HMAC-signed POST with an idempotency key; only to public targets (SSRF guard)                                  | Level 2: always    | Nothing                      |
| Google Workspace  | Built; PKCE                                                         | `gmail.search`, `gmail.read`, `calendar.list_events` (L0); `gmail.send`, `calendar.create_event` (L2)                          | L2 tools always    | Google OAuth app             |
| Microsoft 365     | Built; PKCE; "common" tenant                                        | `outlook.search_mail`, `outlook.read_mail`, `outlook.list_events` (L0); `outlook.send_mail`, `outlook.create_event` (L2)       | L2 tools always    | Microsoft Entra app          |
| Slack             | Built                                                               | `slack.list_channels`, `slack.read_channel` (L0); `slack.post_message` (L2)                                                    | L2 tools always    | Slack app                    |
| HubSpot           | Built (read-only scopes)                                            | No agent tools. Admins import contacts and deals into the CRM (add and fill only, never overwrite), on demand or on a schedule | n/a (admin action) | HubSpot app                  |
| QuickBooks Online | Built                                                               | No agent tools. Admins import payments, sales receipts and purchases into the ledger                                           | n/a (admin action) | Intuit app + company id      |
| WhatsApp Business | Listed as "planned"                                                 | —                                                                                                                              | —                  | Not built                    |
| Xero, bank feeds  | Not listed in the catalog                                           | —                                                                                                                              | —                  | Not built (roadmap: planned) |

Tokens are encrypted with MultiFernet (`apps/api/app/core/crypto.py`). `CREDENTIALS_ENCRYPTION_KEY`
holds the current key; older keys stay available for rotation. Disconnecting asks the provider to
revoke the tokens. None of the OAuth providers has been connected in this environment.
