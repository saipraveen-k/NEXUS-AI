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
  status: z.enum(["available", "connected", "not_configured", "planned"]),
  detail: z.string(),
  connected_count: z.number().int(),
});
export type Integration = z.infer<typeof integrationSchema>;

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
});
export type OrganizationPolicy = z.infer<typeof organizationPolicySchema>;
