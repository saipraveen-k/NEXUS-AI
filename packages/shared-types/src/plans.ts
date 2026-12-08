import { z } from "zod";

/** Mirrors apps/api/app/schemas/plans.py. Counts come from the API's records, not estimates. */

export const planSchema = z.enum(["free", "team", "business"]);
export type Plan = z.infer<typeof planSchema>;

const planCountsSchema = z.object({
  members: z.number().int(),
  agents: z.number().int(),
  workflows: z.number().int(),
  documents: z.number().int(),
  monthly_tokens: z.number().int(),
});
export type PlanCounts = z.infer<typeof planCountsSchema>;

export const planUsageSchema = z.object({
  plan: planSchema,
  label: z.string(),
  limits: planCountsSchema,
  used: planCountsSchema,
  period_start: z.iso.datetime({ offset: true }),
  period_end: z.iso.datetime({ offset: true }),
  billing_connected: z.boolean(),
});
export type PlanUsage = z.infer<typeof planUsageSchema>;

export const PLAN_RESOURCE_LABELS: Record<keyof PlanCounts, string> = {
  members: "Members and pending invitations",
  agents: "Agents",
  workflows: "Workflows",
  documents: "Knowledge documents",
  monthly_tokens: "Model tokens this month",
};

/** Share of a limit used, clamped to 0-1 (a limit lowered below current use reads as full). */
export function usageShare(used: number, limit: number): number {
  if (limit <= 0) return 1;
  return Math.min(1, Math.max(0, used / limit));
}
