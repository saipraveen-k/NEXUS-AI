import { z } from "zod";

import { membershipRoleSchema } from "./auth";
import { organizationPolicySchema } from "./governance";
import { planSchema } from "./plans";

/** Mirrors apps/api/app/schemas/organizations.py and audit.py. */

export const organizationSchema = z.object({
  id: z.uuid(),
  name: z.string(),
  slug: z.string(),
  settings: organizationPolicySchema,
  plan: planSchema.default("free"),
  created_at: z.iso.datetime({ offset: true }),
  updated_at: z.iso.datetime({ offset: true }),
  role: membershipRoleSchema,
});
export type Organization = z.infer<typeof organizationSchema>;

export const organizationNameSchema = z
  .string()
  .trim()
  .min(2, "Use at least 2 characters.")
  .max(120, "Use at most 120 characters.");

export const createOrganizationSchema = z.object({ name: organizationNameSchema });
export type CreateOrganizationInput = z.infer<typeof createOrganizationSchema>;

export const memberSchema = z.object({
  user_id: z.uuid(),
  email: z.string(),
  full_name: z.string(),
  role: membershipRoleSchema,
  joined_at: z.iso.datetime({ offset: true }),
});
export type Member = z.infer<typeof memberSchema>;

export const auditLogEntrySchema = z.object({
  id: z.uuid(),
  action: z.string(),
  actor: z.object({ id: z.uuid(), email: z.string(), full_name: z.string() }).nullable(),
  resource_type: z.string().nullable(),
  resource_id: z.string().nullable(),
  metadata: z.record(z.string(), z.unknown()),
  ip_address: z.string().nullable(),
  request_id: z.string().nullable(),
  created_at: z.iso.datetime({ offset: true }),
});
export type AuditLogEntry = z.infer<typeof auditLogEntrySchema>;

export const auditLogPageSchema = z.object({
  items: z.array(auditLogEntrySchema),
  next_cursor: z.string().nullable(),
});
export type AuditLogPage = z.infer<typeof auditLogPageSchema>;
