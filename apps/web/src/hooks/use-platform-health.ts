"use client";

import { readinessResponseSchema, type ReadinessResponse } from "@nexus/shared-types";
import { useQuery } from "@tanstack/react-query";

import { apiRequest } from "@/lib/api/client";

export const platformHealthQueryKey = ["platform", "health", "ready"] as const;

/** Live readiness of the API and its dependencies. 503 is a valid, informative response. */
export function usePlatformHealth() {
  return useQuery<ReadinessResponse>({
    queryKey: platformHealthQueryKey,
    queryFn: ({ signal }) =>
      apiRequest("/health/ready", {
        schema: readinessResponseSchema,
        acceptStatuses: [503],
        signal,
      }),
    refetchInterval: 30_000,
  });
}
