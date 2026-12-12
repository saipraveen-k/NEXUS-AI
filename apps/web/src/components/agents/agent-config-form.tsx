"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import {
  ACTION_LEVEL_LABEL,
  type AgentConfigInput,
  type AgentDetail,
  agentConfigSchema,
  agentDetailSchema,
  type AiCatalog,
  type Effort,
} from "@nexus/shared-types";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, Info, Loader2 } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { agentKeys, useOrgHeaders } from "@/hooks/use-agents";
import { apiRequest } from "@/lib/api/client";
import { formatAiCost } from "@/lib/ai-cost";
import { cn } from "@/lib/utils";

const formSchema = agentConfigSchema.extend({
  change_note: z.string().trim().max(300, "Keep the note under 300 characters."),
});
type FormValues = z.infer<typeof formSchema>;

const EFFORT_HINT: Record<Effort, string> = {
  low: "Fastest and cheapest. Simple, well-defined tasks.",
  medium: "Balanced. A good default for routine work.",
  high: "More thorough reasoning for analysis and planning.",
  xhigh: "Deep reasoning for complex, multi-step work.",
  max: "Maximum depth. Highest cost and latency.",
};

const LIMIT_FIELDS: Array<{
  key: keyof AgentConfigInput["limits"];
  label: string;
  hint: string;
}> = [
  { key: "max_steps", label: "Max steps per run", hint: "Model turns, 1–50" },
  { key: "timeout_seconds", label: "Timeout (seconds)", hint: "10–900" },
  { key: "max_output_tokens", label: "Max output tokens", hint: "Per turn, 256–64,000" },
  { key: "token_budget", label: "Token budget per run", hint: "1,000–2,000,000" },
];

function toFormValues(agent: AgentDetail): FormValues {
  const { change_note: _note, ...config } = agent.config;
  return { ...agentConfigSchema.parse(config), change_note: "" };
}

