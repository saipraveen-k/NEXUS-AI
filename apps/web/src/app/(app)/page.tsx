import { Sparkles } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { ActiveAgentsTile } from "@/components/dashboard/active-agents-tile";
import { AttentionCard, BusinessSnapshot } from "@/components/dashboard/business-snapshot";
import {
  PendingApprovalsCard,
  PendingApprovalsTile,
} from "@/components/dashboard/pending-approvals";
import { PlatformStatus } from "@/components/dashboard/platform-status";
import { RecentActivity } from "@/components/dashboard/recent-activity";
import { SetupChecklist } from "@/components/dashboard/setup-checklist";
import { TaskComposer } from "@/components/dashboard/task-composer";
import { TaskCountTiles } from "@/components/dashboard/task-count-tiles";
import { PageHeader } from "@/components/modules/page-header";
import { Button } from "@/components/ui/button";

export const metadata: Metadata = { title: "Overview" };

export default function OverviewPage() {
  return (
    <>
      <PageHeader
        title="Overview"
        description="Your business at a glance. Every figure here comes from your own data."
        actions={
          <Button variant="primary" asChild>
            <Link href="/command-center">
              <Sparkles />
              New task
            </Link>
          </Button>
        }
      />

      <div className="space-y-4">
        <TaskComposer />

        <div className="grid grid-cols-2 gap-3 sm:gap-4 lg:grid-cols-4 [&>*]:min-w-0">
          <ActiveAgentsTile />
          <TaskCountTiles />
          <PendingApprovalsTile />
        </div>

        <div className="grid gap-4 lg:grid-cols-3 [&>*]:min-w-0">
          <div className="flex flex-col gap-4 lg:col-span-2">
            <BusinessSnapshot />
            <RecentActivity />
          </div>

          <div className="flex flex-col gap-4">
            <PlatformStatus />
            <SetupChecklist />
          </div>
        </div>

        <div className="grid gap-4 lg:grid-cols-2 [&>*]:min-w-0">
          <PendingApprovalsCard />

          <AttentionCard />
        </div>
      </div>
    </>
  );
}
