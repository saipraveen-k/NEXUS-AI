"use client";

import { agentDetailSchema, roleAtLeast } from "@nexus/shared-types";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft,
  FlaskConical,
  History,
  Loader2,
  Power,
  Settings2,
  TriangleAlert,
} from "lucide-react";
import Link from "next/link";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  agentKeys,
  useAgent,
  useAgentVersions,
  useAiCatalog,
  useOrgHeaders,
} from "@/hooks/use-agents";
import { AgentIcon } from "@/lib/agent-icons";
import { apiRequest } from "@/lib/api/client";
import { formatDateTime } from "@/lib/format";

import { AgentConfigForm } from "./agent-config-form";
import { AgentTestPanel } from "./agent-test-panel";
import { modelName } from "./agents-view";

export function AgentStudio({ agentId }: { agentId: string }) {
  const { organization } = useSession();
  const isAdmin = roleAtLeast(organization.role, "admin");
  const headers = useOrgHeaders();
  const queryClient = useQueryClient();
  const agent = useAgent(agentId);
  const catalog = useAiCatalog();

  const setStatus = useMutation({
    mutationFn: (status: "active" | "disabled") =>
      apiRequest(`/agents/${agentId}`, {
        method: "PATCH",
        body: { status },
        schema: agentDetailSchema,
        headers,
      }),
    onSuccess: async (updated) => {
      queryClient.setQueryData(agentKeys.detail(organization.id, agentId), updated);
      await queryClient.invalidateQueries({ queryKey: agentKeys.all(organization.id) });
    },
  });

  if (agent.isPending || catalog.isPending) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-14" />
        <Skeleton className="h-96" />
      </div>
    );
  }
  if (agent.isError || catalog.isError) {
    const error = agent.error ?? catalog.error;
    return (
      <Card>
        <EmptyState
          icon={TriangleAlert}
          title={error?.message === "Agent not found." ? "Agent not found" : "Couldn't load agent"}
          description={error?.message ?? "Unknown error."}
          action={
            <Button asChild size="sm">
              <Link href="/agents">Back to agents</Link>
            </Button>
          }
          className="min-h-64"
        />
      </Card>
    );
  }

  const data = agent.data;
  const active = data.status === "active";

  return (
    <div className="space-y-5">
      <Link
        href="/agents"
        className="inline-flex items-center gap-1.5 text-xs text-fg-muted hover:text-fg"
      >
        <ArrowLeft className="size-3.5" /> All agents
      </Link>

      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="flex items-start gap-3">
          <span className="flex size-11 shrink-0 items-center justify-center rounded-xl border border-border bg-surface text-accent">
            <AgentIcon name={data.icon} className="size-5" strokeWidth={1.75} />
          </span>
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-xl font-semibold tracking-tight text-fg">{data.name}</h1>
              <Badge tone={active ? "success" : "neutral"}>{active ? "Active" : "Disabled"}</Badge>
              <Badge>Version {data.current_version}</Badge>
            </div>
            <p className="text-sm text-fg-secondary">{data.description}</p>
            <p className="text-xs text-fg-muted">
              {data.config.routing_mode === "adaptive"
                ? "Adaptive model"
                : modelName(catalog.data.models, data.config.model_id)}{" "}
              · {data.config.effort} effort · updated {formatDateTime(data.updated_at)}
            </p>
          </div>
        </div>
        {isAdmin ? (
          <Button
            variant={active ? "secondary" : "primary"}
            onClick={() => setStatus.mutate(active ? "disabled" : "active")}
            disabled={setStatus.isPending}
          >
            {setStatus.isPending ? <Loader2 className="animate-spin" /> : <Power />}
            {active ? "Disable" : "Enable"}
          </Button>
        ) : null}
      </div>
      {setStatus.isError ? <p className="text-xs text-danger">{setStatus.error.message}</p> : null}

      <Tabs defaultValue="configuration">
        <TabsList>
          <TabsTrigger value="configuration">
            <Settings2 /> Configuration
          </TabsTrigger>
          <TabsTrigger value="test">
            <FlaskConical /> Test run
          </TabsTrigger>
          <TabsTrigger value="versions">
            <History /> Versions
          </TabsTrigger>
        </TabsList>
        <TabsContent value="configuration">
          <AgentConfigForm agent={data} catalog={catalog.data} readOnly={!isAdmin} />
        </TabsContent>
        <TabsContent value="test">
          <AgentTestPanel agent={data} provider={catalog.data.provider} canRun={isAdmin} />
        </TabsContent>
        <TabsContent value="versions">
          <VersionHistory agentId={agentId} current={data.current_version} />
        </TabsContent>
      </Tabs>
    </div>
  );
}

function VersionHistory({ agentId, current }: { agentId: string; current: number }) {
  const versions = useAgentVersions(agentId);
  const catalog = useAiCatalog();
  if (versions.isPending) return <Skeleton className="h-40" />;
  if (versions.isError) {
    return (
      <EmptyState
        size="sm"
        icon={TriangleAlert}
        title="Couldn't load versions"
        description={versions.error.message}
      />
    );
  }
  return (
    <Card>
      <ol className="divide-y divide-border">
        {versions.data.map((v) => (
          <li
            key={v.version}
            className="flex flex-col gap-1 px-4 py-3 sm:flex-row sm:items-center sm:gap-4"
          >
            <span className="flex w-40 shrink-0 items-center gap-2 text-[13px] font-medium whitespace-nowrap text-fg">
              Version {v.version}
              {v.version === current ? <Badge tone="accent">Current</Badge> : null}
            </span>
            <span className="min-w-0 flex-1 text-[13px] text-fg-secondary">
              {v.change_note ?? <span className="text-fg-muted">No change note</span>}
              <span className="block text-xs text-fg-muted">
                {modelName(catalog.data?.models, v.model_id)} · {v.effort} effort · {v.tools.length}{" "}
                {v.tools.length === 1 ? "tool" : "tools"} · {v.limits.max_steps} steps max
              </span>
            </span>
            <time dateTime={v.created_at} className="text-xs text-fg-muted tabular">
              {formatDateTime(v.created_at)}
            </time>
          </li>
        ))}
      </ol>
      <p className="border-t border-border px-4 py-2.5 text-xs text-fg-muted">
        Versions are immutable. Saving creates a new version; the database rejects edits to old
        ones.
      </p>
    </Card>
  );
}
