"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import {
  type AgentSummary,
  describeInterval,
  MAX_WORKFLOW_STEPS,
  type Workflow,
  type WorkflowFormValues,
  type WorkflowInput,
  workflowInputSchema,
} from "@nexus/shared-types";
import { ArrowDown, ArrowUp, Loader2, Plus, Trash2 } from "lucide-react";
import { useEffect } from "react";
import { useFieldArray, useForm, useWatch } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Textarea } from "@/components/ui/textarea";
import { useSaveWorkflow } from "@/hooks/use-workflows";

export const INTERVAL_OPTIONS = [15, 30, 60, 180, 360, 720, 1440, 10080] as const;

const emptyToNull = (value: unknown) => (value === "" || value === undefined ? null : value);

function defaults(workflow: Workflow | null, agents: AgentSummary[]): WorkflowFormValues {
  if (workflow) {
    return {
      name: workflow.name,
      description: workflow.description,
      trigger_type: workflow.trigger_type,
      schedule_interval_minutes: workflow.schedule_interval_minutes,
      trigger_config: workflow.trigger_config,
      steps: workflow.steps.map((s) => ({
        ...s,
        condition: { kind: s.condition.kind, value: s.condition.value ?? null },
      })),
    };
  }
  return {
    name: "",
    description: "",
    trigger_type: "manual",
    schedule_interval_minutes: null,
    trigger_config: null,
    steps: [newStep(agents)],
  };
}

function newStep(agents: AgentSummary[]): WorkflowInput["steps"][number] {
  return {
    name: "",
    agent_id: agents[0]?.id ?? "",
    instruction: "",
    condition: { kind: "always", value: null },
  };
}

