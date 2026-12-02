"use client";

import { Activity, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useActivityStats } from "@/hooks/use-team";

import { formatTokens } from "./usage-view";

const formatSeconds = (value: number | null) =>
  value === null ? "—" : value < 60 ? `${value.toFixed(1)}s` : `${(value / 60).toFixed(1)}m`;

const formatRate = (value: number | null) => (value === null ? "—" : `${Math.round(value * 100)}%`);

export function ActivityView() {
  const [days, setDays] = useState(7);
  const stats = useActivityStats(days);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <p className="text-xs text-fg-muted">
          Computed from recorded agent runs. Open a task to see its full timeline.
        </p>
        <Select
          aria-label="Time range"
          className="h-8 w-36 shrink-0 text-xs"
          value={String(days)}
          onChange={(event) => setDays(Number(event.target.value))}
        >
          <option value="1">Last 24 hours</option>
          <option value="7">Last 7 days</option>
          <option value="30">Last 30 days</option>
          <option value="90">Last 90 days</option>
        </Select>
      </div>

      {stats.isPending ? (
        <Skeleton className="h-64" />
      ) : stats.isError ? (
        <EmptyState
          size="sm"
          icon={TriangleAlert}
          title="Couldn't load activity"
          description={stats.error.message}
          action={
            <Button size="sm" onClick={() => void stats.refetch()}>
              Try again
            </Button>
          }
        />
      ) : stats.data.runs === 0 ? (
        <Card>
          <EmptyState
            icon={Activity}
            title="No agent runs in this period"
            description="Runs appear here as agents work on tasks."
            action={
              <Button asChild size="sm" variant="primary">
                <Link href="/command-center">Open Command Center</Link>
              </Button>
            }
          />
        </Card>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
            <Stat
              label="Runs"
              value={stats.data.runs.toLocaleString()}
              caption={`${stats.data.running} running now`}
            />
            <Stat
              label="Success rate"
              value={formatRate(stats.data.success_rate)}
              caption={`${stats.data.succeeded} succeeded · ${stats.data.failed} failed`}
            />
            <Stat
              label="Avg duration"
              value={formatSeconds(stats.data.avg_duration_seconds)}
              caption="Finished runs"
            />
            <Stat
              label="Tokens"
              value={formatTokens(stats.data.input_tokens + stats.data.output_tokens)}
              caption={`${formatTokens(stats.data.input_tokens)} in · ${formatTokens(stats.data.output_tokens)} out`}
            />
          </div>
          <Card>
            <CardHeader>
              <div>
                <CardTitle>By agent</CardTitle>
                <CardDescription>Including delegated runs by specialists.</CardDescription>
              </div>
            </CardHeader>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-[13px]">
                <thead className="border-y border-border bg-bg-subtle text-xs text-fg-muted">
                  <tr>
                    <th scope="col" className="px-4 py-2 font-medium">
                      Agent
                    </th>
                    <th scope="col" className="px-4 py-2 text-right font-medium">
                      Runs
                    </th>
                    <th scope="col" className="px-4 py-2 text-right font-medium">
                      Success
                    </th>
                    <th scope="col" className="px-4 py-2 text-right font-medium">
                      Avg duration
                    </th>
                    <th scope="col" className="px-4 py-2 text-right font-medium">
                      Avg steps
                    </th>
                    <th scope="col" className="px-4 py-2 text-right font-medium">
                      Tokens
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {stats.data.by_agent.map((row) => {
                    const finished = row.succeeded + row.failed;
                    return (
                      <tr key={row.agent_name}>
                        <td className="px-4 py-2.5 font-medium text-fg">{row.agent_name}</td>
                        <td className="px-4 py-2.5 text-right text-fg-secondary tabular">
                          {row.runs}
                        </td>
                        <td className="px-4 py-2.5 text-right text-fg-secondary tabular">
                          {formatRate(finished ? row.succeeded / finished : null)}
                        </td>
                        <td className="px-4 py-2.5 text-right text-fg-secondary tabular">
                          {formatSeconds(row.avg_duration_seconds)}
                        </td>
                        <td className="px-4 py-2.5 text-right text-fg-secondary tabular">
                          {row.avg_steps?.toFixed(1) ?? "—"}
                        </td>
                        <td className="px-4 py-2.5 text-right text-fg tabular">
                          {formatTokens(row.input_tokens + row.output_tokens)}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}

function Stat({ label, value, caption }: { label: string; value: string; caption: string }) {
  return (
    <Card className="space-y-1 p-4">
      <p className="text-[13px] text-fg-secondary">{label}</p>
      <p className="text-2xl font-semibold tracking-tight text-fg tabular">{value}</p>
      <p className="text-xs text-fg-muted">{caption}</p>
    </Card>
  );
}
