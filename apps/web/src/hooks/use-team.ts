"use client";

import {
  activityStatsSchema,
  type CreateInvitationInput,
  invitationCreatedSchema,
  invitationSchema,
  type MembershipRole,
  usageSummarySchema,
} from "@nexus/shared-types";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { apiRequest } from "@/lib/api/client";

import { useOrgHeaders } from "./use-agents";

const empty = z.unknown();

export const teamKeys = {
  members: (orgId: string) => ["organizations", orgId, "members"] as const,
  invitations: (orgId: string) => ["organizations", orgId, "invitations"] as const,
  activity: (orgId: string, days: number) => ["organizations", orgId, "activity", days] as const,
  usage: (orgId: string, days: number) => ["organizations", orgId, "usage", days] as const,
};

export function useInvitations(enabled: boolean) {
  const { organization } = useSession();
  return useQuery({
    queryKey: teamKeys.invitations(organization.id),
    queryFn: ({ signal }) =>
      apiRequest(`/organizations/${organization.id}/invitations`, {
        schema: z.array(invitationSchema),
        signal,
      }),
    enabled,
  });
}

export function useCreateInvitation() {
  const { organization } = useSession();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: CreateInvitationInput) =>
      apiRequest(`/organizations/${organization.id}/invitations`, {
        method: "POST",
        body: input,
        schema: invitationCreatedSchema,
      }),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: teamKeys.invitations(organization.id) }),
  });
}

export function useRevokeInvitation() {
  const { organization } = useSession();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/organizations/${organization.id}/invitations/${id}`, {
        method: "DELETE",
        schema: empty,
      }),
    onSettled: () =>
      queryClient.invalidateQueries({ queryKey: teamKeys.invitations(organization.id) }),
  });
}

export function useChangeRole() {
  const { organization } = useSession();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: { userId: string; role: MembershipRole }) =>
      apiRequest(`/organizations/${organization.id}/members/${input.userId}`, {
        method: "PATCH",
        body: { role: input.role },
        schema: empty,
      }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: teamKeys.members(organization.id) }),
  });
}

export function useRemoveMember() {
  const { organization } = useSession();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (userId: string) =>
      apiRequest(`/organizations/${organization.id}/members/${userId}`, {
        method: "DELETE",
        schema: empty,
      }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: teamKeys.members(organization.id) }),
  });
}

export function useActivityStats(days: number) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: teamKeys.activity(organization.id, days),
    queryFn: ({ signal }) =>
      apiRequest(`/activity/stats?days=${days}`, { schema: activityStatsSchema, signal, headers }),
    refetchInterval: 30_000,
  });
}

export function useUsage(days: number) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: teamKeys.usage(organization.id, days),
    queryFn: ({ signal }) =>
      apiRequest(`/usage?days=${days}`, { schema: usageSummarySchema, signal, headers }),
  });
}
