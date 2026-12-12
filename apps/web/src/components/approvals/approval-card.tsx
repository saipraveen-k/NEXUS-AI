"use client";

import { type Approval, type ApprovalStatus, roleAtLeast } from "@nexus/shared-types";
import { Check, Clock, Fingerprint, Globe, Loader2, ShieldAlert, X } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { useSession } from "@/components/providers/session-provider";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { useApprovalDecision } from "@/hooks/use-approvals";
import { formatDateTime, formatRelative } from "@/lib/format";
import { cn } from "@/lib/utils";

const STATUS_TONE: Record<ApprovalStatus, "warning" | "success" | "danger" | "neutral" | "info"> = {
  pending: "warning",
  approved: "info",
  executing: "info",
  executed: "success",
  rejected: "neutral",
  expired: "neutral",
  failed: "danger",
};

/** One approval request: exactly what will run, who asked, and the decision controls. */
export function ApprovalCard({ approval }: { approval: Approval }) {
  const { organization } = useSession();
  const canDecide = roleAtLeast(organization.role, "admin") && approval.status === "pending";
  const decide = useApprovalDecision();
  const [note, setNote] = useState("");

  const submit = (decision: "approve" | "reject") =>
    decide.mutate({
      id: approval.id,
      decision,
      // The hash of the payload rendered on this card: the server executes only this payload.
      payloadHash: approval.payload_hash,
      ...(note.trim() ? { note: note.trim() } : {}),
    });

  return (
    <article
      className={cn(
        "relative overflow-hidden rounded-lg border border-border bg-surface shadow-card",
        approval.status === "pending" &&
          "before:absolute before:inset-y-0 before:left-0 before:w-0.5 before:content-['']",
        approval.status === "pending" &&
          (approval.level >= 2 ? "before:bg-danger" : "before:bg-warning"),
      )}
      aria-labelledby={`approval-${approval.id}`}
    >
      <header className="flex flex-wrap items-start justify-between gap-3 border-b border-border px-4 py-3">
        <div className="min-w-0 space-y-1">
          <h3
            id={`approval-${approval.id}`}
            className="flex items-center gap-2 text-[13px] font-medium text-fg"
          >
            <ShieldAlert
              className={approval.level >= 2 ? "size-4 text-danger" : "size-4 text-warning"}
              aria-hidden
            />
            {approval.title}
          </h3>
          <p className="text-xs text-fg-muted">
            Requested by <span className="text-fg-secondary">{approval.agent_name}</span>
            {approval.requested_by ? <> for {approval.requested_by}</> : null} ·{" "}
            {formatRelative(approval.created_at)}
            {approval.task_id ? (
              <>
                {" · "}
                <Link href={`/tasks`} className="text-accent hover:underline">
                  from a task
                </Link>
              </>
            ) : null}
          </p>
        </div>
        <div className="flex flex-wrap gap-1.5">
          <Badge tone={approval.level >= 2 ? "danger" : "warning"}>
            Level {approval.level} · {approval.level >= 2 ? "External" : "Internal"}
          </Badge>
          <Badge tone={STATUS_TONE[approval.status]} className="capitalize">
            {approval.status}
          </Badge>
        </div>
      </header>

      <div className="space-y-3 px-4 py-3">
        {approval.status === "pending" && approval.level >= 2 ? (
          <p className="flex items-start gap-2 rounded-md border border-danger/30 bg-danger-subtle px-3 py-2 text-xs text-fg">
            <Globe className="mt-px size-3.5 shrink-0 text-danger" aria-hidden />
            This action reaches people or systems outside your business. It runs only if you approve
            it, exactly as shown below.
          </p>
        ) : null}
        {approval.context ? (
          <p className="text-xs text-fg-secondary">
            <span className="text-fg-muted">Task:</span> {approval.context}
          </p>
        ) : null}
        <div>
          <p className="mb-1 flex flex-wrap items-center justify-between gap-x-3 text-xs text-fg-muted">
            <span>
              Exact action payload · <code className="font-mono">{approval.tool_name}</code>
            </span>
            <span className="flex items-center gap-1 font-mono" title={approval.payload_hash}>
              <Fingerprint className="size-3" aria-hidden /> {approval.payload_hash.slice(0, 12)}
            </span>
          </p>
          <pre className="max-h-64 overflow-auto rounded-md border border-border bg-bg-subtle p-3 font-mono text-xs leading-relaxed whitespace-pre-wrap text-fg">
            {JSON.stringify(approval.payload, null, 2)}
          </pre>
        </div>

        {approval.status === "pending" ? (
          <p className="flex items-center gap-1.5 text-xs text-fg-muted">
            <Clock className="size-3.5" aria-hidden /> Expires {formatRelative(approval.expires_at)}{" "}
            ({formatDateTime(approval.expires_at)})
          </p>
        ) : (
          <p className="text-xs text-fg-muted">
            {approval.decided_by
              ? `${approval.status === "rejected" ? "Rejected" : "Approved"} by ${approval.decided_by}`
              : null}
            {approval.decided_at ? ` · ${formatDateTime(approval.decided_at)}` : null}
            {approval.decision_note ? ` · “${approval.decision_note}”` : null}
            {approval.execution_error ? (
              <span className="block text-danger">
                Execution failed: {approval.execution_error}
              </span>
            ) : null}
            {approval.status === "executed" ? (
              <span className="block text-success">
                Executed {approval.executed_at ? formatRelative(approval.executed_at) : ""}
              </span>
            ) : null}
          </p>
        )}

        {canDecide ? (
          <div className="flex flex-col gap-2 border-t border-border pt-3 sm:flex-row sm:items-center">
            <label htmlFor={`note-${approval.id}`} className="sr-only">
              Decision note
            </label>
            <Input
              id={`note-${approval.id}`}
              placeholder="Optional note for the audit log"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              maxLength={500}
              className="sm:flex-1"
            />
            <div className="flex gap-2">
              <Button
                variant="secondary"
                onClick={() => submit("reject")}
                disabled={decide.isPending}
              >
                <X /> Reject
              </Button>
              <Button
                variant="primary"
                onClick={() => submit("approve")}
                disabled={decide.isPending}
              >
                {decide.isPending ? <Loader2 className="animate-spin" /> : <Check />}
                Approve &amp; run
              </Button>
            </div>
          </div>
        ) : approval.status === "pending" ? (
          <p className="border-t border-border pt-3 text-xs text-fg-muted">
            Only admins and owners can decide approval requests.
          </p>
        ) : null}
        {decide.isError ? <p className="text-xs text-danger">{decide.error.message}</p> : null}
      </div>
    </article>
  );
}
