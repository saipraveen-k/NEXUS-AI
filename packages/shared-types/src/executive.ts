import { z } from "zod";

import { moneyTotalSchema, pipelineSummarySchema, referralSummarySchema } from "./crm";
import { financeSummarySchema, receivablesSchema } from "./finance";
import { marketingOverviewSchema } from "./marketing";

/**
 * Mirrors apps/api/app/schemas/executive.py. The overview holds exact figures computed by the
 * API; `scopes` says which period each section covers. A report's `narrative` is AI-written
 * and is never a source of figures.
 */

const isoDateTime = z.iso.datetime({ offset: true });
const isoDate = z.iso.date();
const personSchema = z.object({ id: z.uuid(), full_name: z.string() });

export const riskSchema = z.object({
  severity: z.enum(["critical", "warning"]),
  area: z.enum(["finance", "sales", "marketing", "operations"]),
  code: z.string(),
  title: z.string(),
  evidence: z.string(),
  href: z.string().startsWith("/").nullable(),
});
export type Risk = z.infer<typeof riskSchema>;

export const executiveOverviewSchema = z.object({
  start: isoDate,
  end: isoDate,
  today: isoDate,
  generated_at: isoDateTime,
  scopes: z.record(z.string(), z.string()),
  finance: financeSummarySchema.shape.currencies,
  receivables: receivablesSchema,
  pipeline: pipelineSummarySchema,
  won: z.object({
    count: z.number().int(),
    unpriced: z.number().int(),
    totals: z.array(moneyTotalSchema),
  }),
  referrals: referralSummarySchema,
  customers: z.object({
    new_contacts: z.number().int(),
    new_customers: z.number().int(),
    customers_now: z.number().int(),
  }),
  marketing: marketingOverviewSchema,
  operations: z.object({
    days: z.number().int(),
    tasks_succeeded: z.number().int(),
    tasks_failed: z.number().int(),
    success_rate_bps: z.number().int().nullable(),
    approvals_pending: z.number().int(),
    workflows_failing: z.number().int(),
    critical_findings: z.number().int(),
    warning_findings: z.number().int(),
  }),
  risks: z.array(riskSchema),
});
export type ExecutiveOverview = z.infer<typeof executiveOverviewSchema>;

export const reportStatusSchema = z.enum([
  "queued",
  "running",
  "succeeded",
  "failed",
  "cancelled",
  "unavailable",
]);
export type ReportStatus = z.infer<typeof reportStatusSchema>;

export const executiveReportSchema = z.object({
  id: z.uuid(),
  period_start: isoDate,
  period_end: isoDate,
  facts_hash: z.string().regex(/^[0-9a-f]{64}$/),
  facts_intact: z.boolean(),
  task_id: z.uuid().nullable(),
  agent_name: z.string().nullable(),
  status: reportStatusSchema,
  narrative: z.string().nullable(),
  error_message: z.string().nullable(),
  unverified_numbers: z.array(z.string()),
  requested_by: personSchema.nullable(),
  created_at: isoDateTime,
});
export type ExecutiveReport = z.infer<typeof executiveReportSchema>;

export const executiveReportDetailSchema = executiveReportSchema.extend({
  facts: executiveOverviewSchema,
  fact_sheet: z.string(),
});
export type ExecutiveReportDetail = z.infer<typeof executiveReportDetailSchema>;

export const reportCreateSchema = z.object({
  start: isoDate.optional(),
  end: isoDate.optional(),
  agent_id: z.uuid().optional(),
});
export type ReportCreate = z.infer<typeof reportCreateSchema>;

/** True while the agent may still write (or rewrite) the briefing. */
export function reportInProgress(status: ReportStatus): boolean {
  return status === "queued" || status === "running";
}

/** Win rate (0..1) as a percentage with two decimals, truncated; null → "—". */
export function formatWinRate(rate: number | null): string {
  if (rate === null) return "—";
  const bps = Math.trunc(Math.round(rate * 1_000_000) / 100);
  return `${Math.trunc(bps / 100)}.${String(bps % 100).padStart(2, "0")}%`;
}