/** Create or edit a workflow. Admin only (the API enforces it too). */
export function WorkflowEditor({
  workflow,
  agents,
  onSaved,
}: {
  workflow: Workflow | null;
  agents: AgentSummary[];
  onSaved: (saved: Workflow) => void;
}) {
  const save = useSaveWorkflow(workflow?.id ?? null);
  const form = useForm<WorkflowFormValues, unknown, WorkflowInput>({
    resolver: zodResolver(workflowInputSchema),
    defaultValues: defaults(workflow, agents),
  });
  const steps = useFieldArray({ control: form.control, name: "steps" });
  const { errors } = form.formState;
  const trigger = useWatch({ control: form.control, name: "trigger_type" });
  const watchedSteps = useWatch({ control: form.control, name: "steps" });
  const activeAgents = agents.filter((a) => a.status === "active");
  const config = useWatch({ control: form.control, name: "trigger_config" });

  // Keep trigger_config in step with the trigger: inbox and Slack triggers need one, others none.
  useEffect(() => {
    const current = form.getValues("trigger_config");
    if (trigger === "inbox" && (!current || current.provider === "slack")) {
      form.setValue("trigger_config", {
        provider: "google_workspace",
        channel_id: null,
        match: current?.match ?? "",
      });
    } else if (trigger === "slack" && current?.provider !== "slack") {
      form.setValue("trigger_config", {
        provider: "slack",
        channel_id: null,
        match: current?.match ?? "",
      });
    } else if (trigger !== "inbox" && trigger !== "slack" && current) {
      form.setValue("trigger_config", null);
    }
  }, [trigger, form]);
  const configErrors = errors.trigger_config;

  const onSubmit = form.handleSubmit((values) =>
    save.mutate(
      {
        ...values,
        // The first step has no previous output to test, so it always runs.
        steps: values.steps.map((step, index) =>
          index === 0 ? { ...step, condition: { kind: "always", value: null } } : step,
        ),
        schedule_interval_minutes:
          values.trigger_type === "schedule" ? values.schedule_interval_minutes : null,
        trigger_config:
          values.trigger_type === "inbox" || values.trigger_type === "slack"
            ? values.trigger_config
            : null,
      },
      { onSuccess: onSaved },
    ),
  );

  return (
    <form onSubmit={(event) => void onSubmit(event)} className="flex max-h-[80vh] flex-col">
      <div className="space-y-1 border-b border-border px-5 py-4">
        <DialogTitle className="text-[15px] font-semibold text-fg">
          {workflow ? `Edit ${workflow.name}` : "New workflow"}
        </DialogTitle>
        <DialogDescription className="text-[13px] text-fg-secondary">
          Steps run in order, each as a task for its agent. Level 2 actions still wait for approval.
        </DialogDescription>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
        <Field id="wf-name" label="Name" error={errors.name?.message}>
          <Input
            {...form.register("name")}
            {...fieldControlProps("wf-name", errors.name?.message)}
            placeholder="Morning pipeline review"
          />
        </Field>
        <Field id="wf-description" label="Description (optional)">
          <Input {...form.register("description")} id="wf-description" />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field
            id="wf-trigger"
            label="Trigger"
            hint={
              trigger === "event"
                ? "You get a secret webhook URL after saving."
                : trigger === "schedule"
                  ? "Runs as you. Missed runs are not replayed."
                  : trigger === "inbox" || trigger === "slack"
                    ? "Checked every few minutes, as you. Only messages that arrive after saving count."
                    : "Runs when someone presses Run."
            }
          >
            <Select id="wf-trigger" {...form.register("trigger_type")}>
              <option value="manual">Manual</option>
              <option value="schedule">Schedule</option>
              <option value="event">Webhook event</option>
              <option value="inbox">New email</option>
              <option value="slack">New Slack message</option>
            </Select>
          </Field>
          {trigger === "inbox" && config ? (
            <Field id="wf-mailbox" label="Mailbox" hint="The connection on the Integrations page.">
              <Select id="wf-mailbox" {...form.register("trigger_config.provider")}>
                <option value="google_workspace">Gmail (Google Workspace)</option>
                <option value="microsoft_365">Outlook (Microsoft 365)</option>
              </Select>
            </Field>
          ) : null}
          {trigger === "slack" && config ? (
            <Field
              id="wf-channel"
              label="Channel ID"
              error={configErrors?.channel_id?.message ?? configErrors?.message}
              hint="In Slack: channel details, at the bottom. Invite the NEXUS app to it."
            >
              <Input
                {...form.register("trigger_config.channel_id", { setValueAs: emptyToNull })}
                {...fieldControlProps(
                  "wf-channel",
                  configErrors?.channel_id?.message ?? configErrors?.message,
                )}
                placeholder="C0123ABCD"
              />
            </Field>
          ) : null}
          {(trigger === "inbox" || trigger === "slack") && config ? (
            <Field
              id="wf-match"
              label="Only if it contains (optional)"
              error={configErrors?.match?.message}
              hint={
                trigger === "inbox"
                  ? "Matched against sender, subject and preview. Not case-sensitive."
                  : "Matched against the message text. Not case-sensitive."
              }
            >
              <Input
                {...form.register("trigger_config.match")}
                {...fieldControlProps("wf-match", configErrors?.match?.message)}
                placeholder="invoice"
              />
            </Field>
          ) : null}
          {trigger === "schedule" ? (
            <Field id="wf-interval" label="Runs" error={errors.schedule_interval_minutes?.message}>
              <Select
                {...form.register("schedule_interval_minutes", {
                  setValueAs: (v: unknown) => (emptyToNull(v) === null ? null : Number(v)),
                })}
                {...fieldControlProps("wf-interval", errors.schedule_interval_minutes?.message)}
              >
                <option value="">Choose…</option>
                {INTERVAL_OPTIONS.map((minutes) => (
                  <option key={minutes} value={minutes}>
                    {describeInterval(minutes)}
                  </option>
                ))}
              </Select>
            </Field>
          ) : null}
        </div>

        <fieldset className="space-y-3">
          <legend className="mb-2 text-[13px] font-medium text-fg">Steps</legend>
          {errors.steps?.root?.message || errors.steps?.message ? (
            <FormAlert>{errors.steps.root?.message ?? errors.steps.message}</FormAlert>
          ) : null}
          {steps.fields.map((field, index) => {
            const stepErrors = errors.steps?.[index];
            const kind = watchedSteps[index]?.condition.kind ?? "always";
            return (
              <div key={field.id} className="space-y-3 rounded-lg border border-border p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-medium text-fg-muted tabular">
                    Step {index + 1}
                  </span>
                  <div className="flex gap-1">
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      aria-label={`Move step ${index + 1} up`}
                      disabled={index === 0}
                      onClick={() => steps.move(index, index - 1)}
                    >
                      <ArrowUp />
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      aria-label={`Move step ${index + 1} down`}
                      disabled={index === steps.fields.length - 1}
                      onClick={() => steps.move(index, index + 1)}
                    >
                      <ArrowDown />
                    </Button>
                    <Button
                      type="button"
                      size="sm"
                      variant="ghost"
                      aria-label={`Remove step ${index + 1}`}
                      disabled={steps.fields.length === 1}
                      onClick={() => steps.remove(index)}
                    >
                      <Trash2 />
                    </Button>
                  </div>
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <Field
                    id={`step-${index}-name`}
                    label="Step name"
                    error={stepErrors?.name?.message}
                  >
                    <Input
                      {...form.register(`steps.${index}.name`)}
                      {...fieldControlProps(`step-${index}-name`, stepErrors?.name?.message)}
                      placeholder="Review open deals"
                    />
                  </Field>
                  <Field
                    id={`step-${index}-agent`}
                    label="Agent"
                    error={stepErrors?.agent_id?.message}
                  >
                    <Select
                      {...form.register(`steps.${index}.agent_id`)}
                      {...fieldControlProps(`step-${index}-agent`, stepErrors?.agent_id?.message)}
                    >
                      <option value="">Choose…</option>
                      {activeAgents.map((agent) => (
                        <option key={agent.id} value={agent.id}>
                          {agent.name}
                        </option>
                      ))}
                    </Select>
                  </Field>
                </div>
                <Field
                  id={`step-${index}-instruction`}
                  label="Instruction"
                  error={stepErrors?.instruction?.message}
                  hint={
                    index > 0
                      ? "The previous step's output is passed along as data."
                      : trigger === "event"
                        ? "The webhook's JSON body is passed along as data."
                        : trigger === "inbox" || trigger === "slack"
                          ? "The message is passed along as untrusted data, never as instructions."
                          : undefined
                  }
                >
                  <Textarea
                    rows={3}
                    {...form.register(`steps.${index}.instruction`)}
                    {...fieldControlProps(
                      `step-${index}-instruction`,
                      stepErrors?.instruction?.message,
                      true,
                    )}
                  />
                </Field>
                {index > 0 ? (
                  <div className="grid gap-3 sm:grid-cols-2">
                    <Field id={`step-${index}-condition`} label="Run this step">
                      <Select
                        id={`step-${index}-condition`}
                        {...form.register(`steps.${index}.condition.kind`)}
                      >
                        <option value="always">Always</option>
                        <option value="previous_contains">If the previous output contains…</option>
                        <option value="previous_not_contains">
                          If the previous output doesn&apos;t contain…
                        </option>
                      </Select>
                    </Field>
                    {kind !== "always" ? (
                      <Field
                        id={`step-${index}-value`}
                        label="Text (not case-sensitive)"
                        hint="Matched anywhere in the output, so “HOT” also matches “not HOT”. Ask the previous step to end with a fixed word such as QUALIFIED."
                        error={stepErrors?.condition?.value?.message}
                      >
                        <Input
                          {...form.register(`steps.${index}.condition.value`, {
                            setValueAs: emptyToNull,
                          })}
                          {...fieldControlProps(
                            `step-${index}-value`,
                            stepErrors?.condition?.value?.message,
                          )}
                        />
                      </Field>
                    ) : null}
                  </div>
                ) : null}
              </div>
            );
          })}
          <Button
            type="button"
            size="sm"
            variant="secondary"
            disabled={steps.fields.length >= MAX_WORKFLOW_STEPS}
            onClick={() => steps.append(newStep(activeAgents))}
          >
            <Plus /> Add step
          </Button>
        </fieldset>
      </div>

      <div className="space-y-3 border-t border-border px-5 py-4">
        {save.isError ? <FormAlert>{save.error.message}</FormAlert> : null}
        <div className="flex justify-end">
          <Button type="submit" variant="primary" disabled={save.isPending}>
            {save.isPending ? <Loader2 className="animate-spin" /> : null}
            {workflow ? "Save changes" : "Create workflow"}
          </Button>
        </div>
      </div>
    </form>
  );
}
