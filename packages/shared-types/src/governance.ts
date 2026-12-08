import { z } from "zod";

/** Mirrors apps/api/app/schemas/approvals.py and routes/integrations.py. */

const isoDate = z.iso.datetime({ offset: true });

export const approvalStatusSchema = z.enum([
  "pending",
  "approved",
  "rejected",
  "expired",
  "executing",
  "executed",
  "failed",
]);
export type ApprovalStatus = z.infer<typeof approvalStatusSchema>;

export const approvalSchema = z.object({
  id: z.uuid(),
  task_id: z.uuid().nullable(),
  run_id: z.uuid().nullable(),
  agent_id: z.uuid().nullable(),
  agent_name: z.string(),
  requested_by: z.string().nullable(),
  tool_name: z.string(),
  level: z.number().int(),
  risk: z.string(),
  title: z.string(),
  context: z.string().nullable(),
  payload: z.record(z.string(), z.unknown()),
  payload_hash: z.string().regex(/^[0-9a-f]{64}$/),
  status: approvalStatusSchema,
  expires_at: isoDate,
  decided_by: z.string().nullable(),
  decided_at: isoDate.nullable(),
  decision_note: z.string().nullable(),
  executed_at: isoDate.nullable(),
  execution_result: z.record(z.string(), z.unknown()).nullable(),
  execution_error: z.string().nullable(),
  created_at: isoDate,
});
export type Approval = z.infer<typeof approvalSchema>;

export const approvalCountsSchema = z.object({ pending: z.number().int() });

export const integrationSchema = z.object({
  key: z.string(),
  name: z.string(),
  category: z.string(),
  description: z.string(),
  status: z.enum(["available", "connected", "error", "not_configured", "planned"]),
  detail: z.string(),
  connected_count: z.number().int(),
  oauth: z.boolean().default(false),
  account_name: z.string().nullable().default(null),
  scopes: z.array(z.string()).default([]),
  connected_at: z.iso.datetime({ offset: true }).nullable().default(null),
});
export type Integration = z.infer<typeof integrationSchema>;

/** Hosts the browser may be sent to when connecting an integration. */
const AUTHORIZE_HOSTS = new Set([
  "accounts.google.com",
  "login.microsoftonline.com",
  "slack.com",
  "app.hubspot.com",
  "appcenter.intuit.com",
]);

export const connectStartSchema = z.object({
  authorize_url: z
    .url({ protocol: /^https$/ })
    .refine(
      (value) => AUTHORIZE_HOSTS.has(new URL(value).hostname),
      "Unexpected authorization host",
    ),
});

export const disconnectResultSchema = z.object({ revoked_by_provider: z.boolean() });

/** Result codes the API's OAuth callback puts in the Integrations page URL. */
export const CONNECT_ERROR_MESSAGE: Record<string, string> = {
  invalid_state:
    "The connection request expired or was started by someone else. Start it again from this page.",
  denied: "Permission wasn't granted, so nothing was connected.",
  signed_out: "You were signed out while connecting. Sign in and start again.",
  forbidden: "Only admins of this organization can connect integrations.",
  provider:
    "The provider didn't accept the connection. Try again, or check the OAuth app settings.",
};

const SCOPE_LABEL: Record<string, string> = {
  openid: "Sign-in identity",
  email: "Account email address",
  "https://www.googleapis.com/auth/gmail.readonly": "Read Gmail",
  "https://www.googleapis.com/auth/gmail.send": "Send Gmail (approval required)",
  "https://www.googleapis.com/auth/calendar.events": "Calendar events (creating needs approval)",
  offline_access: "Stay connected (refresh access)",
  "User.Read": "Account profile",
  "Mail.Read": "Read Outlook mail",
  "Mail.Send": "Send Outlook mail (approval required)",
  "Calendars.ReadWrite": "Outlook calendar (creating needs approval)",
  "channels:read": "List public channels",
  "channels:history": "Read public channels the app is in",
  "groups:read": "List private channels the app is in",
  "groups:history": "Read private channels the app is in",
  "chat:write": "Post messages (approval required)",
  oauth: "Basic HubSpot access",
  "crm.objects.contacts.read": "Read HubSpot contacts",
  "crm.objects.deals.read": "Read HubSpot deals",
  "com.intuit.quickbooks.accounting": "QuickBooks accounting data",
};

/** Plain-language name for a granted OAuth scope; unknown scopes are shown as-is. */
export function scopeLabel(scope: string): string {
  return SCOPE_LABEL[scope] ?? scope;
}

