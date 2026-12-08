"use client";

import {
  type AuditLogEntry,
  type AuditLogPage,
  auditLogPageSchema,
  roleAtLeast,
} from "@nexus/shared-types";
import { useInfiniteQuery, useMutation } from "@tanstack/react-query";
import { Download, Loader2, ScrollText, ShieldAlert, TriangleAlert } from "lucide-react";

import { useSession } from "@/components/providers/session-provider";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { ApiError, apiRequest } from "@/lib/api/client";
import { formatDateTime, formatRelative } from "@/lib/format";

const PAGE_SIZE = 25;

/** Human description of an audit action. Unknown actions fall back to their raw name. */
export function describeAuditEntry(entry: AuditLogEntry): string {
  switch (entry.action) {
    case "organization.created":
      return `Created the organization “${String(entry.metadata.name ?? "")}”`;
    case "organization.updated": {
      const changes = entry.metadata.changes as
        { name?: { from?: string; to?: string } } | undefined;
      return changes?.name
        ? `Renamed the organization from “${changes.name.from}” to “${changes.name.to}”`
        : "Updated organization settings";
    }
    default:
      return entry.action;
  }
}

/** Download the full audit trail as CSV (the API records the export itself). */
async function downloadAuditCsv(organizationId: string): Promise<{ truncated: boolean }> {
  const response = await fetch("/api/v1/audit-logs/export", {
    headers: { "X-Organization-ID": organizationId, Accept: "text/csv" },
    cache: "no-store",
  });
  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as {
      error?: { message?: string };
    } | null;
    throw new ApiError(
      body?.error?.message ?? "The export failed. Try again.",
      response.status,
      "export_failed",
      response.headers.get("x-request-id"),
    );
  }
  const disposition = response.headers.get("content-disposition") ?? "";
  const filename = /filename="([^"]+)"/.exec(disposition)?.[1] ?? "audit-log.csv";
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
  return { truncated: response.headers.get("x-export-truncated") === "true" };
}

export function AuditLogView() {
  const { organization } = useSession();
  const isAdmin = roleAtLeast(organization.role, "admin");

  const exportCsv = useMutation({ mutationFn: () => downloadAuditCsv(organization.id) });
  const query = useInfiniteQuery({
    queryKey: ["organizations", organization.id, "audit-logs"],
    enabled: isAdmin,
    initialPageParam: null as string | null,
    getNextPageParam: (lastPage: AuditLogPage) => lastPage.next_cursor,
    queryFn: ({ pageParam, signal }): Promise<AuditLogPage> => {
      const params = new URLSearchParams({ limit: String(PAGE_SIZE) });
      if (pageParam) params.set("cursor", pageParam);
      return apiRequest(`/audit-logs?${params}`, {
        schema: auditLogPageSchema,
        signal,
        headers: { "X-Organization-ID": organization.id },
      });
    },
  });

  if (!isAdmin) {
    return (
      <Card>
        <EmptyState
          icon={ShieldAlert}
          title="Admins only"
          description="The audit log is visible to organization admins and owners. Ask an owner for access."
          className="min-h-64"
        />
      </Card>
    );
  }

  const entries = query.data?.pages.flatMap((page) => page.items) ?? [];

  return (
    <Card>
      <CardHeader className="flex-wrap items-start justify-between gap-3">
        <div className="space-y-0.5">
          <CardTitle>Activity</CardTitle>
          <CardDescription>
            Append-only. Entries cannot be edited or deleted, even by owners.
          </CardDescription>
          {exportCsv.isError ? (
            <p role="alert" className="text-xs text-danger">
              {exportCsv.error.message}
            </p>
          ) : exportCsv.data?.truncated ? (
            <p role="status" className="text-xs text-warning">
              The file holds the oldest 50,000 entries. Narrow the time range through the API for
              the rest.
            </p>
          ) : null}
        </div>
        <Button
          size="sm"
          variant="secondary"
          disabled={exportCsv.isPending}
          onClick={() => exportCsv.mutate()}
        >
          {exportCsv.isPending ? <Loader2 className="animate-spin" /> : <Download />}
          Export CSV
        </Button>
      </CardHeader>

      {query.isPending ? (
        <div className="space-y-2 px-4 pb-4" aria-label="Loading audit log">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-11" />
          ))}
        </div>
      ) : query.isError ? (
        <EmptyState
          size="sm"
          icon={TriangleAlert}
          title="Couldn't load the audit log"
          description={query.error.message}
          action={
            <Button size="sm" onClick={() => void query.refetch()}>
              Try again
            </Button>
          }
        />
      ) : entries.length === 0 ? (
        <EmptyState
          size="sm"
          icon={ScrollText}
          title="No activity recorded yet"
          description="Consequential actions in this organization will appear here."
        />
      ) : (
        <>
          <ol className="divide-y divide-border border-t border-border">
            {entries.map((entry) => (
              <li
                key={entry.id}
                className="grid gap-1 px-4 py-3 text-[13px] sm:grid-cols-[1fr_auto] sm:gap-4"
              >
                <div className="min-w-0">
                  <p className="text-fg">
                    <span className="font-medium">{entry.actor?.full_name ?? "System"}</span>{" "}
                    <span className="text-fg-secondary">{describeAuditEntry(entry)}</span>
                  </p>
                  <p className="mt-0.5 flex flex-wrap gap-x-3 font-mono text-[11px] text-fg-muted">
                    <span>{entry.action}</span>
                    {entry.ip_address ? <span>{entry.ip_address}</span> : null}
                    {entry.request_id ? <span>req {entry.request_id.slice(0, 12)}</span> : null}
                  </p>
                </div>
                <time
                  dateTime={entry.created_at}
                  title={formatDateTime(entry.created_at)}
                  className="text-xs text-fg-muted tabular sm:text-right"
                >
                  {formatRelative(entry.created_at)}
                </time>
              </li>
            ))}
          </ol>
          {query.hasNextPage ? (
            <div className="border-t border-border p-3 text-center">
              <Button
                size="sm"
                variant="ghost"
                onClick={() => void query.fetchNextPage()}
                disabled={query.isFetchingNextPage}
              >
                {query.isFetchingNextPage ? <Loader2 className="animate-spin" /> : null}
                Load older entries
              </Button>
            </div>
          ) : null}
        </>
      )}
    </Card>
  );
}
