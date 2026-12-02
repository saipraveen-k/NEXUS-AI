"use client";

import { approvalCountsSchema, approvalSchema } from "@nexus/shared-types";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { apiRequest } from "@/lib/api/client";

import { useOrgHeaders } from "./use-agents";

export const approvalKeys = {
  root: (orgId: string) => ["organizations", orgId, "approvals"] as const,
  list: (orgId: string, status: string) => ["organizations", orgId, "approvals", status] as const,
  counts: (orgId: string) => ["organizations", orgId, "approvals", "counts"] as const,
};

export function useApprovals(status: "pending" | "all") {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: approvalKeys.list(organization.id, status),
    queryFn: ({ signal }) =>
      apiRequest(`/approvals?status=${status}&limit=100`, {
        schema: z.array(approvalSchema),
        signal,
        headers,
      }),
    refetchInterval: 15_000,
  });
}

export function usePendingApprovalCount() {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: approvalKeys.counts(organization.id),
    queryFn: ({ signal }) =>
      apiRequest("/approvals/counts", { schema: approvalCountsSchema, signal, headers }),
    refetchInterval: 15_000,
  });
}

export function useApprovalDecision() {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: {
      id: string;
      decision: "approve" | "reject";
      payloadHash: string;
      note?: string;
    }) =>
      apiRequest(`/approvals/${input.id}/${input.decision}`, {
        method: "POST",
        body:
          input.decision === "approve"
            ? { payload_hash: input.payloadHash, ...(input.note ? { note: input.note } : {}) }
            : { ...(input.note ? { note: input.note } : {}) },
        schema: approvalSchema,
        headers,
      }),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: approvalKeys.root(organization.id) }),
  });
}
