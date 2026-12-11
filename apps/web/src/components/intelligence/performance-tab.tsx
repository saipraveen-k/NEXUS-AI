"use client";

import { Gauge } from "lucide-react";
import { useState } from "react";

import { formatTokens } from "@/components/insights/usage-view";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Select } from "@/components/ui/select";
import { useRoutingMetrics } from "@/hooks/use-intelligence";

import {
  formatLatency,
  formatMoney,
  humanize,
  QueryState,
  Table,
  tableHead,
  Td,
  Th,
} from "./shared";

const share = (part: number, whole: number) =>
  whole === 0 ? "–" : `${Math.round((part / whole) * 100)}%`;

const CLASSES = ["simple", "moderate", "complex"];

export function PerformanceTab() {
  const [days, setDays] = useState(30);
  const metrics = useRoutingMetrics(days);
  const data = metrics.data;

  return (
    <div className="space-y-4">
      <Select
        aria-label="Time range"
        className="w-40"
        value={days}
        onChange={(event) => setDays(Number(event.target.value))}
      >
        <option value={7}>Last 7 days</option>
        <option value={30}>Last 30 days</option>
        <option value={90}>Last 90 days</option>
      </Select>
      <QueryState query={metrics} what="model performance">
        {data && data.models.length === 0 ? (
          <Card>
            <EmptyState
              icon={Gauge}
              title="No model calls in this period"
              description="Results appear here after agents run tasks."
            />
          </Card>
        ) : data ? (
          <>
            <Card>
              <CardHeader className="flex-col items-start gap-0.5">
                <CardTitle>Measured results</CardTitle>
                <CardDescription>
                  Counted from this organization&apos;s own calls. &quot;Checks passed&quot; counts
                  finished answers with no detectable defect, such as a cut-off or broken JSON; it
                  doesn&apos;t rate how good the writing is. Cost is at list price.
                </CardDescription>
              </CardHeader>
              <Table label="Results by model">
                <thead className={tableHead}>
                  <tr>
                    <Th>Model</Th>
                    <Th className="text-right">Calls</Th>
                    <Th className="text-right">Succeeded</Th>
                    <Th className="text-right">Checks passed</Th>
                    <Th className="text-right">Avg. time</Th>
                    <Th className="text-right">Tokens</Th>
                    <Th className="text-right">Est. cost</Th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border">
                  {data.models.map((model) => (
                    <tr key={model.model_id}>
                      <Td className="text-fg">{model.display_name}</Td>
                      <Td className="text-right tabular-nums">{model.attempts}</Td>
                      <Td className="text-right tabular-nums">
                        {share(model.succeeded, model.attempts)}
                      </Td>
                      <Td className="text-right tabular-nums">
                        {share(model.evaluation_passed, model.evaluated)}
                      </Td>
                      <Td className="text-right tabular-nums">
                        {formatLatency(model.average_latency_ms)}
                      </Td>
                      <Td className="text-right tabular-nums">
                        {formatTokens(model.input_tokens + model.output_tokens)}
                      </Td>
                      <Td className="text-right tabular-nums">
                        {formatMoney(model.known_cost_usd)}
                        {model.unknown_cost_calls ? (
                          <span className="block text-xs text-fg-muted">
                            + {model.unknown_cost_calls} unknown
                          </span>
                        ) : null}
                      </Td>
                    </tr>
                  ))}
                </tbody>
              </Table>
            </Card>
            <Card>
              <CardHeader>
                <CardTitle>First choice by task difficulty</CardTitle>
              </CardHeader>
              <CardContent>
                <dl className="space-y-3 text-[13px]">
                  {CLASSES.filter((name) => data.by_complexity[name]).map((name) => (
                    <div key={name}>
                      <dt className="text-fg">{humanize(name)}</dt>
                      <dd className="text-fg-secondary">
                        {Object.entries(data.by_complexity[name] ?? {})
                          .sort((a, b) => b[1] - a[1])
                          .map(
                            ([id, count]) =>
                              `${data.models.find((m) => m.model_id === id)?.display_name ?? id} (${count})`,
                          )
                          .join(", ")}
                      </dd>
                    </div>
                  ))}
                </dl>
              </CardContent>
            </Card>
          </>
        ) : null}
      </QueryState>
    </div>
  );
}
