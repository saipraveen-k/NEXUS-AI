"use client";

import {
  conversationSchema,
  runEventSchema,
  type Task,
  taskDetailSchema,
  taskPageSchema,
  taskSchema,
  TERMINAL_TASK_STATUSES,
} from "@nexus/shared-types";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { apiRequest } from "@/lib/api/client";

import { useOrgHeaders } from "./use-agents";

const POLL_MS = 1500;

export const taskStatsSchema = z.object({
  queued: z.number().int(),
  running: z.number().int(),
  succeeded: z.number().int(),
  failed: z.number().int(),
  cancelled: z.number().int(),
});

export const taskKeys = {
  root: (orgId: string) => ["organizations", orgId, "tasks"] as const,
  list: (orgId: string, filter: string) =>
    ["organizations", orgId, "tasks", "list", filter] as const,
  conversation: (orgId: string, id: string) =>
    ["organizations", orgId, "tasks", "conversation", id] as const,
  conversations: (orgId: string) => ["organizations", orgId, "tasks", "conversations"] as const,
  detail: (orgId: string, id: string) => ["organizations", orgId, "tasks", "detail", id] as const,
  timeline: (orgId: string, id: string) =>
    ["organizations", orgId, "tasks", "timeline", id] as const,
  stats: (orgId: string) => ["organizations", orgId, "tasks", "stats"] as const,
};

export function isActive(task: Pick<Task, "status">): boolean {
  return !TERMINAL_TASK_STATUSES.includes(task.status);
}

export function useTaskStats() {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: taskKeys.stats(organization.id),
    queryFn: ({ signal }) =>
      apiRequest("/tasks/stats", { schema: taskStatsSchema, signal, headers }),
    refetchInterval: (query) =>
      query.state.data && query.state.data.running + query.state.data.queued > 0 ? 3000 : 30_000,
  });
}

export function useTasks(status: string | null) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: taskKeys.list(organization.id, status ?? "all"),
    queryFn: ({ signal }) => {
      const params = new URLSearchParams({ limit: "50" });
      if (status) params.set("status", status);
      return apiRequest(`/tasks?${params}`, { schema: taskPageSchema, signal, headers });
    },
    refetchInterval: (query) => (query.state.data?.items.some(isActive) ? 3000 : false),
  });
}

export function useConversations() {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: taskKeys.conversations(organization.id),
    queryFn: ({ signal }) =>
      apiRequest("/tasks/conversations", { schema: z.array(conversationSchema), signal, headers }),
    refetchInterval: (query) =>
      query.state.data?.some((c) => !TERMINAL_TASK_STATUSES.includes(c.last_status)) ? 3000 : false,
  });
}

/** Tasks of one conversation, oldest first. Polls while any is still running. */
export function useConversation(conversationId: string | null) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: taskKeys.conversation(organization.id, conversationId ?? "none"),
    enabled: conversationId !== null,
    queryFn: async ({ signal }) => {
      const page = await apiRequest(`/tasks?conversation_id=${conversationId}&limit=100`, {
        schema: taskPageSchema,
        signal,
        headers,
      });
      return [...page.items].reverse();
    },
    refetchInterval: (query) => (query.state.data?.some(isActive) ? POLL_MS : false),
  });
}

export function useTaskDetail(taskId: string, active: boolean) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: taskKeys.detail(organization.id, taskId),
    queryFn: ({ signal }) =>
      apiRequest(`/tasks/${taskId}`, { schema: taskDetailSchema, signal, headers }),
    refetchInterval: active ? POLL_MS : false,
  });
}

export function useTimeline(taskId: string, active: boolean, enabled: boolean) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: taskKeys.timeline(organization.id, taskId),
    enabled,
    queryFn: ({ signal }) =>
      apiRequest(`/tasks/${taskId}/timeline`, { schema: z.array(runEventSchema), signal, headers }),
    refetchInterval: active ? POLL_MS : false,
  });
}

export function useSubmitTask() {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { input: string; agent_id?: string; follow_up_of?: string }) =>
      apiRequest("/tasks", { method: "POST", body, schema: taskSchema, headers }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: taskKeys.root(organization.id) }),
  });
}

export function useTaskAction(action: "cancel" | "retry") {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (taskId: string) =>
      apiRequest(`/tasks/${taskId}/${action}`, { method: "POST", schema: taskSchema, headers }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: taskKeys.root(organization.id) }),
  });
}
