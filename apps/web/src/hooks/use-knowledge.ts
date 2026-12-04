"use client";

import {
  knowledgeDocumentDetailSchema,
  knowledgeDocumentSchema,
  searchResultsSchema,
  type TextDocumentFormValues,
} from "@nexus/shared-types";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { z } from "zod";

import { useSession } from "@/components/providers/session-provider";
import { apiRequest } from "@/lib/api/client";

import { useOrgHeaders } from "./use-agents";

export const knowledgeKeys = {
  root: (orgId: string) => ["organizations", orgId, "knowledge"] as const,
  documents: (orgId: string) => ["organizations", orgId, "knowledge", "documents"] as const,
  document: (orgId: string, id: string) =>
    ["organizations", orgId, "knowledge", "document", id] as const,
  search: (orgId: string, q: string) => ["organizations", orgId, "knowledge", "search", q] as const,
};

export function useDocuments() {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: knowledgeKeys.documents(organization.id),
    queryFn: ({ signal }) =>
      apiRequest("/knowledge/documents", {
        schema: z.array(knowledgeDocumentSchema),
        signal,
        headers,
      }),
  });
}

export function useDocument(id: string | null) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  return useQuery({
    queryKey: knowledgeKeys.document(organization.id, id ?? ""),
    enabled: id !== null,
    queryFn: ({ signal }) =>
      apiRequest(`/knowledge/documents/${id}`, {
        schema: knowledgeDocumentDetailSchema,
        signal,
        headers,
      }),
  });
}

export function useKnowledgeSearch(query: string) {
  const { organization } = useSession();
  const headers = useOrgHeaders();
  const q = query.trim();
  return useQuery({
    queryKey: knowledgeKeys.search(organization.id, q),
    enabled: q.length > 0,
    queryFn: ({ signal }) =>
      apiRequest(`/knowledge/search?${new URLSearchParams({ q, limit: "20" })}`, {
        schema: searchResultsSchema,
        signal,
        headers,
      }),
  });
}

function useInvalidate() {
  const { organization } = useSession();
  const queryClient = useQueryClient();
  return () => queryClient.invalidateQueries({ queryKey: knowledgeKeys.root(organization.id) });
}

export function useAddTextDocument() {
  const headers = useOrgHeaders();
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (input: TextDocumentFormValues) =>
      apiRequest("/knowledge/documents", {
        method: "POST",
        body: input,
        schema: knowledgeDocumentSchema,
        headers,
      }),
    onSuccess: invalidate,
  });
}

export function useUploadDocument() {
  const headers = useOrgHeaders();
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (file: File) =>
      apiRequest(`/knowledge/documents/upload?${new URLSearchParams({ filename: file.name })}`, {
        method: "POST",
        rawBody: { data: file, contentType: file.type || "application/octet-stream" },
        schema: knowledgeDocumentSchema,
        headers,
      }),
    onSuccess: invalidate,
  });
}

export function useDeleteDocument() {
  const headers = useOrgHeaders();
  const invalidate = useInvalidate();
  return useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/knowledge/documents/${id}`, { method: "DELETE", schema: z.unknown(), headers }),
    onSuccess: invalidate,
  });
}
