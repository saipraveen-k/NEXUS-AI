"use client";

import {
  type WorkflowInput,
  type WorkflowStatus,
  workflowRunDetailSchema,
  workflowRunSchema,
  workflowSchema,
} from "@nexus/shared-types";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { apiRequest } from "@/lib/api/client";

import { useOrgHeaders } from "./use-agents";

const POLL_MS = 2_000;

export const workflowKeys = {
  root: (orgId: string) => ["organizations", orgId, "workflows"] as const,
  list: (orgId: string) => ["organizations", orgId, "workflows", "list"] as const,
  runs: (orgId: string, workflowId: string | null) =>
    ["organizations", orgId, "workflows", "runs", workflowId ?? "all"] as const,
  run: (orgId: string, runId: string) =>
    ["organizations", orgId, "workflows", "run", runId] as const,
};

export function useWorkflows() {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: workflowKeys.list(organization.id),
    queryFn: ({ signal }) =>
      apiRequest("/workflows", { schema: z.array(workflowSchema), signal, headers }),
  });
}

export function useWorkflowRuns(workflowId: string | null) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: workflowKeys.runs(organization.id, workflowId),
    queryFn: ({ signal }) =>
      apiRequest(workflowId ? `/workflow-runs?workflow_id=${workflowId}` : "/workflow-runs", {
        schema: z.array(workflowRunSchema),
        signal,
        headers,
      }),
    refetchInterval: (query) =>
      query.state.data?.some((r) => r.status === "running") ? POLL_MS : false,
  });
}

export function useWorkflowRun(runId: string | null) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: workflowKeys.run(organization.id, runId ?? ""),
    enabled: runId !== null,
    queryFn: ({ signal }) =>
      apiRequest(`/workflow-runs/${runId}`, { schema: workflowRunDetailSchema, signal, headers }),
    refetchInterval: (query) => (query.state.data?.status === "running" ? POLL_MS : false),
  });
}

function useInvalidate() {
  const { organization } = useSession();
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries({ queryKey: workflowKeys.root(organization.id) });
}

export function useSaveWorkflow(workflowId: string | null) {
  const headers = useOrgHeaders();
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (input: WorkflowInput) =>
      apiRequest(workflowId ? `/workflows/${workflowId}` : "/workflows", {
        method: workflowId ? "PATCH" : "POST",
        body: {
          ...input,
          steps: input.steps.map((s) => ({
            ...s,
            condition: s.condition.kind === "always" ? { kind: "always" } : s.condition,
          })),
        },
        schema: workflowSchema,
        headers,
      }),
    onSuccess: invalidate,
  });
}

export function useSetWorkflowStatus() {
  const headers = useOrgHeaders();
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: ({ id, status }: { id: string; status: WorkflowStatus }) =>
      apiRequest(`/workflows/${id}`, {
        method: "PATCH",
        body: { status },
        schema: workflowSchema,
        headers,
      }),
    onSuccess: invalidate,
  });
}

export function useDeleteWorkflow() {
  const headers = useOrgHeaders();
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/workflows/${id}`, { method: "DELETE", schema: z.unknown(), headers }),
    onSuccess: invalidate,
  });
}

export function useRotateHook() {
  const headers = useOrgHeaders();
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/workflows/${id}/hook-token`, {
        method: "POST",
        schema: workflowSchema,
        headers,
      }),
    onSuccess: invalidate,
  });
}

export function useStartWorkflowRun() {
  const headers = useOrgHeaders();
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/workflows/${id}/runs`, {
        method: "POST",
        schema: workflowRunSchema,
        headers,
      }),
    onSuccess: invalidate,
  });
}

export function useCancelWorkflowRun() {
  const headers = useOrgHeaders();
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (runId: string) =>
      apiRequest(`/workflow-runs/${runId}/cancel`, {
        method: "POST",
        schema: workflowRunSchema,
        headers,
      }),
    onSuccess: invalidate,
  });
}
