"use client";

import {
  campaignSchema,
  type CampaignStatus,
  type Channel,
  contentDetailSchema,
  contentSchema,
  type ContentStatus,
  marketingOverviewSchema,
} from "@nexus/shared-types";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { apiRequest } from "@/lib/api/client";

import { useOrgHeaders } from "./use-agents";

export const marketingKeys = {
  root: (orgId: string) => ["organizations", orgId, "marketing"] as const,
  overview: (orgId: string) => ["organizations", orgId, "marketing", "overview"] as const,
  campaigns: (orgId: string) => ["organizations", orgId, "marketing", "campaigns"] as const,
  content: (orgId: string, filters: ContentFilters) =>
    ["organizations", orgId, "marketing", "content", filters] as const,
  contentDetail: (orgId: string, id: string) =>
    ["organizations", orgId, "marketing", "content-detail", id] as const,
};

function useOrgQuery() {
  const { organization } = useSession();
  return { orgId: organization.id, headers: useOrgHeaders() };
}

export function useMarketingOverview() {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: marketingKeys.overview(orgId),
    queryFn: ({ signal }) =>
      apiRequest("/marketing/overview", { schema: marketingOverviewSchema, signal, headers }),
  });
}

export function useCampaigns() {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: marketingKeys.campaigns(orgId),
    queryFn: ({ signal }) =>
      apiRequest("/marketing/campaigns", { schema: z.array(campaignSchema), signal, headers }),
  });
}

export interface ContentFilters {
  campaignId?: string;
  status?: ContentStatus | "";
  channel?: Channel | "";
  /** ISO datetimes, filtering on publication (or scheduled) time. */
  start?: string;
  end?: string;
  q?: string;
}

export function useContentList(filters: ContentFilters) {
  const { orgId, headers } = useOrgQuery();
  const params = new URLSearchParams({ limit: "500" });
  if (filters.campaignId) params.set("campaign_id", filters.campaignId);
  if (filters.status) params.set("status", filters.status);
  if (filters.channel) params.set("channel", filters.channel);
  if (filters.start) params.set("start", filters.start);
  if (filters.end) params.set("end", filters.end);
  if (filters.q?.trim()) params.set("q", filters.q.trim());
  return useQuery({
    queryKey: marketingKeys.content(orgId, filters),
    queryFn: ({ signal }) =>
      apiRequest(`/marketing/content?${params}`, {
        schema: z.array(contentSchema),
        signal,
        headers,
      }),
    placeholderData: keepPreviousData,
  });
}

export function useContentDetail(id: string | null) {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: marketingKeys.contentDetail(orgId, id ?? ""),
    queryFn: ({ signal }) =>
      apiRequest(`/marketing/content/${id}`, { schema: contentDetailSchema, signal, headers }),
    enabled: id !== null,
  });
}

/**
 * A content change moves counts, the calendar and campaign totals: refresh all marketing data.
 * Also after a failure — most are conflicts (someone changed the content), and the person
 * should see the current version, not the one they acted on.
 */
function useMarketingMutation<TInput, TOutput>(
  request: (input: TInput, headers: Record<string, string>) => Promise<TOutput>,
) {
  const { orgId, headers } = useOrgQuery();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: TInput) => request(input, headers),
    onSettled: () => queryClient.invalidateQueries({ queryKey: marketingKeys.root(orgId) }),
  });
}

export interface CampaignInput {
  name: string;
  objective: string;
  status: CampaignStatus;
  start_on: string | null;
  end_on: string | null;
  budget_minor: number | null;
  currency: string;
}

export function useSaveCampaign(campaignId: string | null) {
  return useMarketingMutation((input: CampaignInput, headers) =>
    apiRequest(campaignId ? `/marketing/campaigns/${campaignId}` : "/marketing/campaigns", {
      method: campaignId ? "PATCH" : "POST",
      body: input,
      schema: campaignSchema,
      headers,
    }),
  );
}

export function useDeleteCampaign() {
  return useMarketingMutation((id: string, headers) =>
    apiRequest(`/marketing/campaigns/${id}`, { method: "DELETE", schema: z.unknown(), headers }),
  );
}

export interface ContentInput {
  campaign_id: string | null;
  channel: Channel;
  title: string;
  body: string;
}

export function useSaveContent(contentId: string | null) {
  return useMarketingMutation((input: ContentInput & { status?: "idea" | "draft" }, headers) =>
    apiRequest(contentId ? `/marketing/content/${contentId}` : "/marketing/content", {
      method: contentId ? "PATCH" : "POST",
      body: contentId ? (({ status: _ignored, ...rest }) => rest)(input) : input,
      schema: contentSchema,
      headers,
    }),
  );
}

export type ContentAction =
  | { id: string; action: "submit" | "cancel" }
  | { id: string; action: "review"; approve: boolean; content_hash: string; note: string }
  | { id: string; action: "schedule"; scheduled_for: string | null }
  | { id: string; action: "published"; published_at: string | null; url: string | null };

export function useContentAction() {
  return useMarketingMutation((input: ContentAction, headers) => {
    const { id, action, ...body } = input;
    return apiRequest(`/marketing/content/${id}/${action}`, {
      method: "POST",
      body: action === "submit" || action === "cancel" ? undefined : body,
      schema: contentSchema,
      headers,
    });
  });
}

export function useDeleteContent() {
  return useMarketingMutation((id: string, headers) =>
    apiRequest(`/marketing/content/${id}`, { method: "DELETE", schema: z.unknown(), headers }),
  );
}

export interface ResultInput {
  period_start: string;
  period_end: string;
  impressions: number | null;
  clicks: number | null;
  conversions: number | null;
  spend_minor: number | null;
  currency: string;
  source: string;
  note: string;
}

export function useAddResult(contentId: string) {
  return useMarketingMutation((input: ResultInput, headers) =>
    apiRequest(`/marketing/content/${contentId}/results`, {
      method: "POST",
      body: input,
      schema: contentDetailSchema,
      headers,
    }),
  );
}

export function useDeleteResult() {
  return useMarketingMutation((id: string, headers) =>
    apiRequest(`/marketing/results/${id}`, { method: "DELETE", schema: z.unknown(), headers }),
  );
}