export function AgentConfigForm({
  agent,
  catalog,
  readOnly,
}: {
  agent: AgentDetail;
  catalog: AiCatalog;
  readOnly: boolean;
}) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  const queryClient = useQueryClient();
  const [savedVersion, setSavedVersion] = useState<number | null>(null);

  const {
    register,
    handleSubmit,
    control,
    setValue,
    reset,
    formState: { errors, isDirty },
  } = useForm<FormValues>({
    resolver: zodResolver(formSchema),
    defaultValues: toFormValues(agent),
  });

  useEffect(() => reset(toFormValues(agent)), [agent, reset]);

  const [modelId, effort, tools, routingMode] = useWatch({
    control,
    name: ["model_id", "effort", "tools", "routing_mode"],
  });
  const model = catalog.models.find((m) => m.id === modelId);

  // Keep effort valid when the model changes.
  useEffect(() => {
    if (model && !model.efforts.includes(effort)) {
      setValue("effort", model.default_effort, { shouldDirty: true });
    }
  }, [model, effort, setValue]);

  const toolsByCategory = useMemo(() => {
    const groups = new Map<string, AiCatalog["tools"]>();
    for (const tool of catalog.tools) {
      groups.set(tool.category, [...(groups.get(tool.category) ?? []), tool]);
    }
    return [...groups];
  }, [catalog.tools]);

  const save = useMutation({
    mutationFn: ({ change_note, ...config }: FormValues) =>
      apiRequest(`/agents/${agent.id}/versions`, {
        method: "POST",
        body: { config, change_note: change_note || null },
        schema: agentDetailSchema,
        headers,
      }),
    onSuccess: async (updated) => {
      queryClient.setQueryData(agentKeys.detail(organization.id, agent.id), updated);
      reset(toFormValues(updated));
      setSavedVersion(updated.current_version);
      await Promise.all([
        queryClient.invalidateQueries({ queryKey: agentKeys.versions(organization.id, agent.id) }),
        queryClient.invalidateQueries({ queryKey: agentKeys.all(organization.id) }),
      ]);
    },
  });

  const toggleTool = (name: string) => {
    const next = tools.includes(name) ? tools.filter((t) => t !== name) : [...tools, name];
    setValue("tools", next.sort(), { shouldDirty: true });
  };

  return (
    <form
      onSubmit={handleSubmit((values) => {
        setSavedVersion(null);
        save.mutate(values);
      })}
      noValidate
      className="grid gap-4 lg:grid-cols-[1fr_20rem]"
    >
      <div className="space-y-4">
        {readOnly ? (
          <p className="flex items-center gap-2 rounded-md border border-border bg-bg-subtle px-3 py-2 text-xs text-fg-secondary">
            <Info className="size-3.5" aria-hidden /> Read-only. Admins and owners can change
            agents.
          </p>
        ) : null}

        <Card>
          <CardHeader className="flex-col items-start gap-0.5">
            <CardTitle>Instructions</CardTitle>
            <CardDescription>
              What this agent does and how. NEXUS AI&apos;s platform rules (untrusted content, no
              fabrication, approval for external actions) are always applied first and cannot be
              overridden here.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <Field id="instructions" label="Instructions" error={errors.instructions?.message}>
              <Textarea
                {...fieldControlProps("instructions", errors.instructions?.message)}
                rows={10}
                disabled={readOnly}
                className="font-mono text-[13px]"
                {...register("instructions")}
              />
            </Field>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-col items-start gap-0.5">
            <CardTitle>Tools</CardTitle>
            <CardDescription>
              Agents can only use tools on this allowlist. Read tools run automatically; internal
              and external actions will always go through the approval gateway.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {toolsByCategory.map(([category, categoryTools]) => (
              <fieldset key={category} className="space-y-2">
                <legend className="text-xs font-medium tracking-wide text-fg-muted uppercase">
                  {category}
                </legend>
                {categoryTools.map((tool) => {
                  const checked = tools.includes(tool.name);
                  return (
                    <label
                      key={tool.name}
                      className={cn(
                        "flex cursor-pointer items-start gap-3 rounded-md border p-3 transition-colors",
                        checked
                          ? "border-accent/50 bg-accent-subtle"
                          : "border-border hover:bg-surface-hover",
                        readOnly && "cursor-default",
                      )}
                    >
                      <input
                        type="checkbox"
                        className="mt-0.5 size-4 accent-[var(--accent)]"
                        checked={checked}
                        disabled={readOnly}
                        onChange={() => toggleTool(tool.name)}
                      />
                      <span className="min-w-0 flex-1">
                        <span className="flex flex-wrap items-center gap-2 text-[13px] font-medium text-fg">
                          {tool.title}
                          <Badge
                            tone={
                              tool.level === 0 ? "success" : tool.level === 1 ? "warning" : "danger"
                            }
                          >
                            Level {tool.level} · {ACTION_LEVEL_LABEL[tool.level]}
                          </Badge>
                          <code className="font-mono text-[11px] text-fg-muted">{tool.name}</code>
                        </span>
                        <span className="mt-0.5 block text-xs text-fg-muted">
                          {tool.description}
                        </span>
                      </span>
                    </label>
                  );
                })}
              </fieldset>
            ))}
            <p className="text-xs text-fg-muted">
              Tools execute during agent runs, which arrive with the agent runtime. Test runs below
              answer from instructions alone.
            </p>
          </CardContent>
        </Card>
      </div>

      <div className="space-y-4">
        <Card>
          <CardHeader>
            <CardTitle>Model</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <Field
              id="routing_mode"
              label="Model selection"
              hint={
                routingMode === "adaptive"
                  ? "NEXUS picks a model for each task, and may switch if one fails."
                  : "This agent always uses the model below."
              }
            >
              <Select
                {...fieldControlProps("routing_mode", undefined, true)}
                disabled={readOnly}
                {...register("routing_mode")}
              >
                <option value="adaptive">Adaptive</option>
                <option value="fixed">Fixed model</option>
              </Select>
            </Field>

            <Field
              id="model_id"
              label={routingMode === "adaptive" ? "Preferred model" : "Model"}
              error={errors.model_id?.message}
              hint={
                model
                  ? `${model.description} ${formatAiCost(model.input_usd_per_mtok)}/${formatAiCost(model.output_usd_per_mtok)} per million tokens.`
                  : undefined
              }
            >
              <Select
                {...fieldControlProps("model_id", errors.model_id?.message, true)}
                disabled={readOnly}
                {...register("model_id")}
              >
                {catalog.models.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.display_name}
                  </option>
                ))}
              </Select>
            </Field>

            <fieldset className="space-y-1.5">
              <legend className="text-[13px] font-medium text-fg">Reasoning effort</legend>
              <div
                role="radiogroup"
                aria-label="Reasoning effort"
                className="grid grid-cols-5 gap-1"
              >
                {(model?.efforts ?? []).map((level) => (
                  <button
                    key={level}
                    type="button"
                    role="radio"
                    aria-checked={effort === level}
                    disabled={readOnly}
                    onClick={() => setValue("effort", level, { shouldDirty: true })}
                    className={cn(
                      "h-8 rounded-md border text-xs font-medium capitalize transition-colors outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      effort === level
                        ? "border-accent bg-accent-subtle text-fg"
                        : "border-border text-fg-secondary hover:bg-surface-hover",
                    )}
                  >
                    {level}
                  </button>
                ))}
              </div>
              <p className="text-xs text-fg-muted">{EFFORT_HINT[effort]}</p>
            </fieldset>

            <div className="space-y-1">
              <p className="text-[13px] font-medium text-fg">Temperature</p>
              <p className="text-xs text-fg-muted">
                {model?.supports_temperature
                  ? "Supported by this model."
                  : `Not supported by ${model?.display_name ?? "this model"}. Use effort to tune behaviour.`}
              </p>
            </div>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex-col items-start gap-0.5">
            <CardTitle>Execution limits</CardTitle>
            <CardDescription>Hard ceilings enforced on every run.</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {LIMIT_FIELDS.map(({ key, label, hint }) => {
              const id = `limit-${key}`;
              const message = errors.limits?.[key]?.message;
              return (
                <Field key={key} id={id} label={label} error={message} hint={hint}>
                  <Input
                    {...fieldControlProps(id, message, true)}
                    type="number"
                    inputMode="numeric"
                    disabled={readOnly}
                    {...register(`limits.${key}`, { valueAsNumber: true })}
                  />
                </Field>
              );
            })}
          </CardContent>
        </Card>

        {!readOnly ? (
          <Card className="sticky top-20">
            <CardContent className="space-y-3 pt-4">
              {save.isError ? <FormAlert>{save.error.message}</FormAlert> : null}
              <Field
                id="change_note"
                label="Change note"
                error={errors.change_note?.message}
                hint="Optional. Shown in version history."
              >
                <Input
                  {...fieldControlProps("change_note", errors.change_note?.message, true)}
                  placeholder="e.g. Tighter instructions for reports"
                  {...register("change_note")}
                />
              </Field>
              <Button
                type="submit"
                variant="primary"
                className="w-full"
                disabled={!isDirty || save.isPending}
              >
                {save.isPending ? <Loader2 className="animate-spin" /> : null}
                Save as version {agent.current_version + 1}
              </Button>
              {savedVersion && !isDirty ? (
                <p role="status" className="flex items-center gap-1.5 text-xs text-success">
                  <Check className="size-3.5" aria-hidden /> Saved version {savedVersion}. Earlier
                  versions are kept unchanged.
                </p>
              ) : null}
            </CardContent>
          </Card>
        ) : null}
      </div>
    </form>
  );
}
