"use client";

import {
  PLAN_RESOURCE_LABELS,
  type PlanCounts,
  planUsageSchema,
  usageShare,
} from "@nexus/shared-types";
import { useQuery } from "@tanstack/react-query";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { FormAlert } from "@/components/ui/field";
import { Skeleton } from "@/components/ui/skeleton";
import { apiRequest } from "@/lib/api/client";
import { cn } from "@/lib/utils";

const RESOURCES: (keyof PlanCounts)[] = [
  "members",
  "agents",
  "workflows",
  "documents",
  "monthly_tokens",
];
const number = new Intl.NumberFormat("en-US");
const day = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" });

/** The organization's plan and what it uses now, counted by the API. */
export function PlanUsageCard() {
  const { organization } = useSession();
  const usage = useQuery({
    queryKey: ["organizations", organization.id, "usage"],
    queryFn: ({ signal }) =>
      apiRequest(`/organizations/${organization.id}/usage`, { schema: planUsageSchema, signal }),
  });
  const data = usage.data;

  return (
    <Card>
      <CardHeader className="flex-col items-start gap-0.5">
        <CardTitle className="flex items-center gap-2">
          Plan and usage {data ? <Badge tone="accent">{data.label}</Badge> : null}
        </CardTitle>
        <CardDescription>
          Limits are enforced when something is created or an agent starts work. Model tokens reset
          on the 1st of each month (UTC).
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {usage.isError ? <FormAlert>{usage.error.message}</FormAlert> : null}
        {!data ? (
          usage.isError ? null : (
            <Skeleton className="h-40" />
          )
        ) : (
          <>
            <ul className="space-y-3">
              {RESOURCES.map((key) => {
                const used = data.used[key];
                const limit = data.limits[key];
                const share = usageShare(used, limit);
                const full = used >= limit;
                return (
                  <li key={key}>
                    <div className="mb-1 flex items-baseline justify-between gap-3 text-[13px]">
                      <span className="text-fg">{PLAN_RESOURCE_LABELS[key]}</span>
                      <span className="flex items-center gap-2 text-fg-secondary tabular-nums">
                        {full ? <Badge tone="warning">Limit reached</Badge> : null}
                        {number.format(used)} of {number.format(limit)}
                      </span>
                    </div>
                    <div
                      className="h-1.5 overflow-hidden rounded-full bg-surface-elevated"
                      role="progressbar"
                      aria-label={PLAN_RESOURCE_LABELS[key]}
                      aria-valuemin={0}
                      aria-valuemax={limit}
                      aria-valuenow={Math.min(used, limit)}
                    >
                      <div
                        className={cn("h-full rounded-full", full ? "bg-warning" : "bg-accent")}
                        style={{ width: `${share * 100}%` }}
                      />
                    </div>
                  </li>
                );
              })}
            </ul>
            <p className="text-xs text-fg-muted">
              Tokens counted since {day.format(new Date(data.period_start))}; the count resets{" "}
              {day.format(new Date(data.period_end))}.{" "}
              {data.billing_connected
                ? null
                : "Online billing isn't connected: to change plan, ask your NEXUS AI operator."}
            </p>
          </>
        )}
      </CardContent>
    </Card>
  );
}
