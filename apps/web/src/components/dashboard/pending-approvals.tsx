"use client";

import { CheckCircle2, ShieldCheck } from "lucide-react";
import Link from "next/link";

import { Button } from "@/components/ui/button";
import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { useApprovals, usePendingApprovalCount } from "@/hooks/use-approvals";
import { formatRelative } from "@/lib/format";

import { MetricTile } from "./metric-tile";

export function PendingApprovalsTile() {
  const counts = usePendingApprovalCount();
  return (
    <MetricTile
      label="Pending approvals"
      icon={ShieldCheck}
      value={counts.data ? counts.data.pending : null}
      caption={
        counts.data
          ? counts.data.pending
            ? "Waiting for a decision"
            : "Nothing waiting"
          : counts.isError
            ? "Couldn't load approvals"
            : "Loading…"
      }
    />
  );
}

export function PendingApprovalsCard() {
  const approvals = useApprovals("pending");
  return (
    <Card>
      <CardHeader>
        <CardTitle>Pending approvals</CardTitle>
        <Button variant="ghost" size="sm" asChild>
          <Link href="/approvals">Open inbox</Link>
        </Button>
      </CardHeader>
      {approvals.isPending ? (
        <div className="px-4 pb-4">
          <Skeleton className="h-16" />
        </div>
      ) : !approvals.data || approvals.data.length === 0 ? (
        <EmptyState
          size="sm"
          icon={CheckCircle2}
          title="Nothing awaiting review"
          description="External or sensitive actions — sending, publishing, payments — always wait here for your explicit approval."
        />
      ) : (
        <ul className="divide-y divide-border border-t border-border">
          {approvals.data.slice(0, 4).map((a) => (
            <li key={a.id} className="px-4 py-2.5">
              <Link href="/approvals" className="block text-[13px] text-fg hover:underline">
                {a.title}
              </Link>
              <span className="text-[11px] text-fg-muted">
                {a.agent_name} · Level {a.level} · expires {formatRelative(a.expires_at)}
              </span>
            </li>
          ))}
        </ul>
      )}
    </Card>
  );
}
