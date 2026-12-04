"use client";

import {
  CAMPAIGN_STATUS_LABEL,
  campaignStatusSchema,
  CONTENT_STATUS_LABEL,
  contentStatusSchema,
  roleAtLeast,
} from "@nexus/shared-types";
import { CalendarDays, FileText, LayoutDashboard, Megaphone, Target } from "lucide-react";
import { useState } from "react";

import { useSession } from "@/components/providers/session-provider";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useIsClient } from "@/hooks/use-is-client";
import { useMarketingOverview } from "@/hooks/use-marketing";

import { CalendarTab } from "./calendar-tab";
import { CampaignsTab } from "./campaigns-tab";
import { ContentTab } from "./content-tab";
import { LoadError, ResultFigures, Stat } from "./shared";

export function MarketingView() {
  const { organization } = useSession();
  const canWrite = roleAtLeast(organization.role, "member");
  const isAdmin = roleAtLeast(organization.role, "admin");
  const [tab, setTab] = useState("overview");
  // Schedules and the calendar use the browser's time zone, which the server can't know.
  const isClient = useIsClient();
  if (!isClient) return <Skeleton className="h-72" />;

  return (
    <Tabs value={tab} onValueChange={setTab} className="space-y-4">
      <TabsList>
        <TabsTrigger value="overview">
          <LayoutDashboard aria-hidden /> Overview
        </TabsTrigger>
        <TabsTrigger value="campaigns">
          <Target aria-hidden /> Campaigns
        </TabsTrigger>
        <TabsTrigger value="content">
          <FileText aria-hidden /> Content
        </TabsTrigger>
        <TabsTrigger value="calendar">
          <CalendarDays aria-hidden /> Calendar
        </TabsTrigger>
      </TabsList>
      <TabsContent value="overview">
        <OverviewTab onStart={() => setTab("campaigns")} />
      </TabsContent>
      <TabsContent value="campaigns">
        <CampaignsTab canWrite={canWrite} isAdmin={isAdmin} />
      </TabsContent>
      <TabsContent value="content">
        <ContentTab canWrite={canWrite} isAdmin={isAdmin} />
      </TabsContent>
      <TabsContent value="calendar">
        <CalendarTab canWrite={canWrite} isAdmin={isAdmin} />
      </TabsContent>
    </Tabs>
  );
}

function OverviewTab({ onStart }: { onStart: () => void }) {
  const overview = useMarketingOverview();
  if (overview.isPending) return <Skeleton className="h-64" />;
  if (overview.isError) {
    return (
      <LoadError what="the overview" error={overview.error} retry={() => void overview.refetch()} />
    );
  }
  const data = overview.data;
  const totalCampaigns = Object.values(data.campaigns_by_status).reduce((a, b) => a + b, 0);
  const totalContent = Object.values(data.content_by_status).reduce((a, b) => a + b, 0);

  if (totalCampaigns === 0 && totalContent === 0) {
    return (
      <Card>
        <EmptyState
          icon={Megaphone}
          title="No campaigns or content yet"
          description="Plan a campaign, then draft content for it. Content is reviewed by an admin before it can be scheduled, and you record when it goes out — NEXUS doesn't post on your behalf."
          action={
            <button
              type="button"
              className="text-[13px] font-medium text-accent hover:underline"
              onClick={onStart}
            >
              Go to campaigns
            </button>
          }
        />
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-3">
        <Stat
          label="Awaiting review"
          value={data.awaiting_review}
          caption="Submitted content an admin needs to approve or send back"
        />
        <Stat
          label="Scheduled, next 7 days"
          value={data.scheduled_next_7_days}
          caption="Approved content with a planned publish time"
        />
        <Stat
          label="Published, last 30 days"
          value={data.published_last_30_days}
          caption="Recorded as published by your team"
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <CountCard
          title="Campaigns"
          rows={campaignStatusSchema.options.map((s) => [
            CAMPAIGN_STATUS_LABEL[s],
            data.campaigns_by_status[s] ?? 0,
          ])}
        />
        <CountCard
          title="Content"
          rows={contentStatusSchema.options.map((s) => [
            CONTENT_STATUS_LABEL[s],
            data.content_by_status[s] ?? 0,
          ])}
        />
      </div>

      <Card>
        <CardHeader>
          <CardTitle>Recorded results</CardTitle>
          <CardDescription>
            Totals of the figures your team entered from each channel&apos;s own analytics. NEXUS
            doesn&apos;t connect to ad or social platforms, so nothing here is fetched or estimated.
          </CardDescription>
        </CardHeader>
        <div className="px-4 pb-4">
          <ResultFigures totals={data.results} />
          {data.results.entries > 0 ? (
            <p className="mt-2 text-xs text-fg-muted">
              From {data.results.entries} recorded{" "}
              {data.results.entries === 1 ? "entry" : "entries"}. Click-through only counts entries
              with both impressions and clicks.
            </p>
          ) : null}
        </div>
      </Card>
    </div>
  );
}

function CountCard({ title, rows }: { title: string; rows: [string, number][] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <dl className="divide-y divide-border border-t border-border text-[13px]">
        {rows.map(([label, value]) => (
          <div key={label} className="flex justify-between px-4 py-2">
            <dt className="text-fg-secondary">{label}</dt>
            <dd className="font-medium text-fg tabular">{value}</dd>
          </div>
        ))}
      </dl>
    </Card>
  );
}
