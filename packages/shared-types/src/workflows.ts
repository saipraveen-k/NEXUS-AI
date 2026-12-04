import { z } from "zod";

import { taskStatusSchema } from "./tasks";

/** Mirrors apps/api/app/schemas/workflows.py. */

const isoDateTime = z.iso.datetime({ offset: true });

export const MAX_WORKFLOW_STEPS = 10;
export const MIN_SCHEDULE_MINUTES = 15;
export const MAX_SCHEDULE_MINUTES = 7 * 24 * 60;

export const workflowStatusSchema = z.enum(["active", "paused"]);
export type WorkflowStatus = z.infer<typeof workflowStatusSchema>;

export const workflowTriggerSchema = z.enum(["manual", "schedule", "event", "inbox", "slack"]);
export type WorkflowTrigger = z.infer<typeof workflowTriggerSchema>;

/** Connections an inbox trigger can watch. */
export const INBOX_TRIGGER_PROVIDERS = ["google_workspace", "microsoft_365"] as const;
export const triggerProviderSchema = z.enum(["google_workspace", "microsoft_365", "slack"]);
export type TriggerProvider = z.infer<typeof triggerProviderSchema>;

/** What an inbox or Slack trigger watches. Mirrors TriggerConfig in the API. */
export const triggerConfigSchema = z.object({
  provider: triggerProviderSchema,
  channel_id: z
    .string()
    .trim()
    .regex(/^[CG][A-Z0-9]{2,20}$/, "Use the channel ID (like C0123ABCD), not its name.")
    .nullable()
    .default(null),
  match: z.string().trim().max(100, "At most 100 characters.").default(""),
});
export type TriggerConfig = z.infer<typeof triggerConfigSchema>;

export const workflowRunStatusSchema = z.enum(["running", "succeeded", "failed", "cancelled"]);
export type WorkflowRunStatus = z.infer<typeof workflowRunStatusSchema>;

export const conditionKindSchema = z.enum(["always", "previous_contains", "previous_not_contains"]);
export type ConditionKind = z.infer<typeof conditionKindSchema>;

export const stepConditionSchema = z
  .object({
    kind: conditionKindSchema,
    value: z.string().trim().max(200).nullable(),
  })
  .refine((c) => c.kind === "always" || (c.value ?? "").length > 0, {
    message: "Enter the text to look for.",
    path: ["value"],
  });
export type StepCondition = z.infer<typeof stepConditionSchema>;

export const workflowStepSchema = z.object({
  name: z.string().trim().min(1, "Name the step.").max(80),
  agent_id: z.uuid("Choose an agent."),
  instruction: z.string().trim().min(1, "Tell the agent what to do.").max(4000),
  condition: stepConditionSchema,
});
export type WorkflowStep = z.infer<typeof workflowStepSchema>;

const personSchema = z.object({ id: z.uuid(), full_name: z.string() });

export const workflowSchema = z.object({
  id: z.uuid(),
  name: z.string(),
  description: z.string(),
  status: workflowStatusSchema,
  trigger_type: workflowTriggerSchema,
  schedule_interval_minutes: z.number().int().nullable(),
  next_run_at: isoDateTime.nullable(),
  has_hook: z.boolean(),
  trigger_config: triggerConfigSchema.nullable().default(null),
  last_polled_at: isoDateTime.nullable().default(null),
  poll_error: z.string().nullable().default(null),
  steps: z.array(workflowStepSchema),
  version: z.number().int(),
  created_by: personSchema.nullable(),
  last_run_at: isoDateTime.nullable(),
  last_run_status: workflowRunStatusSchema.nullable(),
  created_at: isoDateTime,
  updated_at: isoDateTime,
  /** Present only in the response that created or rotated the webhook. */
  hook_url: z.string().nullable(),
});
export type Workflow = z.infer<typeof workflowSchema>;

