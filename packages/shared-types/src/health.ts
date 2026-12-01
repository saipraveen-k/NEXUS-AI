import { z } from "zod";

/** Mirrors `app/schemas/health.py` in apps/api. Keep both in sync. */

export const livenessResponseSchema = z.object({
  status: z.literal("ok"),
  service: z.string(),
  version: z.string(),
  environment: z.string(),
  timestamp: z.iso.datetime({ offset: true }),
});
export type LivenessResponse = z.infer<typeof livenessResponseSchema>;

export const componentStatusSchema = z.enum(["ok", "error"]);
export type ComponentStatus = z.infer<typeof componentStatusSchema>;

export const componentHealthSchema = z.object({
  name: z.string(),
  status: componentStatusSchema,
  latency_ms: z.number().nonnegative().nullable(),
  detail: z.string().nullable(),
  version: z.string().nullable(),
});
export type ComponentHealth = z.infer<typeof componentHealthSchema>;

export const readinessResponseSchema = z.object({
  status: z.enum(["ready", "not_ready"]),
  checked_at: z.iso.datetime({ offset: true }),
  components: z.array(componentHealthSchema),
});
export type ReadinessResponse = z.infer<typeof readinessResponseSchema>;
