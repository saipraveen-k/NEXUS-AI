"use client";

import {
  type Finding,
  formatBps,
  formatDuration,
  type OperationsOverview,
  type StepTiming,
  type WorkflowHealth,
} from "@nexus/shared-types";
import { AlertOctagon, AlertTriangle, ArrowRight, CheckCircle2, Info } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useIsClient } from "@/hooks/use-is-client";
import { useOperationsOverview } from "@/hooks/use-operations";
import { cn } from "@/lib/utils";

import { formatCalendarDate, LoadError, Stat, TD, TH } from "../crm/shared";

const PERIODS = [7, 30, 90] as const;

export function OperationsView() {
  const [days, setDays] = useState<number>(30);
  const overview = useOperationsOverview(days);
  // Times are shown in the browser's zone, which the server can't know.
  const isClient = useIsClient();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <label className="space-y-1 text-[13px] text-fg-secondary">
          <span className="block">Period</span>
          <Select
            className="w-40"
            value={String(days)}
            onChange={(e) => setDays(Number(e.target.value))}
          >
            {PERIODS.map((d) => (
              <option key={d} value={d}>
                Last {d} days
              </option>
            ))}
          </Select>
        </label>
        {overview.data && isClient ? (
          <p className="pb-2 text-xs text-fg-muted">
            Measured {new Date(overview.data.generated_at).toLocaleTimeString()} · refreshes every
            minute
          </p>
        ) : null}
      </div>

      {!isClient || overview.isPending ? (
        <Skeleton className="h-96" />
      ) : overview.isError ? (
        <LoadError what="operations" error={overview.error} retry={() => void overview.refetch()} />
      ) : (
        <OverviewBody data={overview.data} />
      )}
    </div>
  );
}

