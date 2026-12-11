"use client";

import {
  type IntelligenceStatus,
  intelligenceStatusSchema,
  registryModelSchema,
  routingDecisionDetailSchema,
  routingDecisionPageSchema,
  routingMetricsSchema,
  type RoutingPolicy,
  type RoutingPolicyChanges,
  routingPolicySchema,
  routingPreviewSchema,
  type RoutingTrigger,
} from "@nexus/shared-types";
import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { useOrgHeaders } from "@/hooks/use-agents";
import { apiRequest } from "@/lib/api/client";

const BASE = "/ai/intelligence";
const keyFor = (orgId: string, ...rest: unknown[]) => [
  "organizations",
  orgId,
  "intelligence",
  ...rest,
];

function useIntelligenceQuery<T>(path: string, schema: z.ZodType<T>, enabled = true) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: keyFor(organization.id, path),
    queryFn: ({ signal }) => apiRequest(`${BASE}${path}`, { schema, signal, headers }),
    enabled,
  });
}

export const useIntelligenceStatus = () =>
  useIntelligenceQuery<IntelligenceStatus>("/status", intelligenceStatusSchema);

export const useModelRegistry = () => useIntelligenceQuery("/models", z.array(registryModelSchema));

export const useRoutingMetrics = (days: number) =>
  useIntelligenceQuery(`/metrics?days=${days}`, routingMetricsSchema);

export const useRoutingDecision = (id: string | null) =>
  useIntelligenceQuery(`/decisions/${id}`, routingDecisionDetailSchema, id !== null);

export function useRoutingDecisions(filter: { trigger?: RoutingTrigger; modelId?: string }) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useInfiniteQuery({
    queryKey: keyFor(organization.id, "decisions", filter),
    initialPageParam: null as string | null,
    queryFn: ({ signal, pageParam }) => {
      const query = new URLSearchParams();
      if (filter.trigger) query.set("trigger", filter.trigger);
      if (filter.modelId) query.set("model_id", filter.modelId);
      if (pageParam) query.set("before", pageParam);
      return apiRequest(`${BASE}/decisions?${query}`, {
        schema: routingDecisionPageSchema,
        signal,
        headers,
      });
    },
    getNextPageParam: (page) => page.next_before,
  });
}

/** Saves settings to the active policy, or creates the first one. */
export function useSavePolicy(policy: RoutingPolicy | null) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (changes: RoutingPolicyChanges) =>
      policy
        ? apiRequest(`${BASE}/policies/${policy.id}`, {
            method: "PATCH",
            body: { expected_version: policy.version, changes },
            schema: routingPolicySchema,
            headers,
          })
        : apiRequest(`${BASE}/policies`, {
            method: "POST",
            body: changes,
            schema: routingPolicySchema,
            headers,
          }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: keyFor(organization.id) }),
  });
}

export type SavePolicy = ReturnType<typeof useSavePolicy>;

export function useRoutingPreview() {
  const headers = useOrgHeaders();
  return useMutation({
    mutationFn: (body: { input: string; agent_id: string | null }) =>
      apiRequest(`${BASE}/preview`, {
        method: "POST",
        body,
        schema: routingPreviewSchema,
        headers,
      }),
  });
}
