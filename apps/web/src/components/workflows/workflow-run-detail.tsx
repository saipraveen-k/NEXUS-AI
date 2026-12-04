"use client";

import {
  roleAtLeast,
  type WorkflowRunStatus,
  type WorkflowRunStepState,
  type WorkflowTrigger,
} from "@nexus/shared-types";
import { CircleDashed, ExternalLink, Loader2, SkipForward } from "lucide-react";
import Link from "next/link";

import { useSession } from "@/components/providers/session-provider";
import { TaskStatusBadge } from "@/components/tasks/task-status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { FormAlert } from "@/components/ui/field";
import { Skeleton } from "@/components/ui/skeleton";
import { useCancelWorkflowRun, useWorkflowRun } from "@/hooks/use-workflows";
import { formatDateTime } from "@/lib/format";

const RUN_STATUS: Record<
  WorkflowRunStatus,
  { label: string; tone: "info" | "success" | "danger" | "neutral" }
> = {
  running: { label: "Running", tone: "info" },
  succeeded: { label: "Completed", tone: "success" },
  failed: { label: "Failed", tone: "danger" },
  cancelled: { label: "Cancelled", tone: "neutral" },
};

export const TRIGGER_LABEL: Record<WorkflowTrigger, string> = {
  manual: "Manual",
  schedule: "Schedule",
  event: "Webhook",
  inbox: "New email",
  slack: "Slack message",
};

export function RunStatusBadge({ status }: { status: WorkflowRunStatus }) {
  const { label, tone } = RUN_STATUS[status];
  return (
    <Badge tone={tone}>
      {status === "running" ? <Loader2 className="animate-spin" aria-hidden /> : null}
      {label}
    </Badge>
  );
}

function StepState({ state }: { state: WorkflowRunStepState }) {
  if (state === "pending") {
    return (
      <Badge>
        <CircleDashed aria-hidden /> Waiting
      </Badge>
    );
  }
  if (state === "skipped") {
    return (
      <Badge>
        <SkipForward aria-hidden /> Skipped
      </Badge>
    );
  }
  return <TaskStatusBadge status={state} />;
}

const excerpt = (text: string, limit = 400) =>
  text.length > limit ? `${text.slice(0, limit - 1)}…` : text;

export function WorkflowRunDetail({ runId }: { runId: string }) {
  const { user, organization } = useSession();
  const run = useWorkflowRun(runId);
  const cancel = useCancelWorkflowRun();

  if (run.isPending) {
    return (
      <div className="space-y-3 p-5" aria-label="Loading run">
        <DialogTitle className="sr-only">Workflow run</DialogTitle>
        <Skeleton className="h-5 w-1/2" />
        <Skeleton className="h-24" />
      </div>
    );
  }
  if (run.isError) {
    return (
      <div className="p-5">
        <DialogTitle className="sr-only">Workflow run</DialogTitle>
        <FormAlert>{run.error.message}</FormAlert>
      </div>
    );
  }
  const data = run.data;
  const canCancel =
    data.status === "running" &&
    (data.run_as?.id === user.id || roleAtLeast(organization.role, "admin"));

  return (
    <div className="flex max-h-[80vh] flex-col">
      <div className="space-y-1 border-b border-border px-5 py-4 pr-10">
        <DialogTitle className="flex items-center gap-2 text-[15px] font-semibold text-fg">
          {data.workflow_name} <RunStatusBadge status={data.status} />
        </DialogTitle>
        <DialogDescription className="text-xs text-fg-muted">
          {TRIGGER_LABEL[data.trigger]} · version {data.workflow_version} · started{" "}
          {formatDateTime(data.created_at)}
          {data.run_as ? ` · runs as ${data.run_as.full_name}` : ""}
        </DialogDescription>
      </div>
      <div className="flex-1 space-y-3 overflow-y-auto px-5 py-4">
        {data.error_message && data.status !== "cancelled" ? (
          <FormAlert>{data.error_message}</FormAlert>
        ) : null}
        <ol className="space-y-2">
          {data.steps.map((step) => (
            <li key={step.index} className="space-y-1.5 rounded-lg border border-border p-3">
              <div className="flex items-center justify-between gap-2">
                <p className="text-[13px] font-medium text-fg">
                  <span className="mr-1.5 text-fg-muted tabular">{step.index + 1}.</span>
                  {step.name}
                </p>
                <StepState state={step.state} />
              </div>
              {step.condition !== "always" ? (
                <p className="text-xs text-fg-muted">Runs if {step.condition}</p>
              ) : null}
              {step.reason ? <p className="text-xs text-fg-secondary">{step.reason}</p> : null}
              {step.error_message ? (
                <p className="text-xs text-danger">{step.error_message}</p>
              ) : null}
              {step.result ? (
                <p className="rounded-md bg-bg-subtle p-2 text-xs whitespace-pre-wrap text-fg-secondary">
                  {excerpt(step.result)}
                </p>
              ) : null}
              {step.task_id ? (
                <Link
                  href={`/command-center?c=${step.task_id}`}
                  className="inline-flex items-center gap-1 text-xs text-accent hover:underline"
                >
                  Open task <ExternalLink className="size-3" aria-hidden />
                </Link>
              ) : null}
            </li>
          ))}
        </ol>
        {data.trigger_payload ? (
          <details className="rounded-lg border border-border p-3 text-xs">
            <summary className="cursor-pointer text-fg-secondary">
              Webhook payload (passed to agents as untrusted data)
            </summary>
            <pre className="mt-2 overflow-x-auto font-mono text-[11px] text-fg-secondary">
              {JSON.stringify(data.trigger_payload, null, 2)}
            </pre>
          </details>
        ) : null}
      </div>
      {canCancel ? (
        <div className="space-y-2 border-t border-border px-5 py-3">
          {cancel.isError ? <FormAlert>{cancel.error.message}</FormAlert> : null}
          <div className="flex justify-end">
            <Button
              size="sm"
              variant="secondary"
              disabled={cancel.isPending}
              onClick={() => cancel.mutate(data.id)}
            >
              {cancel.isPending ? <Loader2 className="animate-spin" /> : null}
              Cancel run
            </Button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
