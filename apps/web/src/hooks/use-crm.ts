"use client";

import {
  type ContactStage,
  contactDetailSchema,
  contactPageSchema,
  contactSchema,
  dealSchema,
  type DealStage,
  followUpSchema,
  type InteractionKind,
  interactionSchema,
  pipelineSummarySchema,
  type ReferralDirection,
  referralSchema,
  type ReferralStatus,
  referralSummarySchema,
} from "@nexus/shared-types";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { apiRequest } from "@/lib/api/client";

import { useOrgHeaders } from "./use-agents";

export const crmKeys = {
  root: (orgId: string) => ["organizations", orgId, "crm"] as const,
  contacts: (orgId: string, q: string, stage: string) =>
    ["organizations", orgId, "crm", "contacts", q, stage] as const,
  contact: (orgId: string, id: string) => ["organizations", orgId, "crm", "contact", id] as const,
  deals: (orgId: string) => ["organizations", orgId, "crm", "deals"] as const,
  pipeline: (orgId: string) => ["organizations", orgId, "crm", "pipeline"] as const,
  referrals: (orgId: string) => ["organizations", orgId, "crm", "referrals"] as const,
  referralSummary: (orgId: string) => ["organizations", orgId, "crm", "referral-summary"] as const,
  followUps: (orgId: string, days: number) =>
    ["organizations", orgId, "crm", "follow-ups", days] as const,
};

function useOrgQuery() {
  const { organization } = useSession();
  return { orgId: organization.id, headers: useOrgHeaders() };
}

export function useContacts({ q = "", stage = "" }: { q?: string; stage?: ContactStage | "" }) {
  const { orgId, headers } = useOrgQuery();
  const params = new URLSearchParams({ limit: "200" });
  if (q.trim()) params.set("q", q.trim());
  if (stage) params.set("stage", stage);
  return useQuery({
    queryKey: crmKeys.contacts(orgId, q.trim(), stage),
    queryFn: ({ signal }) =>
      apiRequest(`/crm/contacts?${params}`, { schema: contactPageSchema, signal, headers }),
    placeholderData: keepPreviousData,
  });
}

export function useContact(id: string | null) {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: crmKeys.contact(orgId, id ?? ""),
    enabled: id !== null,
    queryFn: ({ signal }) =>
      apiRequest(`/crm/contacts/${id}`, { schema: contactDetailSchema, signal, headers }),
  });
}

export function useDeals() {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: crmKeys.deals(orgId),
    queryFn: ({ signal }) =>
      apiRequest("/crm/deals?limit=500", { schema: z.array(dealSchema), signal, headers }),
  });
}

export function usePipeline() {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: crmKeys.pipeline(orgId),
    queryFn: ({ signal }) =>
      apiRequest("/crm/pipeline", { schema: pipelineSummarySchema, signal, headers }),
  });
}

export function useReferrals() {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: crmKeys.referrals(orgId),
    queryFn: ({ signal }) =>
      apiRequest("/crm/referrals?limit=500", { schema: z.array(referralSchema), signal, headers }),
  });
}

export function useReferralSummary() {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: crmKeys.referralSummary(orgId),
    queryFn: ({ signal }) =>
      apiRequest("/crm/referrals/summary", { schema: referralSummarySchema, signal, headers }),
  });
}

export function useFollowUps(withinDays = 7) {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: crmKeys.followUps(orgId, withinDays),
    queryFn: ({ signal }) =>
      apiRequest(`/crm/follow-ups?within_days=${withinDays}`, {
        schema: z.array(followUpSchema),
        signal,
        headers,
      }),
  });
}

/** Any CRM write can change contacts, deals, totals and follow-ups: refresh them all. */
function useCrmMutation<TInput, TOutput>(
  request: (input: TInput, headers: Record<string, string>) => Promise<TOutput>,
) {
  const { orgId, headers } = useOrgQuery();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: TInput) => request(input, headers),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: crmKeys.root(orgId) }),
  });
}

export interface ContactInput {
  full_name: string;
  email: string | null;
  phone: string | null;
  company: string | null;
  job_title: string | null;
  stage: ContactStage;
  source: string;
  notes: string;
  next_follow_up_on: string | null;
}

export function useSaveContact(contactId: string | null) {
  return useCrmMutation((input: Partial<ContactInput>, headers) =>
    apiRequest(contactId ? `/crm/contacts/${contactId}` : "/crm/contacts", {
      method: contactId ? "PATCH" : "POST",
      body: input,
      schema: contactSchema,
      headers,
    }),
  );
}

export function useDeleteContact() {
  return useCrmMutation((id: string, headers) =>
    apiRequest(`/crm/contacts/${id}`, { method: "DELETE", schema: z.unknown(), headers }),
  );
}

export function useLogInteraction(contactId: string) {
  return useCrmMutation((input: { kind: InteractionKind; summary: string }, headers) =>
    apiRequest(`/crm/contacts/${contactId}/interactions`, {
      method: "POST",
      body: input,
      schema: interactionSchema,
      headers,
    }),
  );
}

export interface DealInput {
  contact_id: string;
  title: string;
  stage: DealStage;
  amount_minor: number | null;
  currency: string;
  expected_close_on: string | null;
}

export function useSaveDeal(dealId: string | null) {
  return useCrmMutation((input: Partial<DealInput> & { lost_reason?: string }, headers) => {
    const body = dealId ? (({ contact_id: _ignored, ...rest }) => rest)(input) : input;
    return apiRequest(dealId ? `/crm/deals/${dealId}` : "/crm/deals", {
      method: dealId ? "PATCH" : "POST",
      body,
      schema: dealSchema,
      headers,
    });
  });
}

export function useDeleteDeal() {
  return useCrmMutation((id: string, headers) =>
    apiRequest(`/crm/deals/${id}`, { method: "DELETE", schema: z.unknown(), headers }),
  );
}

export interface ReferralInput {
  direction: ReferralDirection;
  partner_contact_id: string;
  referred_contact_id: string;
  chapter: string | null;
  status: ReferralStatus;
  amount_minor: number | null;
  currency: string;
  referred_on: string;
  notes: string;
}

export function useCreateReferral() {
  return useCrmMutation((input: ReferralInput, headers) =>
    apiRequest("/crm/referrals", { method: "POST", body: input, schema: referralSchema, headers }),
  );
}

export function useUpdateReferral() {
  return useCrmMutation(
    (
      {
        id,
        ...input
      }: { id: string; status?: ReferralStatus; amount_minor?: number | null; currency?: string },
      headers,
    ) =>
      apiRequest(`/crm/referrals/${id}`, {
        method: "PATCH",
        body: input,
        schema: referralSchema,
        headers,
      }),
  );
}

export function useDeleteReferral() {
  return useCrmMutation((id: string, headers) =>
    apiRequest(`/crm/referrals/${id}`, { method: "DELETE", schema: z.unknown(), headers }),
  );
}
