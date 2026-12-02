"use client";

import type { RunEvent } from "@nexus/shared-types";
import {
  AlertTriangle,
  ArrowRightLeft,
  Ban,
  Brain,
  CheckCircle2,
  CircleDot,
  Globe,
  type LucideIcon,
  Play,
  ShieldAlert,
  Wrench,
  XCircle,
} from "lucide-react";

import { Skeleton } from "@/components/ui/skeleton";
import { useTimeline } from "@/hooks/use-tasks";
import { cn } from "@/lib/utils";

const EVENT_STYLE: Record<string, { icon: LucideIcon; tone: string }> = {
  "task.started": { icon: Play, tone: "text-accent" },
  "run.started": { icon: CircleDot, tone: "text-fg-muted" },
  "model.turn": { icon: Brain, tone: "text-fg-muted" },
  "model.fallback": { icon: ArrowRightLeft, tone: "text-info" },
  "tool.call": { icon: Wrench, tone: "text-success" },
  "tool.server": { icon: Globe, tone: "text-success" },
  "tool.failed": { icon: AlertTriangle, tone: "text-warning" },
  "tool.denied": { icon: Ban, tone: "text-danger" },
  "approval.required": { icon: ShieldAlert, tone: "text-warning" },
  "delegation.started": { icon: ArrowRightLeft, tone: "text-accent" },
  "delegation.finished": { icon: ArrowRightLeft, tone: "text-accent" },
  "delegation.failed": { icon: AlertTriangle, tone: "text-warning" },
  "run.warning": { icon: AlertTriangle, tone: "text-warning" },
  "run.finished": { icon: CheckCircle2, tone: "text-fg-muted" },
  "run.failed": { icon: XCircle, tone: "text-danger" },
  "task.succeeded": { icon: CheckCircle2, tone: "text-success" },
  "task.failed": { icon: XCircle, tone: "text-danger" },
  "task.cancelled": { icon: Ban, tone: "text-fg-muted" },
};

/** Human-readable execution timeline: every model turn, tool call, policy decision and handoff. */
export function TaskTimeline({ taskId, active }: { taskId: string; active: boolean }) {
  const timeline = useTimeline(taskId, active, true);
  if (timeline.isPending) return <Skeleton className="h-24" />;
  if (timeline.isError) return <p className="text-xs text-danger">{timeline.error.message}</p>;
  if (timeline.data.length === 0) {
    return <p className="text-xs text-fg-muted">Waiting for the worker to pick this task up…</p>;
  }
  return <TimelineList events={timeline.data} active={active} />;
}

export function TimelineList({ events, active }: { events: RunEvent[]; active: boolean }) {
  const first = events[0];
  const start = first ? new Date(first.created_at).getTime() : 0;
  return (
    <ol
      className="relative space-y-2.5 border-l border-border pl-4"
      aria-label="Execution timeline"
    >
      {events.map((event) => {
        const style = EVENT_STYLE[event.type] ?? { icon: CircleDot, tone: "text-fg-muted" };
        const Icon = style.icon;
        const offset = (new Date(event.created_at).getTime() - start) / 1000;
        const nested = typeof event.data.depth === "number" && event.data.depth > 0;
        return (
          <li key={event.seq} className={cn("relative text-xs", nested && "ml-4")}>
            <span className="absolute top-0.5 -left-[23px] flex size-3.5 items-center justify-center rounded-full bg-surface">
              <Icon className={cn("size-3.5", style.tone)} aria-hidden />
            </span>
            <span className="text-fg-secondary">{event.message}</span>
            <span className="ml-2 text-fg-muted tabular">+{offset.toFixed(1)}s</span>
          </li>
        );
      })}
      {active ? (
        <li className="relative text-xs text-fg-muted">
          <span className="absolute top-1 -left-[21px] size-2.5 animate-pulse-soft rounded-full bg-accent" />
          Working…
        </li>
      ) : null}
    </ol>
  );
}
