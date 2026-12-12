"use client";

import { Bell, Bot, ChevronRight, Menu, Search, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Fragment, useState } from "react";

import { TaskStatusBadge } from "@/components/tasks/task-status-badge";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Kbd } from "@/components/ui/kbd";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { Skeleton } from "@/components/ui/skeleton";
import { StatusDot } from "@/components/ui/status-dot";
import { getBreadcrumbs } from "@/config/navigation";
import { useApprovals, usePendingApprovalCount } from "@/hooks/use-approvals";
import { usePlatformModifier } from "@/hooks/use-platform-modifier";
import { isActive, useTaskStats, useTasks } from "@/hooks/use-tasks";
import { formatRelative } from "@/lib/format";

import { BrandMark } from "./brand";
import { ThemeMenu } from "./theme-toggle";
import { UserMenu } from "./user-menu";

interface TopbarProps {
  onOpenMobileNav: () => void;
  onOpenCommandPalette: () => void;
}

export function Topbar({ onOpenMobileNav, onOpenCommandPalette }: TopbarProps) {
  const modifier = usePlatformModifier();

  return (
    <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center gap-2 border-b border-border bg-bg/85 px-2 backdrop-blur-md sm:gap-3 sm:px-5">
      <Button
        variant="ghost"
        size="icon"
        className="md:hidden"
        onClick={onOpenMobileNav}
        aria-label="Open navigation"
      >
        <Menu strokeWidth={1.75} />
      </Button>
      <Link href="/" className="md:hidden" aria-label="NEXUS AI — Overview">
        <BrandMark />
      </Link>

      <Breadcrumbs />

      <div className="ml-auto flex items-center gap-1.5 sm:gap-2">
        <button
          type="button"
          onClick={onOpenCommandPalette}
          aria-keyshortcuts="Control+K Meta+K"
          className="hidden h-8 w-56 items-center gap-2 rounded-md border border-border bg-surface px-2.5 text-left text-[13px] text-fg-muted transition-colors outline-none hover:border-border-strong focus-visible:ring-2 focus-visible:ring-ring sm:flex lg:w-64"
        >
          <Search className="size-3.5" strokeWidth={1.75} />
          <span className="flex-1 truncate">Search or jump to…</span>
          <span className="flex gap-0.5">
            <Kbd>{modifier}</Kbd>
            <Kbd>K</Kbd>
          </span>
        </button>
        <Button
          variant="ghost"
          size="icon"
          className="sm:hidden"
          onClick={onOpenCommandPalette}
          aria-label="Search"
        >
          <Search strokeWidth={1.75} />
        </Button>

        <AgentActivityIndicator />
        <ThemeMenu />
        <NotificationsMenu />
        <div className="ml-1">
          <UserMenu onOpenCommandPalette={onOpenCommandPalette} />
        </div>
      </div>
    </header>
  );
}

function Breadcrumbs() {
  const pathname = usePathname();
  const crumbs = getBreadcrumbs(pathname);
  return (
    <nav aria-label="Breadcrumb" className="hidden min-w-0 md:block">
      <ol className="flex items-center gap-1.5 text-[13px]">
        {crumbs.map((crumb, index) => {
          const last = index === crumbs.length - 1;
          return (
            <Fragment key={`${crumb.label}-${index}`}>
              {index > 0 ? (
                <ChevronRight aria-hidden className="size-3.5 shrink-0 text-fg-muted" />
              ) : null}
              <li className="truncate">
                {last || !crumb.href ? (
                  <span
                    className={last ? "font-medium text-fg" : "text-fg-muted"}
                    aria-current={last ? "page" : undefined}
                  >
                    {crumb.label}
                  </span>
                ) : (
                  <Link href={crumb.href} className="text-fg-muted hover:text-fg">
                    {crumb.label}
                  </Link>
                )}
              </li>
            </Fragment>
          );
        })}
      </ol>
    </nav>
  );
}

function AgentActivityIndicator() {
  const stats = useTaskStats();
  const [open, setOpen] = useState(false);
  const running = stats.data?.running ?? 0;
  const queued = stats.data?.queued ?? 0;
  const busy = running + queued > 0;
  const summary = stats.isError
    ? "Agent activity unavailable"
    : !stats.data
      ? "Checking agents"
      : busy
        ? `${running} running${queued ? `, ${queued} queued` : ""}`
        : "Agents idle";
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger
        className="flex h-8 items-center gap-2 rounded-md px-2 text-[13px] text-fg-secondary transition-colors outline-none hover:bg-surface-hover hover:text-fg focus-visible:ring-2 focus-visible:ring-ring"
        aria-label={`Agent activity: ${summary}`}
      >
        <StatusDot tone={busy ? "info" : stats.isError ? "warning" : "neutral"} pulse={busy} />
        <span className="hidden lg:inline">{summary}</span>
      </PopoverTrigger>
      <PopoverContent className="w-80">
        <div className="border-b border-border px-4 py-3">
          <p className="text-sm font-medium text-fg">Agent activity</p>
          <p className="text-xs text-fg-muted">
            {stats.data
              ? `${stats.data.succeeded} completed · ${stats.data.failed} failed in total`
              : "Tasks your agents are working on."}
          </p>
        </div>
        {open ? <ActiveTaskList onNavigate={() => setOpen(false)} /> : null}
      </PopoverContent>
    </Popover>
  );
}

