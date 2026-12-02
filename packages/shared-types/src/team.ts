import { z } from "zod";

import { membershipRoleSchema } from "./auth";

/** Mirrors apps/api/app/schemas/team.py and app/services/insights.py. */

const isoDateTime = z.iso.datetime({ offset: true });

export const invitationStatusSchema = z.enum(["pending", "accepted", "revoked", "expired"]);
export type InvitationStatus = z.infer<typeof invitationStatusSchema>;

export const invitationSchema = z.object({
  id: z.uuid(),
  email: z.string(),
  role: membershipRoleSchema,
  status: invitationStatusSchema,
  invited_by: z.string().nullable(),
  expires_at: isoDateTime,
  created_at: isoDateTime,
});
export type Invitation = z.infer<typeof invitationSchema>;

export const invitationCreatedSchema = invitationSchema.extend({ invite_url: z.string() });
export type InvitationCreated = z.infer<typeof invitationCreatedSchema>;

/** Roles that can be granted by invitation (ownership is granted by promotion only). */
export const invitableRoleSchema = z.enum(["admin", "member", "viewer"]);

export const createInvitationSchema = z.object({
  email: z.email("Enter a valid email address.").trim().toLowerCase(),
  role: invitableRoleSchema,
});
export type CreateInvitationInput = z.infer<typeof createInvitationSchema>;

export const invitationPreviewSchema = z.object({
  organization_name: z.string(),
  role: membershipRoleSchema,
  email: z.string(),
  email_matches: z.boolean(),
  expires_at: isoDateTime,
});
export type InvitationPreview = z.infer<typeof invitationPreviewSchema>;

export const invitationAcceptedSchema = z.object({ organization_id: z.uuid() });

export const agentPerformanceSchema = z.object({
  agent_name: z.string(),
  runs: z.number().int(),
  succeeded: z.number().int(),
  failed: z.number().int(),
  avg_duration_seconds: z.number().nullable(),
  avg_steps: z.number().nullable(),
  input_tokens: z.number().int(),
  output_tokens: z.number().int(),
});
export type AgentPerformance = z.infer<typeof agentPerformanceSchema>;

export const activityStatsSchema = z.object({
  days: z.number().int(),
  runs: z.number().int(),
  succeeded: z.number().int(),
  failed: z.number().int(),
  cancelled: z.number().int(),
  running: z.number().int(),
  success_rate: z.number().nullable(),
  avg_duration_seconds: z.number().nullable(),
  input_tokens: z.number().int(),
  output_tokens: z.number().int(),
  by_agent: z.array(agentPerformanceSchema),
});
export type ActivityStats = z.infer<typeof activityStatsSchema>;

export const usageBucketSchema = z.object({
  key: z.string(),
  input_tokens: z.number().int(),
  output_tokens: z.number().int(),
  cache_read_input_tokens: z.number().int(),
  cache_creation_input_tokens: z.number().int(),
  estimated_cost_usd: z.number(),
});
export type UsageBucket = z.infer<typeof usageBucketSchema>;

export const usageDaySchema = z.object({
  date: z.iso.date(),
  input_tokens: z.number().int(),
  output_tokens: z.number().int(),
  estimated_cost_usd: z.number(),
});
export type UsageDay = z.infer<typeof usageDaySchema>;

export const usageSummarySchema = z.object({
  days: z.number().int(),
  since: isoDateTime,
  input_tokens: z.number().int(),
  output_tokens: z.number().int(),
  cache_read_input_tokens: z.number().int(),
  cache_creation_input_tokens: z.number().int(),
  estimated_cost_usd: z.number(),
  by_day: z.array(usageDaySchema),
  by_model: z.array(usageBucketSchema),
  by_source: z.array(usageBucketSchema),
});
export type UsageSummary = z.infer<typeof usageSummarySchema>;
