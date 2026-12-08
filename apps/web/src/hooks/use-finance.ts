"use client";

import {
  budgetLineSchema,
  budgetStatusSchema,
  type EntryKind,
  type ExchangeRateForm,
  exchangeRateSchema,
  financeImportSchema,
  financeSummarySchema,
  importPreviewSchema,
  invoiceSchema,
  type InvoiceStatus,
  receivablesSchema,
  transactionPageSchema,
  transactionSchema,
} from "@nexus/shared-types";
import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { apiRequest } from "@/lib/api/client";

import { useOrgHeaders } from "./use-agents";

export const financeKeys = {
  root: (orgId: string) => ["organizations", orgId, "finance"] as const,
  summary: (orgId: string, start: string, end: string, report = "") =>
    ["organizations", orgId, "finance", "summary", start, end, report] as const,
  rates: (orgId: string) => ["organizations", orgId, "finance", "exchange-rates"] as const,
  transactions: (orgId: string, filters: TransactionFilters) =>
    ["organizations", orgId, "finance", "transactions", filters] as const,
  categories: (orgId: string) => ["organizations", orgId, "finance", "categories"] as const,
  imports: (orgId: string) => ["organizations", orgId, "finance", "imports"] as const,
  budgets: (orgId: string, month: string) =>
    ["organizations", orgId, "finance", "budgets", month] as const,
  invoices: (orgId: string, status: string) =>
    ["organizations", orgId, "finance", "invoices", status] as const,
  receivables: (orgId: string) => ["organizations", orgId, "finance", "receivables"] as const,
};

function useOrgQuery() {
  const { organization } = useSession();
  return { orgId: organization.id, headers: useOrgHeaders() };
}

export function useFinanceSummary(start: string, end: string, reportCurrency = "") {
  const { orgId, headers } = useOrgQuery();
  const params = new URLSearchParams({ start, end });
  if (reportCurrency) params.set("report_currency", reportCurrency);
  return useQuery({
    queryKey: financeKeys.summary(orgId, start, end, reportCurrency),
    queryFn: ({ signal }) =>
      apiRequest(`/finance/summary?${params}`, {
        schema: financeSummarySchema,
        signal,
        headers,
      }),
    placeholderData: keepPreviousData,
  });
}

export interface TransactionFilters {
  start?: string;
  end?: string;
  kind?: EntryKind | "";
  category?: string;
  q?: string;
  includeVoided?: boolean;
}

export function useTransactions(filters: TransactionFilters) {
  const { orgId, headers } = useOrgQuery();
  const params = new URLSearchParams({ limit: "500" });
  if (filters.start) params.set("start", filters.start);
  if (filters.end) params.set("end", filters.end);
  if (filters.kind) params.set("kind", filters.kind);
  if (filters.category) params.set("category", filters.category);
  if (filters.q?.trim()) params.set("q", filters.q.trim());
  if (filters.includeVoided) params.set("include_voided", "true");
  return useQuery({
    queryKey: financeKeys.transactions(orgId, filters),
    queryFn: ({ signal }) =>
      apiRequest(`/finance/transactions?${params}`, {
        schema: transactionPageSchema,
        signal,
        headers,
      }),
    placeholderData: keepPreviousData,
  });
}

export function useFinanceCategories() {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: financeKeys.categories(orgId),
    queryFn: ({ signal }) =>
      apiRequest("/finance/categories", { schema: z.array(z.string()), signal, headers }),
  });
}

export function useImports() {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: financeKeys.imports(orgId),
    queryFn: ({ signal }) =>
      apiRequest("/finance/imports", { schema: z.array(financeImportSchema), signal, headers }),
  });
}

export function useBudgets(month: string) {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: financeKeys.budgets(orgId, month),
    queryFn: ({ signal }) =>
      apiRequest(`/finance/budgets?month=${month}`, {
        schema: budgetStatusSchema,
        signal,
        headers,
      }),
    placeholderData: keepPreviousData,
  });
}

export function useInvoices(status: InvoiceStatus | "" = "") {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: financeKeys.invoices(orgId, status),
    queryFn: ({ signal }) =>
      apiRequest(`/finance/invoices${status ? `?status=${status}` : ""}`, {
        schema: z.array(invoiceSchema),
        signal,
        headers,
      }),
  });
}

export function useReceivables() {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: financeKeys.receivables(orgId),
    queryFn: ({ signal }) =>
      apiRequest("/finance/receivables", { schema: receivablesSchema, signal, headers }),
  });
}

