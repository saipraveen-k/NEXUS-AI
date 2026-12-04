import { z } from "zod";

/** Mirrors apps/api/app/schemas/tasks.py. */

export const taskStatusSchema = z.enum(["queued", "running", "succeeded", "failed", "cancelled"]);
export type TaskStatus = z.infer<typeof taskStatusSchema>;

export const runStatusSchema = z.enum(["running", "succeeded", "failed", "cancelled"]);
export type RunStatus = z.infer<typeof runStatusSchema>;

export const TERMINAL_TASK_STATUSES: readonly TaskStatus[] = ["succeeded", "failed", "cancelled"];

const isoDate = z.iso.datetime({ offset: true });

export const taskSchema = z.object({
  id: z.uuid(),
  conversation_id: z.uuid(),
  follow_up_of_id: z.uuid().nullable(),
  title: z.string(),
  input: z.string(),
  status: taskStatusSchema,
  result: z.string().nullable(),
  error_code: z.string().nullable(),
  error_message: z.string().nullable(),
  agent_id: z.uuid().nullable(),
  agent_name: z.string().nullable(),
  created_by: z.object({ id: z.uuid(), full_name: z.string() }).nullable(),
  input_tokens: z.number().int(),
  output_tokens: z.number().int(),
  cancel_requested: z.boolean(),
  workflow_run_id: z.uuid().nullable().optional(),
  created_at: isoDate,
  started_at: isoDate.nullable(),
  finished_at: isoDate.nullable(),
});
export type Task = z.infer<typeof taskSchema>;

export const taskPageSchema = z.object({
  items: z.array(taskSchema),
  next_cursor: z.string().nullable(),
});
export type TaskPage = z.infer<typeof taskPageSchema>;

export const runSchema = z.object({
  id: z.uuid(),
  task_id: z.uuid(),
  parent_run_id: z.uuid().nullable(),
  agent_id: z.uuid().nullable(),
  agent_name: z.string(),
  agent_version: z.number().int(),
  depth: z.number().int(),
  status: runStatusSchema,
  model_id: z.string(),
  input: z.string(),
  output: z.string().nullable(),
  stop_reason: z.string().nullable(),
  steps: z.number().int(),
  input_tokens: z.number().int(),
  output_tokens: z.number().int(),
  cache_read_input_tokens: z.number().int(),
  cache_creation_input_tokens: z.number().int(),
  error_code: z.string().nullable(),
  error_message: z.string().nullable(),
  started_at: isoDate,
  finished_at: isoDate.nullable(),
});
export type Run = z.infer<typeof runSchema>;

export const taskDetailSchema = taskSchema.extend({ runs: z.array(runSchema) });
export type TaskDetail = z.infer<typeof taskDetailSchema>;

export const runEventSchema = z.object({
  seq: z.number().int(),
  run_id: z.uuid().nullable(),
  type: z.string(),
  message: z.string(),
  data: z.record(z.string(), z.unknown()),
  created_at: isoDate,
});
export type RunEvent = z.infer<typeof runEventSchema>;

export const conversationSchema = z.object({
  conversation_id: z.uuid(),
  title: z.string(),
  task_count: z.number().int(),
  last_status: taskStatusSchema,
  last_activity_at: isoDate,
});
export type Conversation = z.infer<typeof conversationSchema>;

export const createTaskSchema = z.object({
  input: z
    .string()
    .trim()
    .min(1, "Describe what you need.")
    .max(8_000, "Keep it under 8,000 characters."),
});
export type CreateTaskInput = z.infer<typeof createTaskSchema>;
