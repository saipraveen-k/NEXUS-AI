"use client";

import { CheckCircle2, History, Inbox, TriangleAlert } from "lucide-react";

import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useApprovals } from "@/hooks/use-approvals";

import { ApprovalCard } from "./approval-card";

function ApprovalList({ status }: { status: "pending" | "all" }) {
  const approvals = useApprovals(status);
  if (approvals.isPending) {
    return (
      <div className="space-y-3">
        {[0, 1].map((i) => (
          <Skeleton key={i} className="h-48" />
        ))}
      </div>
    );
  }
  if (approvals.isError) {
    return (
      <Card>
        <EmptyState
          size="sm"
          icon={TriangleAlert}
          title="Couldn't load approvals"
          description={approvals.error.message}
        />
      </Card>
    );
  }
  if (approvals.data.length === 0) {
    return (
      <Card>
        <EmptyState
          icon={status === "pending" ? CheckCircle2 : History}
          title={status === "pending" ? "Nothing awaiting review" : "No approval history yet"}
          description="When an agent wants to send, publish or change something consequential, the exact action appears here and runs only if you approve it."
          className="min-h-64"
        />
      </Card>
    );
  }
  return (
    <div className="space-y-3">
      {approvals.data.map((approval) => (
        <ApprovalCard key={approval.id} approval={approval} />
      ))}
    </div>
  );
}

export function ApprovalsView() {
  return (
    <Tabs defaultValue="pending">
      <TabsList>
        <TabsTrigger value="pending">
          <Inbox /> Pending
        </TabsTrigger>
        <TabsTrigger value="all">
          <History /> History
        </TabsTrigger>
      </TabsList>
      <TabsContent value="pending">
        <ApprovalList status="pending" />
      </TabsContent>
      <TabsContent value="all">
        <ApprovalList status="all" />
      </TabsContent>
    </Tabs>
  );
}