/** Any finance write can change the ledger, totals, budgets and invoices: refresh them all. */
function useFinanceMutation<TInput, TOutput>(
  request: (input: TInput, headers: Record<string, string>) => Promise<TOutput>,
) {
  const { orgId, headers } = useOrgQuery();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (input: TInput) => request(input, headers),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: financeKeys.root(orgId) }),
  });
}

export interface TransactionInput {
  kind: EntryKind;
  occurred_on: string;
  description: string;
  category: string;
  counterparty: string | null;
  amount_minor: number;
  currency: string;
}

export function useCreateTransaction() {
  return useFinanceMutation((input: TransactionInput, headers) =>
    apiRequest("/finance/transactions", {
      method: "POST",
      body: input,
      schema: transactionSchema,
      headers,
    }),
  );
}

export function useVoidTransaction() {
  return useFinanceMutation(({ id, reason }: { id: string; reason: string }, headers) =>
    apiRequest(`/finance/transactions/${id}/void`, {
      method: "POST",
      body: { reason },
      schema: transactionSchema,
      headers,
    }),
  );
}

/** Check (preview) or import a CSV file. Previewing writes nothing. */
export function useImportCsv() {
  return useFinanceMutation(
    ({ file, currency, preview }: { file: File; currency: string; preview: boolean }, headers) =>
      apiRequest(
        `/finance/imports?${new URLSearchParams({
          filename: file.name,
          default_currency: currency,
          preview: String(preview),
        })}`,
        {
          method: "POST",
          rawBody: { data: file, contentType: "text/csv" },
          schema: importPreviewSchema,
          headers,
        },
      ),
  );
}

export function useSetBudget() {
  return useFinanceMutation(
    (input: { category: string; month: string; amount_minor: number; currency: string }, headers) =>
      apiRequest("/finance/budgets", {
        method: "PUT",
        body: input,
        schema: budgetLineSchema,
        headers,
      }),
  );
}

export function useDeleteBudget() {
  return useFinanceMutation((id: string, headers) =>
    apiRequest(`/finance/budgets/${id}`, { method: "DELETE", schema: z.unknown(), headers }),
  );
}

export interface InvoiceInput {
  number: string;
  contact_id: string;
  issue_date: string;
  due_date: string;
  currency: string;
  lines: { description: string; quantity: number; unit_amount_minor: number }[];
  tax_rate_bps: number;
  notes: string;
}

export function useSaveInvoice(invoiceId: string | null) {
  return useFinanceMutation((input: InvoiceInput, headers) => {
    const body = invoiceId ? (({ contact_id: _ignored, ...rest }) => rest)(input) : input;
    return apiRequest(invoiceId ? `/finance/invoices/${invoiceId}` : "/finance/invoices", {
      method: invoiceId ? "PATCH" : "POST",
      body,
      schema: invoiceSchema,
      headers,
    });
  });
}

export type InvoiceAction =
  | { id: string; action: "sent" | "void" }
  | { id: string; action: "payment"; paid_on: string; category: string };

export function useInvoiceAction() {
  return useFinanceMutation((input: InvoiceAction, headers) =>
    apiRequest(`/finance/invoices/${input.id}/${input.action}`, {
      method: "POST",
      body:
        input.action === "payment"
          ? { paid_on: input.paid_on, category: input.category }
          : undefined,
      schema: invoiceSchema,
      headers,
    }),
  );
}

export function useDeleteInvoice() {
  return useFinanceMutation((id: string, headers) =>
    apiRequest(`/finance/invoices/${id}`, { method: "DELETE", schema: z.unknown(), headers }),
  );
}

export function useExchangeRates() {
  const { orgId, headers } = useOrgQuery();
  return useQuery({
    queryKey: financeKeys.rates(orgId),
    queryFn: ({ signal }) =>
      apiRequest("/finance/exchange-rates", {
        schema: z.array(exchangeRateSchema),
        signal,
        headers,
      }),
  });
}

/** Recording or deleting a rate changes converted totals, so the whole finance cache resets. */
export function useRecordExchangeRate() {
  const { orgId, headers } = useOrgQuery();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: ExchangeRateForm) =>
      apiRequest("/finance/exchange-rates", {
        method: "POST",
        body,
        schema: exchangeRateSchema,
        headers,
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: financeKeys.root(orgId) }),
  });
}

export function useDeleteExchangeRate() {
  const { orgId, headers } = useOrgQuery();
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/finance/exchange-rates/${id}`, {
        method: "DELETE",
        schema: z.undefined(),
        headers,
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: financeKeys.root(orgId) }),
  });
}
