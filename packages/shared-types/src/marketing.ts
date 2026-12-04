import { z } from "zod";

import { moneyTotalSchema } from "./crm";

/**
 * Mirrors apps/api/app/schemas/marketing.py. Approvals are bound to `content_hash`;
 * results are only what people recorded (null = nobody recorded that measure).
 */

const isoDateTime = z.iso.datetime({ offset: true });
const isoDate = z.iso.date();
const personSchema = z.object({ id: z.uuid(), full_name: z.string() });

export const campaignStatusSchema = z.enum(["planned", "active", "completed", "archived"]);
export type CampaignStatus = z.infer<typeof campaignStatusSchema>;

export const CAMPAIGN_STATUS_LABEL: Record<CampaignStatus, string> = {
  planned: "Planned",
  active: "Active",
  completed: "Completed",
  archived: "Archived",
};

export const contentStatusSchema = z.enum([
  "idea",
  "draft",
  "in_review",
  "approved",
  "scheduled",
  "published",
  "cancelled",
]);
export type ContentStatus = z.infer<typeof contentStatusSchema>;

export const CONTENT_STATUS_LABEL: Record<ContentStatus, string> = {
  idea: "Idea",
  draft: "Draft",
  in_review: "In review",
  approved: "Approved",
  scheduled: "Scheduled",
  published: "Published",
  cancelled: "Cancelled",
};

export const channelSchema = z.enum([
  "email",
  "blog",
  "linkedin",
  "x",
  "facebook",
  "instagram",
  "newsletter",
  "other",
]);
export type Channel = z.infer<typeof channelSchema>;

export const CHANNEL_LABEL: Record<Channel, string> = {
  email: "Email",
  blog: "Blog",
  linkedin: "LinkedIn",
  x: "X",
  facebook: "Facebook",
  instagram: "Instagram",
  newsletter: "Newsletter",
  other: "Other",
};

export const resultTotalsSchema = z.object({
  entries: z.number().int(),
  impressions: z.number().int().nullable(),
  clicks: z.number().int().nullable(),
  conversions: z.number().int().nullable(),
  click_through_bps: z.number().int().nullable(),
  spend: z.array(moneyTotalSchema),
});
export type ResultTotals = z.infer<typeof resultTotalsSchema>;

export const campaignSchema = z.object({
  id: z.uuid(),
  name: z.string(),
  objective: z.string(),
  status: campaignStatusSchema,
  start_on: isoDate.nullable(),
  end_on: isoDate.nullable(),
  budget_minor: z.number().int().nullable(),
  currency: z.string(),
  owner: personSchema.nullable(),
  content_counts: z.record(z.string(), z.number().int()),
  results: resultTotalsSchema,
  created_at: isoDateTime,
  updated_at: isoDateTime,
});
export type Campaign = z.infer<typeof campaignSchema>;

export const contentSchema = z.object({
  id: z.uuid(),
  campaign: z.object({ id: z.uuid(), name: z.string() }).nullable(),
  channel: channelSchema,
  title: z.string(),
  body: z.string(),
  status: contentStatusSchema,
  content_hash: z.string().regex(/^[0-9a-f]{64}$/),
  approved_by: personSchema.nullable(),
  approved_at: isoDateTime.nullable(),
  approval_outdated: z.boolean(),
  review_note: z.string().nullable(),
  scheduled_for: isoDateTime.nullable(),
  published_at: isoDateTime.nullable(),
  published_url: z.string().nullable(),
  agent_name: z.string().nullable(),
  created_by: personSchema.nullable(),
  created_at: isoDateTime,
  updated_at: isoDateTime,
});
export type Content = z.infer<typeof contentSchema>;

export const marketingResultSchema = z.object({
  id: z.uuid(),
  content_id: z.uuid(),
  period_start: isoDate,
  period_end: isoDate,
  impressions: z.number().int().nullable(),
  clicks: z.number().int().nullable(),
  conversions: z.number().int().nullable(),
  spend_minor: z.number().int().nullable(),
  currency: z.string(),
  source: z.string(),
  note: z.string(),
  created_by: personSchema.nullable(),
  created_at: isoDateTime,
});
export type MarketingResult = z.infer<typeof marketingResultSchema>;

export const contentDetailSchema = contentSchema.extend({
  results: z.array(marketingResultSchema),
  totals: resultTotalsSchema,
});
export type ContentDetail = z.infer<typeof contentDetailSchema>;

export const marketingOverviewSchema = z.object({
  campaigns_by_status: z.record(z.string(), z.number().int()),
  content_by_status: z.record(z.string(), z.number().int()),
  awaiting_review: z.number().int(),
  scheduled_next_7_days: z.number().int(),
  published_last_30_days: z.number().int(),
  results: resultTotalsSchema,
});
export type MarketingOverview = z.infer<typeof marketingOverviewSchema>;

/** Click-through rate from basis points, exact to two decimals ("3.70%"). */
export function formatClickThrough(bps: number | null): string {
  if (bps === null) return "—";
  return `${Math.trunc(bps / 100)}.${String(bps % 100).padStart(2, "0")}%`;
}

/** Parse a typed whole-number count ("12,500" → 12500); blank → null; invalid → undefined. */
export function parseCount(input: string): number | null | undefined {
  const cleaned = input.trim().replace(/[,\s]/g, "");
  if (cleaned === "") return null;
  if (!/^\d{1,15}$/.test(cleaned)) return undefined;
  const value = Number(cleaned);
  return Number.isSafeInteger(value) ? value : undefined;
}
