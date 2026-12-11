import { z } from "zod";

import { routingModeSchema } from "./intelligence";

/** Mirrors apps/api/app/schemas/agents.py. */

export const AGENT_ICONS = [
  "bot",
  "sparkles",
  "search",
  "trending-up",
  "heart-handshake",
  "megaphone",
  "wallet",
  "gauge",
  "briefcase",
  "book-open",
  "shield-check",
] as const;
export type AgentIcon = (typeof AGENT_ICONS)[number];

export const agentTypeSchema = z.enum([
  "supervisor",
  "research",
  "sales",
  "customer_success",
  "marketing",
  "finance",
  "operations",
  "executive",
  "knowledge",
  "compliance",
  "custom",
]);
export type AgentType = z.infer<typeof agentTypeSchema>;

export const effortSchema = z.enum(["low", "medium", "high", "xhigh", "max"]);
export type Effort = z.infer<typeof effortSchema>;

export const agentStatusSchema = z.enum(["active", "disabled"]);
export type AgentStatus = z.infer<typeof agentStatusSchema>;

export const agentLimitsSchema = z.object({
  max_steps: z.number().int().min(1).max(50),
  timeout_seconds: z.number().int().min(10).max(900),
  max_output_tokens: z.number().int().min(256).max(64_000),
  token_budget: z.number().int().min(1_000).max(2_000_000),
});
export type AgentLimits = z.infer<typeof agentLimitsSchema>;

/** Form-side validation for a new version; the API re-validates against the model catalog. */
export const agentConfigSchema = z.object({
  instructions: z
    .string()
    .trim()
    .min(20, "Write at least 20 characters of instructions.")
    .max(20_000, "Instructions are limited to 20,000 characters."),
  model_id: z.string().min(1, "Choose a model."),
  effort: effortSchema,
  temperature: z.number().min(0).max(1).nullable(),
  tools: z.array(z.string()).max(30),
  limits: agentLimitsSchema,
  /** adaptive: the platform picks a model per task. fixed: always model_id. */
  routing_mode: routingModeSchema,
});
export type AgentConfigInput = z.infer<typeof agentConfigSchema>;

const isoDate = z.iso.datetime({ offset: true });

export const agentVersionSchema = z.object({
  version: z.number().int(),
  instructions: z.string(),
  model_provider: z.string(),
  model_id: z.string(),
  effort: effortSchema,
  temperature: z.number().nullable(),
  tools: z.array(z.string()),
  limits: agentLimitsSchema,
  routing_mode: routingModeSchema.default("fixed"),
  change_note: z.string().nullable(),
  created_at: isoDate,
  created_by_id: z.uuid().nullable(),
});
export type AgentVersion = z.infer<typeof agentVersionSchema>;

const agentBase = z.object({
  id: z.uuid(),
  name: z.string(),
  description: z.string(),
  icon: z.string(),
  agent_type: agentTypeSchema,
  status: agentStatusSchema,
  current_version: z.number().int(),
  created_at: isoDate,
  updated_at: isoDate,
});

export const agentSummarySchema = agentBase.extend({
  model_id: z.string(),
  effort: effortSchema,
  routing_mode: routingModeSchema.default("fixed"),
  tool_count: z.number().int(),
});
export type AgentSummary = z.infer<typeof agentSummarySchema>;

export const agentDetailSchema = agentBase.extend({ config: agentVersionSchema });
export type AgentDetail = z.infer<typeof agentDetailSchema>;

export const modelInfoSchema = z.object({
  id: z.string(),
  provider: z.string(),
  display_name: z.string(),
  description: z.string(),
  context_window: z.number().int(),
  max_output_tokens: z.number().int(),
  efforts: z.array(effortSchema),
  default_effort: effortSchema,
  supports_temperature: z.boolean(),
  input_usd_per_mtok: z.number(),
  output_usd_per_mtok: z.number(),
});
export type ModelInfo = z.infer<typeof modelInfoSchema>;

export const toolInfoSchema = z.object({
  name: z.string(),
  title: z.string(),
  description: z.string(),
  category: z.string(),
  level: z.number().int().min(0).max(2),
  kind: z.enum(["client", "server"]),
});
export type ToolInfo = z.infer<typeof toolInfoSchema>;

export const agentTemplateSchema = z.object({
  agent_type: agentTypeSchema,
  name: z.string(),
  description: z.string(),
  icon: z.string(),
  responsibilities: z.array(z.string()),
  instructions: z.string(),
  tools: z.array(z.string()),
  model_id: z.string(),
  effort: effortSchema,
  notes: z.array(z.string()),
});
export type AgentTemplate = z.infer<typeof agentTemplateSchema>;

export const providerStatusSchema = z.object({
  provider: z.string(),
  configured: z.boolean(),
  reachable: z.boolean().nullable(),
  detail: z.string(),
  checked_at: isoDate.nullable(),
});
export type ProviderStatus = z.infer<typeof providerStatusSchema>;

/** Display names for the AI providers the API supports. */
export const AI_PROVIDER_LABELS: Record<string, string> = {
  anthropic: "Claude by Anthropic",
  gemini: "Gemini by Google",
};

/** The environment variable that connects each provider (set on the API server and worker). */
export const AI_PROVIDER_KEYS: Record<string, string> = {
  anthropic: "ANTHROPIC_API_KEY",
  gemini: "GEMINI_API_KEY",
};

export const aiCatalogSchema = z.object({
  /** Summary across providers: configured when at least one is. */
  provider: providerStatusSchema,
  /** One entry per supported provider. */
  providers: z.array(providerStatusSchema).default([]),
  models: z.array(modelInfoSchema),
  tools: z.array(toolInfoSchema),
  templates: z.array(agentTemplateSchema),
});
export type AiCatalog = z.infer<typeof aiCatalogSchema>;

export const agentTestResultSchema = z.object({
  output: z.string(),
  stop_reason: z.string(),
  agent_version: z.number().int(),
  requested_model_id: z.string(),
  model_id: z.string(),
  fallback_used: z.boolean(),
  refusal_category: z.string().nullable(),
  usage: z.object({
    input_tokens: z.number().int(),
    output_tokens: z.number().int(),
    cache_read_input_tokens: z.number().int(),
    cache_creation_input_tokens: z.number().int(),
  }),
  estimated_cost_usd: z.number(),
  latency_ms: z.number().int(),
  warnings: z.array(z.string()),
});
export type AgentTestResult = z.infer<typeof agentTestResultSchema>;

export const ACTION_LEVEL_LABEL: Record<number, string> = {
  0: "Read",
  1: "Internal",
  2: "External",
};
