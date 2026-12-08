"use client";

import type { UsageBucket } from "@nexus/shared-types";
import { Coins, Info, TriangleAlert } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { useUsage } from "@/hooks/use-team";

import { DailyBars } from "./daily-bars";

export const formatTokens = (value: number) =>
  value >= 1_000_000
    ? `${(value / 1_000_000).toFixed(2)}M`
    : value >= 1_000
      ? `${(value / 1_000).toFixed(1)}k`
      : value.toLocaleString();

export const formatUsd = (value: number) =>
  value === 0 ? "$0.00" : value < 0.01 ? "<$0.01" : `$${value.toFixed(2)}`;

const SOURCE_LABELS: Record<string, string> = {
  task: "Tasks",
  agent_test: "Agent tests",
  ai_test: "Connection tests",
};

export function UsageView() {
  const [days, setDays] = useState(30);
  const usage = useUsage(days);

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-3">
        <p className="flex items-center gap-1.5 text-xs text-fg-muted">
          <Info className="size-3.5" aria-hidden />
          Token counts are recorded from model provider responses. Cost is an estimate at list
          price; Gemini is counted at $0 (free tier), so a paid Gemini key isn&apos;t reflected.
          Plans and invoicing are not connected.
        </p>
        <Select
          aria-label="Time range"
          className="h-8 w-36 shrink-0 text-xs"
          value={String(days)}
          onChange={(event) => setDays(Number(event.target.value))}
        >
          <option value="7">Last 7 days</option>
          <option value="30">Last 30 days</option>
          <option value="90">Last 90 days</option>
        </Select>
      </div>

      {usage.isPending ? (
        <Skeleton className="h-64" />
      ) : usage.isError ? (
        <EmptyState
          size="sm"
          icon={TriangleAlert}
          title="Couldn't load usage"
          description={usage.error.message}
          action={
            <Button size="sm" onClick={() => void usage.refetch()}>
              Try again
            </Button>
          }
        />
      ) : (
        <>
          <div className="grid gap-3 sm:grid-cols-3">
            <Stat label="Input tokens" value={formatTokens(usage.data.input_tokens)} />
            <Stat label="Output tokens" value={formatTokens(usage.data.output_tokens)} />
            <Stat label="Estimated cost" value={formatUsd(usage.data.estimated_cost_usd)} />
          </div>
          {usage.data.input_tokens + usage.data.output_tokens === 0 ? (
            <Card>
              <EmptyState
                icon={Coins}
                title="No model usage in this period"
                description="Usage appears here after agents run tasks or tests with Claude."
              />
            </Card>
          ) : (
            <>
              <Card>
                <CardHeader>
                  <div>
                    <CardTitle>Tokens per day</CardTitle>
                    <CardDescription>Input plus output tokens, UTC days.</CardDescription>
                  </div>
                </CardHeader>
                <CardContent>
                  <DailyBars
                    label="Tokens per day"
                    format={formatTokens}
                    points={usage.data.by_day.map((d) => ({
                      date: d.date,
                      value: d.input_tokens + d.output_tokens,
                    }))}
                  />
                </CardContent>
              </Card>
              <div className="grid gap-4 lg:grid-cols-2">
                <BucketTable title="By model" rows={usage.data.by_model} />
                <BucketTable
                  title="By source"
                  rows={usage.data.by_source}
                  label={(key) => SOURCE_LABELS[key] ?? key}
                />
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <Card className="space-y-1 p-4">
      <p className="text-[13px] text-fg-secondary">{label}</p>
      <p className="text-2xl font-semibold tracking-tight text-fg tabular">{value}</p>
    </Card>
  );
}

function BucketTable({
  title,
  rows,
  label = (key) => key,
}: {
  title: string;
  rows: UsageBucket[];
  label?: (key: string) => string;
}) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <table className="w-full text-left text-[13px]">
        <thead className="border-y border-border bg-bg-subtle text-xs text-fg-muted">
          <tr>
            <th scope="col" className="px-4 py-2 font-medium">
              {title.replace("By ", "").replace(/^./, (c) => c.toUpperCase())}
            </th>
            <th scope="col" className="px-4 py-2 text-right font-medium">
              Input
            </th>
            <th scope="col" className="px-4 py-2 text-right font-medium">
              Output
            </th>
            <th scope="col" className="px-4 py-2 text-right font-medium">
              Est. cost
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border">
          {rows.map((row) => (
            <tr key={row.key}>
              <td className="px-4 py-2.5 font-mono text-xs text-fg">{label(row.key)}</td>
              <td className="px-4 py-2.5 text-right text-fg-secondary tabular">
                {formatTokens(row.input_tokens)}
              </td>
              <td className="px-4 py-2.5 text-right text-fg-secondary tabular">
                {formatTokens(row.output_tokens)}
              </td>
              <td className="px-4 py-2.5 text-right text-fg tabular">
                {formatUsd(row.estimated_cost_usd)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </Card>
  );
}