/** Integrations that import records (admin-started). */
export const IMPORT_PROVIDERS = ["hubspot", "quickbooks"] as const;

export const syncRunSchema = z.object({
  id: z.uuid(),
  provider: z.string(),
  status: z.enum(["succeeded", "failed"]),
  params: z.record(z.string(), z.unknown()),
  stats: z.record(z.string(), z.unknown()),
  error: z.string().nullable(),
  started_by: z.string().nullable(),
  started_at: z.iso.datetime({ offset: true }),
  finished_at: z.iso.datetime({ offset: true }),
  duration_seconds: z.number().int().nonnegative(),
});
export type SyncRun = z.infer<typeof syncRunSchema>;

/** A recurring import, run by the worker as the admin who saved it. */
export const syncScheduleSchema = z.object({
  provider: z.string(),
  enabled: z.boolean(),
  interval_hours: z.number().int(),
  lookback_days: z.number().int(),
  next_run_at: z.iso.datetime({ offset: true }),
  last_run_at: z.iso.datetime({ offset: true }).nullable(),
  last_error: z.string().nullable(),
  run_as: z.string().nullable(),
});
export type SyncSchedule = z.infer<typeof syncScheduleSchema>;

export const SYNC_INTERVALS: { hours: number; label: string }[] = [
  { hours: 6, label: "Every 6 hours" },
  { hours: 12, label: "Every 12 hours" },
  { hours: 24, label: "Daily" },
  { hours: 168, label: "Weekly" },
];

/** Counters an import reports, in display order, with plain-language labels. */
const SYNC_STAT_LABEL: [key: string, label: string][] = [
  ["contacts_created", "Contacts added"],
  ["contacts_linked", "Existing contacts linked by email"],
  ["contacts_filled", "Contacts with empty fields filled"],
  ["contacts_unchanged", "Contacts already up to date"],
  ["contacts_skipped", "Contacts skipped (no name or email, or email already linked)"],
  ["deals_created", "Deals added"],
  ["deals_unchanged", "Deals already imported"],
  ["deals_differ_in_hubspot", "Deals that changed in HubSpot (NEXUS values kept)"],
  ["deals_skipped_no_contact", "Deals skipped (no imported contact)"],
  ["deals_without_currency", "Deal amounts left empty (no currency)"],
  ["imported", "Transactions added"],
  ["already_imported", "Transactions already imported"],
  ["changed_in_quickbooks", "Transactions that changed in QuickBooks (ledger kept)"],
  ["skipped_refunds", "Refunds and credits skipped"],
  ["skipped_zero", "Zero-amount transactions skipped"],
  ["skipped_invalid", "Unreadable transactions skipped"],
  ["skipped_future", "Future-dated transactions skipped"],
];

/** The non-zero counters of an import run, labelled. */
export function syncStatLines(stats: Record<string, unknown>): { label: string; value: number }[] {
  return SYNC_STAT_LABEL.flatMap(([key, label]) => {
    const value = stats[key];
    return typeof value === "number" && value > 0 ? [{ label, value }] : [];
  });
}

export const webhookSchema = z.object({
  id: z.uuid(),
  name: z.string(),
  description: z.string(),
  url: z.string(),
  status: z.enum(["active", "disabled"]),
  last_delivery_at: isoDate.nullable(),
  last_delivery_status: z.number().int().nullable(),
  created_at: isoDate,
});
export type Webhook = z.infer<typeof webhookSchema>;

export const webhookCreatedSchema = webhookSchema.extend({ secret: z.string() });
export type WebhookCreated = z.infer<typeof webhookCreatedSchema>;

export const deliveryResultSchema = z.object({
  delivered: z.boolean(),
  status_code: z.number().int().nullable(),
  duration_ms: z.number().int().nullable(),
  error: z.string().nullable(),
});

export const draftSchema = z.object({
  id: z.uuid(),
  kind: z.string(),
  title: z.string(),
  body: z.string(),
  status: z.enum(["draft", "archived"]),
  task_id: z.uuid().nullable(),
  agent_name: z.string().nullable(),
  created_at: isoDate,
  updated_at: isoDate,
});
export type Draft = z.infer<typeof draftSchema>;

export const organizationPolicySchema = z.object({
  auto_execute_level_1: z.boolean(),
  approval_ttl_hours: z.number().int().min(1).max(168),
  require_two_factor: z.boolean().default(false),
});
export type OrganizationPolicy = z.infer<typeof organizationPolicySchema>;
