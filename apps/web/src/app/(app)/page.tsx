import {
  Activity,
  Bot,
  CheckCircle2,
  CircleCheckBig,
  Lightbulb,
  LineChart,
  ListTodo,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";

import { MetricTile } from "@/components/dashboard/metric-tile";
import { PlatformStatus } from "@/components/dashboard/platform-status";
import { SetupChecklist } from "@/components/dashboard/setup-checklist";
import { TaskComposer } from "@/components/dashboard/task-composer";
import { PageHeader } from "@/components/modules/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";

export const metadata: Metadata = { title: "Overview" };

export default function OverviewPage() {
  return (
    <>
      <PageHeader
        title="Overview"
        description="Your business operating system at a glance. Everything shown here comes from live data — nothing is simulated."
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

        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <MetricTile
            label="Active agents"
            icon={Bot}
            value={null}
            caption="No agents configured"
          />
          <MetricTile
            label="Running tasks"
            icon={ListTodo}
            value={null}
            caption="No tasks submitted"
          />
          <MetricTile
            label="Completed tasks"
            icon={CircleCheckBig}
            value={null}
            caption="No task history"
          />
          <MetricTile
            label="Pending approvals"
            icon={ShieldCheck}
            value={null}
            caption="Approval gateway not active"
          />
        </div>

        <div className="grid gap-4 lg:grid-cols-3">
          <div className="flex flex-col gap-4 lg:col-span-2">
            <Card>
              <CardHeader className="flex-col items-start gap-0.5">
                <CardTitle>Business performance</CardTitle>
                <CardDescription>Revenue, pipeline and customer trends</CardDescription>
              </CardHeader>
              <div className="relative mx-4 mb-4 overflow-hidden rounded-md border border-dashed border-border">
                <div
                  aria-hidden
                  className="absolute inset-0 opacity-60"
                  style={{
                    backgroundImage:
                      "repeating-linear-gradient(to bottom, transparent 0, transparent 47px, var(--border) 47px, var(--border) 48px)",
                  }}
                />
                <EmptyState
                  icon={LineChart}
                  title="No business data connected"
                  description="Connect a CRM, accounting system or upload your records. Charts are drawn only from your real data."
                  className="relative min-h-64 bg-linear-to-b from-transparent to-surface"
                />
              </div>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Recent agent activity</CardTitle>
                <Button variant="ghost" size="sm" asChild>
                  <Link href="/activity">View all</Link>
                </Button>
              </CardHeader>
              <EmptyState
                size="sm"
                icon={Activity}
                title="No agent activity yet"
                description="Every agent run, tool call and handoff will be recorded here with its timeline."
              />
            </Card>
          </div>

          <div className="flex flex-col gap-4">
            <PlatformStatus />
            <SetupChecklist />
          </div>
        </div>

        <div className="grid gap-4 lg:grid-cols-2">
          <Card>
            <CardHeader>
              <CardTitle>Pending approvals</CardTitle>
              <Button variant="ghost" size="sm" asChild>
                <Link href="/approvals">Open inbox</Link>
              </Button>
            </CardHeader>
            <EmptyState
              size="sm"
              icon={CheckCircle2}
              title="Nothing awaiting review"
              description="External or sensitive actions — sending email, publishing, payments — always wait here for your explicit approval."
            />
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <CardTitle>AI insights</CardTitle>
                <Badge tone="accent">AI-generated</Badge>
              </div>
            </CardHeader>
            <EmptyState
              size="sm"
              icon={Lightbulb}
              title="No insights yet"
              description="Insights are generated from your connected data. Observed facts and AI suggestions are always labelled separately."
            />
          </Card>
        </div>
      </div>
    </>
  );
}
