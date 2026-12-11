import { z } from "zod";

/** Mirrors apps/api/app/schemas/intelligence.py. Money arrives as decimal strings. */

const isoDate = z.iso.datetime({ offset: true });
const usd = z.string();

export const routingModeSchema = z.enum(["adaptive", "fixed"]);
export type RoutingMode = z.infer<typeof routingModeSchema>;

export const optimizationSchema = z.enum(["balanced", "quality", "cost", "speed"]);
export type Optimization = z.infer<typeof optimizationSchema>;

export const privacyPolicySchema = z.enum(["standard", "protect_sensitive", "no_free_tier"]);
export type PrivacyPolicy = z.infer<typeof privacyPolicySchema>;

export const routingTriggerSchema = z.enum(["initial", "escalation", "failover", "reroute"]);
export type RoutingTrigger = z.infer<typeof routingTriggerSchema>;

const billingTierSchema = z.enum(["free", "paid"]);

export const routingPolicySchema = z.object({
  id: z.uuid(),
  name: z.string(),
  version: z.number().int(),
  is_active: z.boolean(),
  routing_mode: routingModeSchema,
  optimization: optimizationSchema,
  /** null means no restriction. */
  enabled_providers: z.array(z.string()).nullable(),
  allowed_models: z.array(z.string()).nullable(),
  excluded_models: z.array(z.string()),
  monthly_budget_usd: usd.nullable(),
  max_task_cost_usd: usd.nullable(),
  max_attempt_cost_usd: usd.nullable(),
  provider_budgets_usd: z.record(z.string(), usd),
  escalation_enabled: z.boolean(),
  max_escalations: z.number().int(),
  failover_enabled: z.boolean(),
  min_quality_score: z.number().int(),
  privacy_policy: privacyPolicySchema,
  created_at: isoDate,
  updated_at: isoDate,
});
export type RoutingPolicy = z.infer<typeof routingPolicySchema>;

/** What an admin can set. Anything left out keeps its value. */
export type RoutingPolicyChanges = Partial<
  Omit<RoutingPolicy, "id" | "version" | "created_at" | "updated_at">
>;

/** What applies until an organization saves a policy. */
export const DEFAULT_ROUTING_POLICY = {
  routing_mode: "adaptive",
  optimization: "balanced",
  enabled_providers: null,
  allowed_models: null,
  excluded_models: [],
  monthly_budget_usd: null,
  max_task_cost_usd: null,
  max_attempt_cost_usd: null,
  provider_budgets_usd: {},
  escalation_enabled: true,
  max_escalations: 1,
  failover_enabled: true,
  min_quality_score: 0,
  privacy_policy: "protect_sensitive",
} as const satisfies RoutingPolicyChanges;

export const intelligenceStatusSchema = z.object({
  enabled: z.boolean(),
  policy: routingPolicySchema.nullable(),
  providers: z.array(
    z.object({
      id: z.string(),
      connected: z.boolean(),
      billing_tier: billingTierSchema,
      paused: z.boolean(),
    }),
  ),
  budget: z.object({
    period_start: isoDate,
    period_end: isoDate,
    spent_usd: usd,
    held_usd: usd,
    unknown_cost_calls: z.number().int(),
    limit_usd: usd.nullable(),
    by_provider: z.record(z.string(), usd),
  }),
  adaptive_agents: z.number().int(),
  fixed_agents: z.number().int(),
  max_escalations_limit: z.number().int(),
});
export type IntelligenceStatus = z.infer<typeof intelligenceStatusSchema>;

const priceSchema = z.object({
  effective_from: z.string(),
  input_usd_per_mtok: usd,
  output_usd_per_mtok: usd,
  source: z.string(),
});

export const registryModelSchema = z.object({
  id: z.string(),
  display_name: z.string(),
  provider: z.string(),
  available: z.boolean(),
  unavailable_reason: z.string().nullable(),
  quality: z.number().int(),
  latency: z.enum(["fast", "medium", "slow"]),
  context_window: z.number().int(),
  max_output_tokens: z.number().int(),
  function_calling: z.boolean(),
  structured_output: z.boolean(),
  vision: z.boolean(),
  web_search: z.boolean(),
  web_fetch: z.boolean(),
  billing_tier: billingTierSchema,
  price: priceSchema.nullable(),
  next_price: priceSchema.nullable(),
  deprecated: z.boolean(),
  verified_on: z.string(),
});
export type RegistryModel = z.infer<typeof registryModelSchema>;

