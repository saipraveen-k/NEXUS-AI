"use client";

import {
  type AgentTemplate,
  agentDetailSchema,
  type ModelInfo,
  roleAtLeast,
} from "@nexus/shared-types";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Bot, Check, ChevronRight, Loader2, Plus, TriangleAlert } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { FormAlert } from "@/components/ui/field";
import { Skeleton } from "@/components/ui/skeleton";
import { agentKeys, useAgents, useAiCatalog, useOrgHeaders } from "@/hooks/use-agents";
import { AgentIcon } from "@/lib/agent-icons";
import { apiRequest } from "@/lib/api/client";
import { cn } from "@/lib/utils";

import { AiConnection } from "./ai-connection";
import { IndustryPacks } from "./industry-packs";

export function modelName(models: ModelInfo[] | undefined, id: string): string {
  return models?.find((m) => m.id === id)?.display_name ?? id;
}

export function AgentsView() {
  const { organization } = useSession();
  const isAdmin = roleAtLeast(organization.role, "admin");
  const catalog = useAiCatalog();
  const agents = useAgents();

  return (
    <div className="space-y-4">
      {catalog.data ? (
        <AiConnection summary={catalog.data.provider} providers={catalog.data.providers} />
      ) : (
        <Skeleton className="h-20" />
      )}

      <Card>
        <CardHeader>
          <div>
            <CardTitle>Your agents</CardTitle>
            <CardDescription>
              Each agent has versioned instructions, a model, an allowlist of tools and execution
              limits.
            </CardDescription>
          </div>
        </CardHeader>
        {agents.isPending ? (
          <div className="space-y-2 px-4 pb-4">
            {[0, 1].map((i) => (
              <Skeleton key={i} className="h-14" />
            ))}
          </div>
        ) : agents.isError ? (
          <EmptyState
            size="sm"
            icon={TriangleAlert}
            title="Couldn't load agents"
            description={agents.error.message}
          />
        ) : agents.data.length === 0 ? (
          <EmptyState
            size="sm"
            icon={Bot}
            title="No agents yet"
            description={
              isAdmin
                ? "Add one of the built-in agents below. You can change everything about it afterwards."
                : "An admin or owner can add agents to this organization."
            }
          />
        ) : (
          <ul className="divide-y divide-border border-t border-border">
            {agents.data.map((agent) => {
              return (
                <li key={agent.id}>
                  <Link
                    href={`/agents/${agent.id}`}
                    className="group flex items-center gap-3 px-4 py-3 transition-colors outline-none hover:bg-surface-hover focus-visible:bg-surface-hover"
                  >
                    <span
                      className={cn(
                        "flex size-9 shrink-0 items-center justify-center rounded-lg border border-border bg-bg-subtle",
                        agent.status === "active" ? "text-accent" : "text-fg-muted",
                      )}
                    >
                      <AgentIcon name={agent.icon} className="size-4" strokeWidth={1.75} />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="flex items-center gap-2 text-[13px] font-medium text-fg">
                        {agent.name}
                        {agent.status === "disabled" ? <Badge>Disabled</Badge> : null}
                      </span>
                      <span className="block truncate text-xs text-fg-muted">
                        {agent.description || "No description"}
                      </span>
                    </span>
                    <span className="hidden text-right text-xs text-fg-secondary md:block">
                      {agent.routing_mode === "adaptive"
                        ? "Adaptive model"
                        : modelName(catalog.data?.models, agent.model_id)}
                      <span className="block text-fg-muted">
                        v{agent.current_version} · {agent.tool_count}{" "}
                        {agent.tool_count === 1 ? "tool" : "tools"} · {agent.effort} effort
                      </span>
                    </span>
                    <ChevronRight className="size-4 text-fg-muted transition-transform group-hover:translate-x-0.5" />
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </Card>

      <IndustryPacks canApply={isAdmin} />

      {catalog.data ? (
        <TemplateGallery
          templates={catalog.data.templates}
          addedTypes={new Set(agents.data?.map((a) => a.agent_type) ?? [])}
          canAdd={isAdmin}
        />
      ) : null}
    </div>
  );
}

function TemplateGallery({
  templates,
  addedTypes,
  canAdd,
}: {
  templates: AgentTemplate[];
  addedTypes: Set<string>;
  canAdd: boolean;
}) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  const queryClient = useQueryClient();
  const router = useRouter();

  const add = useMutation({
    mutationFn: (template: AgentTemplate) =>
      apiRequest("/agents/from-template", {
        method: "POST",
        body: { agent_type: template.agent_type },
        schema: agentDetailSchema,
        headers,
      }),
    onSuccess: async (agent) => {
      await queryClient.invalidateQueries({ queryKey: agentKeys.all(organization.id) });
      router.push(`/agents/${agent.id}`);
    },
  });

  return (
    <section aria-labelledby="templates-heading" className="space-y-3">
      <div>
        <h2 id="templates-heading" className="text-sm font-medium text-fg">
          Built-in agents
        </h2>
        <p className="text-xs text-fg-muted">
          Starting configurations for the ten NEXUS AI roles. Adding one creates an editable copy in
          this organization.
        </p>
      </div>
      {add.isError ? <FormAlert>{add.error.message}</FormAlert> : null}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {templates.map((template) => {
          const added = addedTypes.has(template.agent_type);
          const pending = add.isPending && add.variables?.agent_type === template.agent_type;
          return (
            <Card key={template.agent_type} className="flex flex-col gap-3 p-4">
              <div className="flex items-start justify-between gap-3">
                <span className="flex size-9 items-center justify-center rounded-lg border border-border bg-bg-subtle text-accent">
                  <AgentIcon name={template.icon} className="size-4" strokeWidth={1.75} />
                </span>
                {canAdd ? (
                  <Button
                    size="sm"
                    variant={added ? "ghost" : "secondary"}
                    disabled={added || add.isPending}
                    onClick={() => add.mutate(template)}
                    aria-label={added ? `${template.name} added` : `Add ${template.name}`}
                  >
                    {pending ? <Loader2 className="animate-spin" /> : added ? <Check /> : <Plus />}
                    {added ? "Added" : "Add"}
                  </Button>
                ) : null}
              </div>
              <div className="space-y-1">
                <p className="text-[13px] font-medium text-fg">{template.name}</p>
                <p className="text-xs leading-relaxed text-fg-muted">{template.description}</p>
              </div>
              <ul className="mt-auto space-y-1">
                {template.responsibilities.slice(0, 3).map((r) => (
                  <li key={r} className="flex gap-2 text-xs text-fg-secondary">
                    <span
                      aria-hidden
                      className="mt-[7px] size-1 shrink-0 rounded-full bg-fg-muted"
                    />
                    {r}
                  </li>
                ))}
              </ul>
              {template.notes.length > 0 ? (
                <p className="text-[11px] text-fg-muted italic">{template.notes[0]}</p>
              ) : null}
            </Card>
          );
        })}
      </div>
    </section>
  );
}
