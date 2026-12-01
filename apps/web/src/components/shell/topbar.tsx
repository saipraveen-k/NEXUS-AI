"use client";

import { Bell, Bot, ChevronRight, Menu, Search } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Fragment } from "react";

import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Kbd } from "@/components/ui/kbd";
import { Popover, PopoverContent, PopoverTrigger } from "@/components/ui/popover";
import { StatusDot } from "@/components/ui/status-dot";
import { getBreadcrumbs } from "@/config/navigation";
import { usePlatformModifier } from "@/hooks/use-platform-modifier";

import { BrandMark } from "./brand";
import { UserMenu } from "./user-menu";

interface TopbarProps {
  onOpenMobileNav: () => void;
  onOpenCommandPalette: () => void;
}

export function Topbar({ onOpenMobileNav, onOpenCommandPalette }: TopbarProps) {
  const modifier = usePlatformModifier();

  return (
    <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center gap-3 border-b border-border bg-bg/85 px-3 backdrop-blur-md sm:px-5">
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
  return (
    <Popover>
      <PopoverTrigger
        className="flex h-8 items-center gap-2 rounded-md px-2 text-[13px] text-fg-secondary transition-colors outline-none hover:bg-surface-hover hover:text-fg focus-visible:ring-2 focus-visible:ring-ring"
        aria-label="Agent activity: no agents running"
      >
        <StatusDot tone="neutral" />
        <span className="hidden lg:inline">Agents idle</span>
      </PopoverTrigger>
      <PopoverContent>
        <div className="border-b border-border px-4 py-3">
          <p className="text-sm font-medium text-fg">Agent activity</p>
          <p className="text-xs text-fg-muted">Live view of running agent executions.</p>
        </div>
        <EmptyState
          size="sm"
          icon={Bot}
          title="No agents running"
          description="The agent runtime is not connected yet. Running executions will appear here in real time."
        />
      </PopoverContent>
    </Popover>
  );
}

function NotificationsMenu() {
  return (
    <Popover>
      <PopoverTrigger asChild>
        <Button variant="ghost" size="icon" aria-label="Notifications (none)">
          <Bell strokeWidth={1.75} />
        </Button>
      </PopoverTrigger>
      <PopoverContent>
        <div className="border-b border-border px-4 py-3">
          <p className="text-sm font-medium text-fg">Notifications</p>
        </div>
        <EmptyState
          size="sm"
          icon={Bell}
          title="You're all caught up"
          description="Approval requests, completed tasks and agent errors will be delivered here."
        />
      </PopoverContent>
    </Popover>
  );
}
