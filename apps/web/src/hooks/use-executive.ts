"use client";

import {
  executiveOverviewSchema,
  executiveReportDetailSchema,
  executiveReportSchema,
  type ReportCreate,
  reportInProgress,
} from "@nexus/shared-types";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { apiRequest } from "@/lib/api/client";

import { useOrgHeaders } from "./use-agents";

export interface Period {
  start: string;
  end: string;
}

export const executiveKeys = {
  root: (orgId: string) => ["organizations", orgId, "executive"] as const,
  overview: (orgId: string, period: Period) =>
    ["organizations", orgId, "executive", "overview", period] as const,
  reports: (orgId: string) => ["organizations", orgId, "executive", "reports"] as const,
  report: (orgId: string, id: string) =>
    ["organizations", orgId, "executive", "report", id] as const,
};

function useOrgQuery() {
  const { organization } = useSession();
  return { orgId: organization.id, headers: useOrgHeaders() };
}

/** Exact figures and rule-based risks for the period. Read-only. */
export function useExecutiveOverview(period: Period) {
  const { orgId, headers } = useOrgQuery();
  const params = new URLSearchParams({ start: period.start, end: period.end });
  return useQuery({
    queryKey: executiveKeys.overview(orgId, period),
    queryFn: ({ signal }) =>
      apiRequest(`/executive/overview?${params}`, {
        schema: executiveOverviewSchema,
        signal,
        headers,
      }),
    placeholderData: keepPreviousData,
  });
}

/** Saved briefings; polls while any is still being written. */
export function useExecutiveReports() {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: executiveKeys.reports(orgId),
    queryFn: ({ signal }) =>
      apiRequest("/executive/reports", {
        schema: z.array(executiveReportSchema),
        signal,
        headers,
      }),
    refetchInterval: (query) =>
      query.state.data?.some((r) => reportInProgress(r.status)) ? 3_000 : false,
  });
}

export function useExecutiveReport(id: string | null) {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: executiveKeys.report(orgId, id ?? ""),
    queryFn: ({ signal }) =>
      apiRequest(`/executive/reports/${id}`, {
        schema: executiveReportDetailSchema,
        signal,
        headers,
      }),
    enabled: id !== null,
    refetchInterval: (query) =>
      query.state.data && reportInProgress(query.state.data.status) ? 3_000 : false,
  });
}

function useExecutiveMutation<TInput, TOutput>(
  request: (input: TInput, headers: Record<string, string>) => Promise<TOutput>,
) {
  const { orgId, headers } = useOrgQuery();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: TInput) => request(input, headers),
    onSettled: () => queryClient.invalidateQueries({ queryKey: executiveKeys.reports(orgId) }),
  });
}

export function useRequestReport() {
  return useExecutiveMutation((input: ReportCreate, headers) =>
    apiRequest("/executive/reports", {
      method: "POST",
      body: input,
      schema: executiveReportDetailSchema,
      headers,
    }),
  );
}

export function useDeleteReport() {
  return useExecutiveMutation((id: string, headers) =>
    apiRequest(`/executive/reports/${id}`, { method: "DELETE", schema: z.unknown(), headers }),
  );
}
