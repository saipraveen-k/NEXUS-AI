import { z } from "zod";

/**
 * Mirrors apps/api/app/schemas/operations.py. Every value is measured from recorded
 * tasks, approvals and workflow runs: durations are whole seconds, rates are basis points
 * (10000 = 100%), and null means there was nothing to measure.
 */

const isoDateTime = z.iso.datetime({ offset: true });
const isoDate = z.iso.date();
const seconds = z.number().int().nonnegative().nullable();
const bps = z.number().int().min(0).max(10_000).nullable();

export const errorCountSchema = z.object({ error_code: z.string(), count: z.number().int() });

export const taskHealthSchema = z.object({
  created: z.number().int(),
  succeeded: z.number().int(),
  failed: z.number().int(),
  cancelled: z.number().int(),
  queued: z.number().int(),
  running: z.number().int(),
  stalled: z.number().int(),
  oldest_queued_seconds: seconds,
  success_rate_bps: bps,
  median_wait_seconds: seconds,
  median_run_seconds: seconds,
  failures_by_error: z.array(errorCountSchema),
});
export type TaskHealth = z.infer<typeof taskHealthSchema>;

export const approvalHealthSchema = z.object({
  pending: z.number().int(),
  oldest_pending_seconds: seconds,
  expiring_within_24h: z.number().int(),
  decided: z.number().int(),
  median_decision_seconds: seconds,
  expired: z.number().int(),
  by_tool: z.array(
    z.object({
      tool_name: z.string(),
      pending: z.number().int(),
      decided: z.number().int(),
      median_decision_seconds: seconds,
    }),
  ),
});
export type ApprovalHealth = z.infer<typeof approvalHealthSchema>;

export const workflowHealthSchema = z.object({
  id: z.uuid(),
  name: z.string(),
  status: z.enum(["active", "paused"]),
  trigger_type: z.enum(["manual", "schedule", "event", "inbox", "slack"]),
  schedule_interval_minutes: z.number().int().nullable(),
  next_run_at: isoDateTime.nullable(),
  schedule_late: z.boolean(),
  runs: z.number().int(),
  succeeded: z.number().int(),
  failed: z.number().int(),
  cancelled: z.number().int(),
  running: z.number().int(),
  success_rate_bps: bps,
  median_duration_seconds: seconds,
  last_run_at: isoDateTime.nullable(),
  last_run_status: z.enum(["running", "succeeded", "failed", "cancelled"]).nullable(),
  top_error: errorCountSchema.nullable(),
});
export type WorkflowHealth = z.infer<typeof workflowHealthSchema>;

export const stepTimingSchema = z.object({
  workflow_id: z.uuid(),
  workflow_name: z.string(),
  step_index: z.number().int(),
  step_name: z.string(),
  tasks: z.number().int(),
  failed: z.number().int(),
  median_wait_seconds: seconds,
  median_run_seconds: seconds,
});
export type StepTiming = z.infer<typeof stepTimingSchema>;

export const backlogItemSchema = z.object({
  key: z.enum([
    "tasks_queued",
    "approvals_pending",
    "follow_ups_overdue",
    "deals_past_close_date",
    "invoices_overdue",
    "content_awaiting_review",
  ]),
  label: z.string(),
  count: z.number().int(),
  oldest: isoDate.nullable(),
  href: z.string().startsWith("/"),
});
export type BacklogItem = z.infer<typeof backlogItemSchema>;

export const findingSchema = z.object({
  severity: z.enum(["critical", "warning", "info"]),
  code: z.string(),
  title: z.string(),
  evidence: z.string(),
  href: z.string().startsWith("/").nullable(),
});
export type Finding = z.infer<typeof findingSchema>;

export const operationsOverviewSchema = z.object({
  days: z.number().int(),
  since: isoDateTime,
  generated_at: isoDateTime,
  today: isoDate,
  tasks: taskHealthSchema,
  approvals: approvalHealthSchema,
  workflows: z.array(workflowHealthSchema),
  steps: z.array(stepTimingSchema),
  backlog: z.array(backlogItemSchema),
  findings: z.array(findingSchema),
});
export type OperationsOverview = z.infer<typeof operationsOverviewSchema>;

/** A measured duration in plain words: "45s", "12 min", "3.5 h", "2.1 days"; null → "—". */
export function formatDuration(value: number | null): string {
  if (value === null) return "—";
  if (value < 90) return `${value}s`;
  if (value < 90 * 60) return `${Math.round(value / 60)} min`;
  if (value < 48 * 3600) return `${(value / 3600).toFixed(1)} h`;
  return `${(value / 86400).toFixed(1)} days`;
}

/** Basis points as an exact percentage ("66.66%"); null → "—". */
export function formatBps(value: number | null): string {
  if (value === null) return "—";
  return `${Math.trunc(value / 100)}.${String(value % 100).padStart(2, "0")}%`;
}
