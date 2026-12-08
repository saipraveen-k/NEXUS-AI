"use client";

import { type ProviderStatus, providerStatusSchema, roleAtLeast } from "@nexus/shared-types";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Loader2, PlugZap, RefreshCw } from "lucide-react";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { useOrgHeaders } from "@/hooks/use-agents";
import { apiRequest } from "@/lib/api/client";
import { formatRelative } from "@/lib/format";

function statusBadge(status: ProviderStatus) {
  if (!status.configured) return <Badge tone="warning">Not connected</Badge>;
  if (status.reachable === true) return <Badge tone="success">Connected</Badge>;
  if (status.reachable === false) return <Badge tone="danger">Connection failed</Badge>;
  return <Badge>Not checked</Badge>;
}

/** Honest Claude connection status. The key lives on the API server, never in the browser. */
export function ClaudeConnection({ status }: { status: ProviderStatus }) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  const queryClient = useQueryClient();
  const canCheck = roleAtLeast(organization.role, "admin") && status.configured;

  const check = useMutation({
    mutationFn: () =>
      apiRequest("/ai/provider/check", { method: "POST", schema: providerStatusSchema, headers }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["ai", "catalog"] }),
  });
  const shown = check.data ?? status;

  return (
    <Card className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-start gap-3">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-lg border border-border bg-bg-subtle text-accent">
          <PlugZap className="size-4" strokeWidth={1.75} />
        </span>
        <div className="space-y-0.5">
          <p className="flex flex-wrap items-center gap-2 text-sm font-medium text-fg">
            Claude by Anthropic {statusBadge(shown)}
          </p>
          <p className="text-xs text-fg-muted">
            {shown.configured ? (
              <>
                {shown.detail}
                {shown.checked_at ? ` Checked ${formatRelative(shown.checked_at)}.` : null}
              </>
            ) : (
              <>
                Agents can be configured now. To run them, set{" "}
                <code className="rounded-sm bg-bg-subtle px-1 font-mono text-[11px] text-fg">
                  ANTHROPIC_API_KEY
                </code>{" "}
                in the API server&apos;s environment and restart it. The key never reaches the
                browser.
              </>
            )}
          </p>
          {check.isError ? <p className="text-xs text-danger">{check.error.message}</p> : null}
        </div>
      </div>
      {canCheck ? (
        <Button size="sm" onClick={() => check.mutate()} disabled={check.isPending}>
          {check.isPending ? <Loader2 className="animate-spin" /> : <RefreshCw />}
          Check connection
        </Button>
      ) : null}
    </Card>
  );
}
