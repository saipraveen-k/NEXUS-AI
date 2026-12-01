"use client";

import { motion } from "motion/react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { NAVIGATION, isNavItemActive, type NavItem } from "@/config/navigation";
import { cn } from "@/lib/utils";

interface SidebarNavProps {
  collapsed: boolean;
  /** Distinguishes layout animations between the desktop rail and the mobile drawer. */
  layoutScope: string;
  onNavigate?: () => void;
}

export function SidebarNav({ collapsed, layoutScope, onNavigate }: SidebarNavProps) {
  const pathname = usePathname();

  return (
    <nav aria-label="Primary" className="flex flex-col gap-5">
      {NAVIGATION.map((group) => (
        <div key={group.id} role="group" aria-labelledby={`nav-${layoutScope}-${group.id}`}>
          <p
            id={`nav-${layoutScope}-${group.id}`}
            className={cn(
              "mb-1 px-2.5 text-[11px] font-medium tracking-wide text-fg-muted uppercase",
              collapsed && "sr-only",
            )}
          >
            {group.label}
          </p>
          {collapsed ? <div aria-hidden className="mx-auto mb-1 h-px w-5 bg-border" /> : null}
          <ul className="flex flex-col gap-px">
            {group.items.map((item) => (
              <li key={item.id}>
                <SidebarLink
                  item={item}
                  active={isNavItemActive(item, pathname)}
                  collapsed={collapsed}
                  layoutScope={layoutScope}
                  onNavigate={onNavigate}
                />
              </li>
            ))}
          </ul>
        </div>
      ))}
    </nav>
  );
}

function SidebarLink({
  item,
  active,
  collapsed,
  layoutScope,
  onNavigate,
}: {
  item: NavItem;
  active: boolean;
  collapsed: boolean;
  layoutScope: string;
  onNavigate?: (() => void) | undefined;
}) {
  const Icon = item.icon;
  const link = (
    <Link
      href={item.href}
      onClick={onNavigate}
      aria-current={active ? "page" : undefined}
      className={cn(
        "group relative flex h-8 items-center gap-2.5 rounded-md px-2.5 text-[13px] outline-none",
        "transition-colors duration-150 focus-visible:ring-2 focus-visible:ring-ring",
        active ? "text-fg" : "text-fg-secondary hover:bg-surface-hover hover:text-fg",
        collapsed && "justify-center px-0",
      )}
    >
      {active ? (
        <motion.span
          layoutId={`nav-active-${layoutScope}`}
          className="absolute inset-0 rounded-md bg-surface-elevated ring-1 ring-border"
          transition={{ type: "spring", stiffness: 520, damping: 40 }}
        />
      ) : null}
      {active && !collapsed ? (
        <span
          aria-hidden
          className="absolute top-2 bottom-2 -left-2.5 w-0.5 rounded-full bg-accent"
        />
      ) : null}
      <Icon
        className={cn(
          "relative size-4 shrink-0 transition-colors",
          active ? "text-accent" : "text-fg-muted group-hover:text-fg-secondary",
        )}
        strokeWidth={1.75}
      />
      {collapsed ? (
        <span className="sr-only">{item.title}</span>
      ) : (
        <span className="relative truncate">{item.title}</span>
      )}
    </Link>
  );

  if (!collapsed) return link;
  return (
    <Tooltip>
      <TooltipTrigger asChild>{link}</TooltipTrigger>
      <TooltipContent side="right">{item.title}</TooltipContent>
    </Tooltip>
  );
}
