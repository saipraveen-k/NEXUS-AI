"use client";

import { roleAtLeast, type Task } from "@nexus/shared-types";
import { ChevronDown, Loader2, RotateCcw, Square, Sparkles } from "lucide-react";
import { useState } from "react";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { isActive, useTaskAction, useTaskDetail } from "@/hooks/use-tasks";
import { formatDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";

import { TaskStatusBadge } from "./task-status-badge";
import { TaskTimeline } from "./task-timeline";

function duration(task: Task): string | null {
  if (!task.started_at) return null;
  const end = task.finished_at ? new Date(task.finished_at) : new Date();
  const seconds = (end.getTime() - new Date(task.started_at).getTime()) / 1000;
  return seconds < 60 ? `${seconds.toFixed(1)} s` : `${Math.floor(seconds / 60)}m ${Math.round(seconds % 60)}s`;
}

/** One task's answer: live progress while running, then the result with its provenance. */
export function TaskResponse({ task, onRetried }: { task: Task; onRetried?: (task: Task) => void }) {
  const { user, organization } = useSession();
  const active = isActive(task);
  const detail = useTaskDetail(task.id, active);
  const [showSteps, setShowSteps] = useState(active);
  const cancel = useTaskAction("cancel");
  const retry = useTaskAction("retry");

  const current = detail.data ?? task;
  const agents = [...new Set(detail.data?.runs.map((r) => r.agent_name) ?? [])];
  const canCancel =
    active &&
    !current.cancel_requested &&
    (current.created_by?.id === user.id || roleAtLeast(organization.role, "admin"));
  const canRetry =
    (current.status === "failed" || current.status === "cancelled") &&
    roleAtLeast(organization.role, "member");

  return (
    <div className="rounded-lg border border-border bg-surface">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-2.5">
        <div className="flex flex-wrap items-center gap-2">
          <span className="flex size-6 items-center justify-center rounded-md bg-accent-subtle text-accent">
            <Sparkles className="size-3.5" aria-hidden />
          </span>
          <span className="text-[13px] font-medium text-fg">
            {current.agent_name ?? "Agent"}
          </span>
          <TaskStatusBadge status={current.status} cancelling={current.cancel_requested} />
          {agents
            .filter((name) => name !== current.agent_name)
            .map((name) => (
              <Badge key={name} tone="accent">
                {name}
              </Badge>
            ))}
        </div>
        <div className="flex items-center gap-1">
          {canCancel ? (
            <Button
              size="sm"
              variant="ghost"
              onClick={() => cancel.mutate(current.id)}
              disabled={cancel.isPending}
            >
              {cancel.isPending ? <Loader2 className="animate-spin" /> : <Square />}
              Stop
            </Button>
          ) : null}
          {canRetry ? (
            <Button
              size="sm"
              variant="ghost"
              disabled={retry.isPending}
              onClick={() => retry.mutate(current.id, { onSuccess: (t) => onRetried?.(t) })}
            >
              {retry.isPending ? <Loader2 className="animate-spin" /> : <RotateCcw />}
              Retry
            </Button>
          ) : null}
        </div>
      </div>

      <div className="space-y-3 px-4 py-3">
        {current.status === "succeeded" ? (
          // Plain text on purpose: model output is never rendered as HTML.
          <div className="text-[13px] leading-relaxed whitespace-pre-wrap text-fg">
            {current.result || <span className="text-fg-muted">(no text returned)</span>}
          </div>
        ) : current.status === "failed" ? (
          <p className="text-[13px] text-danger">{current.error_message ?? "The task failed."}</p>
        ) : current.status === "cancelled" ? (
          <p className="text-[13px] text-fg-muted">This task was cancelled.</p>
        ) : (
          <p className="text-[13px] text-fg-muted">
            {current.status === "queued" ? "Queued for the agent runtime…" : "Working on it…"}
          </p>
        )}
        {cancel.isError || retry.isError ? (
          <p className="text-xs text-danger">{(cancel.error ?? retry.error)?.message}</p>
        ) : null}

        <button
          type="button"
          onClick={() => setShowSteps((v) => !v)}
          aria-expanded={showSteps}
          className="flex items-center gap-1.5 text-xs text-fg-muted outline-none hover:text-fg focus-visible:ring-2 focus-visible:ring-ring"
        >
          <ChevronDown className={cn("size-3.5 transition-transform", showSteps && "rotate-180")} />
          {showSteps ? "Hide steps" : "Show steps"}
        </button>
        {showSteps ? <TaskTimeline taskId={current.id} active={active} /> : null}

        <p className="flex flex-wrap gap-x-3 gap-y-1 text-[11px] text-fg-muted tabular">
          <span>{formatDateTime(current.created_at)}</span>
          {duration(current) ? <span>{duration(current)}</span> : null}
          {current.input_tokens + current.output_tokens > 0 ? (
            <span>
              {current.input_tokens.toLocaleString()} in · {current.output_tokens.toLocaleString()} out
              tokens
            </span>
          ) : null}
        </p>
      </div>
    </div>
  );
}
