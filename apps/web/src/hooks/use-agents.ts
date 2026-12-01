"use client";

import {
  agentDetailSchema,
  agentSummarySchema,
  agentVersionSchema,
  aiCatalogSchema,
  ORG_HEADER,
} from "@nexus/shared-types";
import { useQuery } from "@tanstack/react-query";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { apiRequest } from "@/lib/api/client";

/** Headers that scope a request to the active organization (verified by the API). */
export function useOrgHeaders(): Record<string, string> {
  const { organization } = useSession();
  return { [ORG_HEADER]: organization.id };
}

export const agentKeys = {
  all: (orgId: string) => ["organizations", orgId, "agents"] as const,
  detail: (orgId: string, id: string) => ["organizations", orgId, "agents", id] as const,
  versions: (orgId: string, id: string) =>
    ["organizations", orgId, "agents", id, "versions"] as const,
};

export function useAiCatalog() {
  return useQuery({
    queryKey: ["ai", "catalog"],
    queryFn: ({ signal }) => apiRequest("/ai/catalog", { schema: aiCatalogSchema, signal }),
    staleTime: 60_000,
  });
}

export function useAgents() {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: agentKeys.all(organization.id),
    queryFn: ({ signal }) =>
      apiRequest("/agents", { schema: z.array(agentSummarySchema), signal, headers }),
  });
}

export function useAgent(agentId: string) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: agentKeys.detail(organization.id, agentId),
    queryFn: ({ signal }) =>
      apiRequest(`/agents/${agentId}`, { schema: agentDetailSchema, signal, headers }),
  });
}

export function useAgentVersions(agentId: string) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: agentKeys.versions(organization.id, agentId),
    queryFn: ({ signal }) =>
      apiRequest(`/agents/${agentId}/versions`, {
        schema: z.array(agentVersionSchema),
        signal,
        headers,
      }),
  });
}
