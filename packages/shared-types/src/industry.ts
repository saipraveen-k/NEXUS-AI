import { z } from "zod";

import { agentTypeSchema } from "./agents";

/** Mirrors apps/api/app/schemas/industry.py. */

export const industryPackSchema = z.object({
  key: z.string(),
  name: z.string(),
  description: z.string(),
  agents: z.array(z.object({ type: agentTypeSchema, name: z.string() })),
  workflows: z.array(
    z.object({ name: z.string(), description: z.string(), steps: z.number().int() }),
  ),
});
export type IndustryPack = z.infer<typeof industryPackSchema>;

export const packAppliedSchema = z.object({
  agents_created: z.array(z.string()),
  agents_reused: z.array(z.string()),
  workflows_created: z.array(z.string()),
  workflows_skipped: z.array(z.string()),
});
export type PackApplied = z.infer<typeof packAppliedSchema>;

/** One plain sentence describing what applying a pack did. */
export function describePackResult(result: PackApplied): string {
  const parts: string[] = [];
  const count = (n: number, noun: string) => `${n} ${noun}${n === 1 ? "" : "s"}`;
  if (result.agents_created.length)
    parts.push(`added ${count(result.agents_created.length, "agent")}`);
  if (result.workflows_created.length)
    parts.push(`added ${count(result.workflows_created.length, "workflow")}`);
  if (result.agents_reused.length)
    parts.push(`reused ${count(result.agents_reused.length, "existing agent")}`);
  if (result.workflows_skipped.length)
    parts.push(`kept ${count(result.workflows_skipped.length, "existing workflow")}`);
  if (parts.length === 0) return "Nothing to add.";
  const sentence = parts.join(", ");
  return `${sentence.charAt(0).toUpperCase()}${sentence.slice(1)}.`;
}
