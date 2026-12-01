"use client";

import type { ComponentHealth } from "@nexus/shared-types";
import { RefreshCw, ServerCrash } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { StatusDot } from "@/components/ui/status-dot";
import { usePlatformHealth } from "@/hooks/use-platform-health";
import { ApiError } from "@/lib/api/client";
import { cn } from "@/lib/utils";

const COMPONENT_LABELS: Record<string, string> = {
  postgres: "PostgreSQL",
  pgvector: "pgvector",
  redis: "Redis",
};

/** Live platform readiness, read from GET /api/v1/health/ready. */
export function PlatformStatus() {
  const { data, error, isPending, isFetching, refetch } = usePlatformHealth();

  const badge = isPending ? null : error ? (
    <Badge tone="danger">Unreachable</Badge>
  ) : data.status === "ready" ? (
    <Badge tone="success">Operational</Badge>
  ) : (
    <Badge tone="warning">Degraded</Badge>
  );

  return (
    <Card aria-busy={isPending}>
      <CardHeader>
        <div className="flex items-center gap-2">
          <CardTitle>Platform status</CardTitle>
          {badge}
        </div>
        <Button
          variant="ghost"
          size="icon-sm"
          onClick={() => void refetch()}
          disabled={isFetching}
          aria-label="Re-check platform status"
        >
          <RefreshCw className={cn(isFetching && "animate-spin")} />
        </Button>
      </CardHeader>
      <CardContent>
        {isPending ? (
          <div className="space-y-2.5 pt-1" aria-label="Checking platform status">
            {[0, 1, 2, 3].map((i) => (
              <Skeleton key={i} className="h-5" />
            ))}
          </div>
        ) : error ? (
          <EmptyState
            size="sm"
            icon={ServerCrash}
            title="API unreachable"
            description={
              error instanceof ApiError && error.status !== 0
                ? `${error.message} Start the API and try again.`
                : "Could not reach the NEXUS AI API. Check that it is running."
            }
          />
        ) : (
          <ul className="divide-y divide-border">
            <StatusRow name="API" status="ok" detail="Responding" />
            {data.components.map((component) => (
              <ComponentRow key={component.name} component={component} />
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  );
}

function ComponentRow({ component }: { component: ComponentHealth }) {
  const parts = [
    component.version ? `v${component.version}` : null,
    component.latency_ms !== null ? `${component.latency_ms.toFixed(0)} ms` : null,
  ].filter(Boolean);
  return (
    <StatusRow
      name={COMPONENT_LABELS[component.name] ?? component.name}
      status={component.status}
      detail={
        component.status === "ok"
          ? parts.join(" · ") || "Healthy"
          : (component.detail ?? "Unavailable")
      }
    />
  );
}

function StatusRow({
  name,
  status,
  detail,
}: {
  name: string;
  status: "ok" | "error";
  detail: string;
}) {
  if (status === "error") {
    // Failures get their own line so the explanation is never truncated.
    return (
      <li className="py-2 text-[13px]">
        <span className="flex items-center gap-2.5 text-fg">
          <StatusDot tone="danger" />
          {name}
          <span className="ml-auto text-xs text-danger">Failing</span>
        </span>
        <p className="mt-0.5 pl-[18px] text-xs leading-relaxed text-fg-muted">{detail}</p>
      </li>
    );
  }
  return (
    <li className="flex items-center justify-between gap-3 py-2 text-[13px]">
      <span className="flex items-center gap-2.5 text-fg">
        <StatusDot tone="success" />
        {name}
      </span>
      <span className="truncate text-right text-xs text-fg-muted tabular" title={detail}>
        {detail}
      </span>
    </li>
  );
}