function ActiveTaskList({ onNavigate }: { onNavigate: () => void }) {
  const tasks = useTasks(null);
  if (tasks.isPending) {
    return (
      <div className="space-y-2 p-4">
        <Skeleton className="h-9" />
        <Skeleton className="h-9" />
      </div>
    );
  }
  if (tasks.isError) {
    return (
      <EmptyState
        size="sm"
        icon={Bot}
        title="Couldn't load tasks"
        description="Check your connection and try again."
      />
    );
  }
  const active = tasks.data.items.filter(isActive).slice(0, 5);
  if (active.length === 0) {
    return (
      <EmptyState
        size="sm"
        icon={Bot}
        title="No agents running"
        description="Tasks you start in the AI Command Center show here while they run."
        action={
          <Button size="sm" asChild>
            <Link href="/command-center" onClick={onNavigate}>
              Open Command Center
            </Link>
          </Button>
        }
      />
    );
  }
  return (
    <ul className="max-h-80 divide-y divide-border overflow-y-auto">
      {active.map((task) => (
        <li key={task.id}>
          <Link
            href={`/command-center?c=${task.conversation_id}`}
            onClick={onNavigate}
            className="flex items-center gap-3 px-4 py-2.5 outline-none hover:bg-surface-hover focus-visible:bg-surface-hover"
          >
            <span className="min-w-0 flex-1">
              <span className="block truncate text-[13px] text-fg">{task.title}</span>
              <span className="block truncate text-[11px] text-fg-muted">
                {task.agent_name ?? "Supervisor"} · {formatRelative(task.created_at)}
              </span>
            </span>
            <TaskStatusBadge status={task.status} />
          </Link>
        </li>
      ))}
    </ul>
  );
}

function NotificationsMenu() {
  const [open, setOpen] = useState(false);
  const counts = usePendingApprovalCount();
  const pending = counts.data?.pending ?? 0;
  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="relative"
          aria-label={
            pending > 0
              ? `Notifications: ${pending} approval${pending === 1 ? "" : "s"} waiting`
              : "Notifications (none)"
          }
        >
          <Bell strokeWidth={1.75} />
          {pending > 0 ? (
            <span
              aria-hidden
              className="absolute top-1 right-1 flex h-3.5 min-w-3.5 items-center justify-center rounded-full bg-accent px-1 text-[9px] leading-none font-semibold text-accent-fg tabular"
            >
              {pending > 9 ? "9+" : pending}
            </span>
          ) : null}
        </Button>
      </PopoverTrigger>
      <PopoverContent className="w-80">
        <div className="flex items-center justify-between border-b border-border px-4 py-3">
          <p className="text-sm font-medium text-fg">Notifications</p>
          {pending > 0 ? <Badge tone="accent">{pending} waiting</Badge> : null}
        </div>
        {open ? <PendingApprovalList onNavigate={() => setOpen(false)} /> : null}
      </PopoverContent>
    </Popover>
  );
}

function PendingApprovalList({ onNavigate }: { onNavigate: () => void }) {
  const approvals = useApprovals("pending");
  if (approvals.isPending) {
    return (
      <div className="space-y-2 p-4">
        <Skeleton className="h-9" />
        <Skeleton className="h-9" />
      </div>
    );
  }
  if (approvals.isError || approvals.data.length === 0) {
    return (
      <EmptyState
        size="sm"
        icon={Bell}
        title={approvals.isError ? "Couldn't load approvals" : "You're all caught up"}
        description={
          approvals.isError
            ? "Check your connection and try again."
            : "Actions an agent wants to take will wait here for your approval."
        }
      />
    );
  }
  return (
    <>
      <ul className="max-h-80 divide-y divide-border overflow-y-auto">
        {approvals.data.slice(0, 5).map((approval) => (
          <li key={approval.id}>
            <Link
              href="/approvals"
              onClick={onNavigate}
              className="flex gap-3 px-4 py-2.5 outline-none hover:bg-surface-hover focus-visible:bg-surface-hover"
            >
              <ShieldCheck
                className="mt-0.5 size-4 shrink-0 text-warning"
                strokeWidth={1.75}
                aria-hidden
              />
              <span className="min-w-0 flex-1">
                <span className="line-clamp-2 text-[13px] text-fg">{approval.title}</span>
                <span className="block truncate text-[11px] text-fg-muted">
                  {approval.agent_name} · Level {approval.level} ·{" "}
                  {formatRelative(approval.created_at)}
                </span>
              </span>
            </Link>
          </li>
        ))}
      </ul>
      <div className="border-t border-border p-2">
        <Button variant="ghost" size="sm" className="w-full" asChild>
          <Link href="/approvals" onClick={onNavigate}>
            Review all approvals
          </Link>
        </Button>
      </div>
    </>
  );
}