export const workflowInputSchema = z
  .object({
    name: z.string().trim().min(1, "Name the workflow.").max(120),
    description: z.string().trim().max(500),
    trigger_type: workflowTriggerSchema,
    schedule_interval_minutes: z
      .number()
      .int()
      .min(MIN_SCHEDULE_MINUTES, `At least every ${MIN_SCHEDULE_MINUTES} minutes.`)
      .max(MAX_SCHEDULE_MINUTES, "At most every 7 days.")
      .nullable(),
    trigger_config: triggerConfigSchema.nullable().default(null),
    steps: z
      .array(workflowStepSchema)
      .min(1, "Add at least one step.")
      .max(MAX_WORKFLOW_STEPS, `At most ${MAX_WORKFLOW_STEPS} steps.`),
  })
  .refine((w) => w.trigger_type !== "schedule" || w.schedule_interval_minutes !== null, {
    message: "Choose how often it runs.",
    path: ["schedule_interval_minutes"],
  })
  .refine(
    (w) =>
      w.trigger_type !== "inbox" ||
      (w.trigger_config !== null &&
        (INBOX_TRIGGER_PROVIDERS as readonly string[]).includes(w.trigger_config.provider)),
    { message: "Choose the mailbox to watch.", path: ["trigger_config"] },
  )
  .refine(
    (w) =>
      w.trigger_type !== "slack" ||
      (w.trigger_config?.provider === "slack" && !!w.trigger_config.channel_id),
    { message: "Enter the Slack channel ID to watch.", path: ["trigger_config", "channel_id"] },
  );
export type WorkflowInput = z.infer<typeof workflowInputSchema>;
/** The form-side shape (before defaults are applied). */
export type WorkflowFormValues = z.input<typeof workflowInputSchema>;

export const workflowRunSchema = z.object({
  id: z.uuid(),
  workflow_id: z.uuid(),
  workflow_name: z.string(),
  workflow_version: z.number().int(),
  trigger: workflowTriggerSchema,
  status: workflowRunStatusSchema,
  current_step: z.number().int(),
  step_count: z.number().int(),
  run_as: personSchema.nullable(),
  result: z.string().nullable(),
  error_code: z.string().nullable(),
  error_message: z.string().nullable(),
  cancel_requested: z.boolean(),
  created_at: isoDateTime,
  finished_at: isoDateTime.nullable(),
});
export type WorkflowRun = z.infer<typeof workflowRunSchema>;

export const workflowRunStepStateSchema = z.union([
  z.enum(["pending", "skipped"]),
  taskStatusSchema,
]);
export type WorkflowRunStepState = z.infer<typeof workflowRunStepStateSchema>;

export const workflowRunStepSchema = z.object({
  index: z.number().int(),
  name: z.string(),
  agent_id: z.uuid(),
  condition: z.string(),
  state: workflowRunStepStateSchema,
  reason: z.string().nullable(),
  task_id: z.uuid().nullable(),
  result: z.string().nullable(),
  error_message: z.string().nullable(),
});
export type WorkflowRunStep = z.infer<typeof workflowRunStepSchema>;

export const workflowRunDetailSchema = workflowRunSchema.extend({
  trigger_payload: z.record(z.string(), z.unknown()).nullable(),
  steps: z.array(workflowRunStepSchema),
});
export type WorkflowRunDetail = z.infer<typeof workflowRunDetailSchema>;

/** "Every 2 hours", "Every day", ... for an interval in minutes. */
export function describeInterval(minutes: number): string {
  if (minutes % 1440 === 0) return minutes === 1440 ? "Every day" : `Every ${minutes / 1440} days`;
  if (minutes % 60 === 0) return minutes === 60 ? "Every hour" : `Every ${minutes / 60} hours`;
  return `Every ${minutes} minutes`;
}

/** One line describing what starts a workflow. */
export function describeTrigger(
  w: Pick<Workflow, "trigger_type" | "schedule_interval_minutes" | "trigger_config">,
): string {
  const match = w.trigger_config?.match ? ` containing “${w.trigger_config.match}”` : "";
  switch (w.trigger_type) {
    case "schedule":
      return w.schedule_interval_minutes
        ? describeInterval(w.schedule_interval_minutes)
        : "Schedule";
    case "event":
      return "Webhook";
    case "inbox":
      return `New ${w.trigger_config?.provider === "microsoft_365" ? "Outlook" : "Gmail"} email${match}`;
    case "slack":
      return `New Slack message in ${w.trigger_config?.channel_id ?? "a channel"}${match}`;
    default:
      return "Manual";
  }
}
