"use client";

import { operationsOverviewSchema } from "@nexus/shared-types";
import { keepPreviousData, useQuery } from "@tanstack/react-query";

import { useSession } from "@/components/providers/session-provider";
import { apiRequest } from "@/lib/api/client";

import { useOrgHeaders } from "./use-agents";

export const operationsKeys = {
  overview: (orgId: string, days: number) =>
    ["organizations", orgId, "operations", "overview", days] as const,
};

/** Measured operations health for the last `days` days. Read-only. */
export function useOperationsOverview(days: number) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: operationsKeys.overview(organization.id, days),
    queryFn: ({ signal }) =>
      apiRequest(`/operations/overview?days=${days}`, {
        schema: operationsOverviewSchema,
        signal,
        headers,
      }),
    placeholderData: keepPreviousData,
    refetchInterval: 60_000,
  });
}