export const routingDecisionSchema = z.object({
  id: z.uuid(),
  created_at: isoDate,
  task_id: z.uuid().nullable(),
  agent_name: z.string(),
  routing_mode: routingModeSchema,
  trigger: routingTriggerSchema,
  complexity_score: z.number(),
  complexity_class: z.string(),
  category: z.string(),
  selected_model_id: z.string().nullable(),
  selected_provider: z.string().nullable(),
  decision_reason: z.string(),
  estimated_cost_usd: usd.nullable(),
  attempts: z.number().int(),
  outcome: z.enum(["succeeded", "failed", "cancelled"]).nullable(),
});
export type RoutingDecision = z.infer<typeof routingDecisionSchema>;

export const routingDecisionPageSchema = z.object({
  items: z.array(routingDecisionSchema),
  next_before: isoDate.nullable(),
});

const candidateSchema = z.object({
  model_id: z.string(),
  display_name: z.string(),
  provider: z.string(),
  eligible: z.boolean(),
  reasons: z.array(z.string()),
  estimated_cost_usd: usd.nullable(),
  maximum_cost_usd: usd.nullable(),
  scores: z.record(z.string(), z.number()),
  total: z.number().nullable(),
});
export type RoutingCandidate = z.infer<typeof candidateSchema>;

const attemptSchema = z.object({
  id: z.uuid(),
  model_id: z.string(),
  provider: z.string(),
  attempt_number: z.number().int(),
  status: z.string(),
  input_tokens: z.number().int().nullable(),
  output_tokens: z.number().int().nullable(),
  estimated_cost_usd: usd.nullable(),
  cost_status: z.enum(["calculated", "free_tier", "unknown"]),
  latency_ms: z.number().int(),
  failure_code: z.string().nullable(),
  evaluation_score: z.number().int().nullable(),
  evaluation_reason: z.string().nullable(),
  escalation_reason: z.string().nullable(),
  started_at: isoDate,
  completed_at: isoDate,
});
export type ExecutionAttempt = z.infer<typeof attemptSchema>;

export const routingDecisionDetailSchema = routingDecisionSchema.extend({
  policy_version: z.number().int(),
  escalation_number: z.number().int(),
  analysis: z.record(z.string(), z.unknown()),
  candidates: z.array(candidateSchema),
  execution: z.array(attemptSchema),
  related: z.array(routingDecisionSchema),
});
export type RoutingDecisionDetail = z.infer<typeof routingDecisionDetailSchema>;

export const routingMetricsSchema = z.object({
  days: z.number().int(),
  since: isoDate,
  decisions: z.number().int(),
  adaptive_decisions: z.number().int(),
  rejected: z.number().int(),
  escalations: z.number().int(),
  failovers: z.number().int(),
  attempts: z.number().int(),
  succeeded: z.number().int(),
  known_cost_usd: usd,
  unknown_cost_calls: z.number().int(),
  models: z.array(
    z.object({
      model_id: z.string(),
      display_name: z.string(),
      provider: z.string(),
      attempts: z.number().int(),
      succeeded: z.number().int(),
      failed: z.number().int(),
      cancelled: z.number().int(),
      average_latency_ms: z.number().nullable(),
      evaluated: z.number().int(),
      evaluation_passed: z.number().int(),
      input_tokens: z.number().int(),
      output_tokens: z.number().int(),
      known_cost_usd: usd,
      unknown_cost_calls: z.number().int(),
    }),
  ),
  by_complexity: z.record(z.string(), z.record(z.string(), z.number().int())),
});
export type RoutingMetrics = z.infer<typeof routingMetricsSchema>;

export const routingPreviewSchema = z.object({
  selected_model_id: z.string().nullable(),
  selected_provider: z.string().nullable(),
  reason: z.string(),
  analysis: z.record(z.string(), z.unknown()),
  candidates: z.array(candidateSchema),
  policy_version: z.number().int(),
});
export type RoutingPreview = z.infer<typeof routingPreviewSchema>;

export const ROUTING_TRIGGER_LABELS: Record<RoutingTrigger, string> = {
  initial: "First choice",
  escalation: "Escalation",
  failover: "Failover",
  reroute: "Re-route",
};

export const OPTIMIZATION_LABELS: Record<Optimization, string> = {
  balanced: "Balanced",
  quality: "Best quality",
  cost: "Lowest cost",
  speed: "Fastest",
};

export const PRIVACY_POLICY_LABELS: Record<PrivacyPolicy, string> = {
  standard: "Allow free tiers",
  protect_sensitive: "No free tiers for sensitive tasks",
  no_free_tier: "Never use free tiers",
};