function OverviewBody({ data }: { data: OperationsOverview }) {
  const { tasks, approvals } = data;
  return (
    <div className="space-y-4">
      <Findings findings={data.findings} />

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat
          label="Task success rate"
          value={formatBps(tasks.success_rate_bps)}
          caption={
            tasks.succeeded + tasks.failed === 0
              ? "No finished tasks in this period"
              : `${tasks.succeeded} succeeded, ${tasks.failed} failed of ${tasks.created} created`
          }
        />
        <Stat
          label="Median task time"
          value={formatDuration(tasks.median_run_seconds)}
          caption={`Waiting for a worker: ${formatDuration(tasks.median_wait_seconds)} (median)`}
        />
        <Stat
          label="Approval decision time"
          value={formatDuration(approvals.median_decision_seconds)}
          caption={`Median of ${approvals.decided} decided · ${approvals.expired} expired unanswered`}
        />
        <Stat
          label="Right now"
          value={`${tasks.running} running`}
          caption={`${tasks.queued} queued · ${tasks.stalled} stalled · ${approvals.pending} approvals pending`}
        />
      </div>

      <Backlog data={data} />
      <Workflows workflows={data.workflows} />
      <Steps steps={data.steps} />

      {approvals.by_tool.length > 0 ? (
        <Card>
          <CardHeader>
            <CardTitle>Approvals by action</CardTitle>
            <CardDescription>
              How long people take to decide on each kind of agent action.
            </CardDescription>
          </CardHeader>
          <div className="overflow-x-auto">
            <table className="w-full text-[13px]">
              <thead className="border-y border-border bg-bg-subtle text-left text-fg-secondary">
                <tr>
                  <th className={TH}>Action</th>
                  <th className={`${TH} text-right`}>Pending</th>
                  <th className={`${TH} text-right`}>Decided</th>
                  <th className={`${TH} text-right`}>Median decision time</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {approvals.by_tool.map((t) => (
                  <tr key={t.tool_name}>
                    <td className={`${TD} font-mono text-xs`}>{t.tool_name}</td>
                    <td className={`${TD} text-right tabular`}>{t.pending}</td>
                    <td className={`${TD} text-right tabular`}>{t.decided}</td>
                    <td className={`${TD} text-right tabular`}>
                      {formatDuration(t.median_decision_seconds)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : null}

      <p className="text-xs text-fg-muted">
        Every figure is measured from this organization&apos;s tasks, approvals and workflow runs
        since {new Date(data.since).toLocaleDateString()}. Durations are medians; a dash means there
        was nothing to measure. For improvement ideas, ask the Operations Agent in the{" "}
        <Link href="/command-center" className="text-accent hover:underline">
          AI Command Center
        </Link>
        ; its suggestions are labelled as suggestions.
      </p>
    </div>
  );
}

const SEVERITY = {
  critical: { icon: AlertOctagon, tone: "danger", label: "Critical" },
  warning: { icon: AlertTriangle, tone: "warning", label: "Warning" },
  info: { icon: Info, tone: "info", label: "Note" },
} as const;

function Findings({ findings }: { findings: Finding[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Findings</CardTitle>
        <CardDescription>
          Fixed checks over your records, each with the numbers behind it. These are observations,
          not AI guesses.
        </CardDescription>
      </CardHeader>
      {findings.length === 0 ? (
        <p className="flex items-center gap-2 border-t border-border px-4 py-3 text-[13px] text-fg-secondary">
          <CheckCircle2 className="size-4 text-success" aria-hidden />
          No checks were triggered: no stalled or late work, failure-prone workflows, slow approvals
          or overdue items.
        </p>
      ) : (
        <ul className="divide-y divide-border border-t border-border">
          {findings.map((f, index) => {
            const s = SEVERITY[f.severity];
            const Icon = s.icon;
            return (
              <li key={`${f.code}-${index}`} className="flex gap-3 px-4 py-3 text-[13px]">
                <Icon
                  className={cn(
                    "mt-0.5 size-4 shrink-0",
                    f.severity === "critical"
                      ? "text-danger"
                      : f.severity === "warning"
                        ? "text-warning"
                        : "text-info",
                  )}
                  aria-hidden
                />
                <div className="min-w-0 flex-1 space-y-0.5">
                  <p className="flex flex-wrap items-center gap-2 font-medium text-fg">
                    <Badge tone={s.tone}>{s.label}</Badge>
                    {f.title}
                  </p>
                  <p className="text-fg-secondary">{f.evidence}</p>
                </div>
                {f.href ? (
                  <Link
                    href={f.href}
                    className="shrink-0 self-center text-accent hover:underline"
                    aria-label={`Open: ${f.title}`}
                  >
                    <ArrowRight className="size-4" aria-hidden />
                  </Link>
                ) : null}
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}

function Backlog({ data }: { data: OperationsOverview }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Open backlog</CardTitle>
        <CardDescription>
          Work waiting across NEXUS today ({formatCalendarDate(data.today)}, UTC). Counts are
          current, not limited to the period.
        </CardDescription>
      </CardHeader>
      <ul className="grid divide-y divide-border border-t border-border sm:grid-cols-2 sm:divide-y-0">
        {data.backlog.map((item) => (
          <li key={item.key} className="sm:border-b sm:border-border sm:odd:border-r">
            <Link
              href={item.href}
              className="flex items-center justify-between gap-3 px-4 py-2.5 text-[13px] hover:bg-bg-subtle"
            >
              <span className="text-fg-secondary">
                {item.label}
                {item.count > 0 && item.oldest ? (
                  <span className="block text-xs text-fg-muted">
                    Oldest from {formatCalendarDate(item.oldest)}
                  </span>
                ) : null}
              </span>
              <span
                className={cn(
                  "text-lg font-semibold tabular",
                  item.count > 0 ? "text-fg" : "text-fg-muted",
                )}
              >
                {item.count}
              </span>
            </Link>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function scheduleText(wf: WorkflowHealth): string {
  if (wf.trigger_type === "manual") return "Manual";
  if (wf.trigger_type === "event") return "On event";
  if (wf.trigger_type === "inbox") return "On new email";
  if (wf.trigger_type === "slack") return "On Slack message";
  const every = wf.schedule_interval_minutes ?? 0;
  const interval =
    every % 1440 === 0
      ? `${every / 1440} d`
      : every % 60 === 0
        ? `${every / 60} h`
        : `${every} min`;
  return `Every ${interval}`;
}

function Workflows({ workflows }: { workflows: WorkflowHealth[] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Workflow health</CardTitle>
        <CardDescription>Runs started in this period.</CardDescription>
      </CardHeader>
      {workflows.length === 0 ? (
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border px-4 py-3 text-[13px] text-fg-secondary">
          No workflows yet. Workflows chain agent steps and can run on a schedule.
          <Button asChild size="sm">
            <Link href="/workflows">Create a workflow</Link>
          </Button>
        </div>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full text-[13px]">
            <thead className="border-y border-border bg-bg-subtle text-left text-fg-secondary">
              <tr>
                <th className={TH}>Workflow</th>
                <th className={TH}>Trigger</th>
                <th className={`${TH} text-right`}>Runs</th>
                <th className={`${TH} text-right`}>Success</th>
                <th className={`${TH} text-right`}>Median time</th>
                <th className={TH}>Last run</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {workflows.map((wf) => (
                <tr key={wf.id}>
                  <td className={TD}>
                    <span className="font-medium text-fg">{wf.name}</span>
                    {wf.status === "paused" ? <Badge className="ml-2">Paused</Badge> : null}
                    {wf.top_error ? (
                      <span className="block text-xs text-fg-muted">
                        Most common error: {wf.top_error.error_code} ({wf.top_error.count})
                      </span>
                    ) : null}
                  </td>
                  <td className={`${TD} whitespace-nowrap text-fg-secondary`}>
                    {scheduleText(wf)}
                    {wf.schedule_late ? (
                      <Badge tone="danger" className="ml-2">
                        Late
                      </Badge>
                    ) : null}
                    {wf.trigger_type === "schedule" && wf.next_run_at ? (
                      <span className="block text-xs text-fg-muted">
                        Next: {new Date(wf.next_run_at).toLocaleString()}
                      </span>
                    ) : null}
                  </td>
                  <td className={`${TD} text-right tabular`}>
                    {wf.runs}
                    {wf.failed > 0 ? (
                      <span className="block text-xs text-danger">{wf.failed} failed</span>
                    ) : null}
                  </td>
                  <td className={`${TD} text-right tabular`}>{formatBps(wf.success_rate_bps)}</td>
                  <td className={`${TD} text-right tabular`}>
                    {formatDuration(wf.median_duration_seconds)}
                  </td>
                  <td className={`${TD} whitespace-nowrap text-fg-secondary`}>
                    {wf.last_run_at ? (
                      <>
                        {new Date(wf.last_run_at).toLocaleString()}
                        <span className="block text-xs text-fg-muted">{wf.last_run_status}</span>
                      </>
                    ) : (
                      "Never run"
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Card>
  );
}

const stepTotal = (s: StepTiming) => (s.median_wait_seconds ?? 0) + (s.median_run_seconds ?? 0);

function Steps({ steps }: { steps: StepTiming[] }) {
  if (steps.length === 0) return null;
  const groups = new Map<string, StepTiming[]>();
  for (const s of steps) groups.set(s.workflow_id, [...(groups.get(s.workflow_id) ?? []), s]);
  return (
    <Card>
      <CardHeader>
        <CardTitle>Time per step</CardTitle>
        <CardDescription>
          Median time each workflow step spent waiting for a worker and then running (which includes
          waiting for approvals). The bar compares steps within a workflow.
        </CardDescription>
      </CardHeader>
      <div className="overflow-x-auto">
        <table className="w-full text-[13px]">
          <thead className="border-y border-border bg-bg-subtle text-left text-fg-secondary">
            <tr>
              <th className={TH}>Step</th>
              <th className={`${TH} text-right`}>Runs</th>
              <th className={`${TH} text-right`}>Failed</th>
              <th className={`${TH} text-right`}>Waiting</th>
              <th className={`${TH} text-right`}>Running</th>
              <th className={`${TH} w-40`}>
                <span className="sr-only">Share of workflow time</span>
              </th>
            </tr>
          </thead>
          {[...groups.values()].map((group) => {
            const max = Math.max(...group.map(stepTotal), 1);
            return (
              <tbody key={group[0]!.workflow_id} className="divide-y divide-border">
                <tr className="bg-bg-subtle/50">
                  <th colSpan={6} scope="rowgroup" className={`${TH} text-left text-fg`}>
                    {group[0]!.workflow_name}
                  </th>
                </tr>
                {group.map((s) => (
                  <tr key={s.step_index}>
                    <td className={TD}>
                      <span className="text-fg-muted tabular">{s.step_index + 1}.</span>{" "}
                      {s.step_name}
                    </td>
                    <td className={`${TD} text-right tabular`}>{s.tasks}</td>
                    <td className={`${TD} text-right tabular`}>{s.failed}</td>
                    <td className={`${TD} text-right tabular`}>
                      {formatDuration(s.median_wait_seconds)}
                    </td>
                    <td className={`${TD} text-right tabular`}>
                      {formatDuration(s.median_run_seconds)}
                    </td>
                    <td className={TD}>
                      <div className="h-1.5 w-full rounded-full bg-bg-subtle" aria-hidden>
                        <div
                          className="h-1.5 rounded-full bg-accent"
                          style={{ width: `${(stepTotal(s) / max) * 100}%` }}
                        />
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            );
          })}
        </table>
      </div>
    </Card>
  );
}
