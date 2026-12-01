"use client";

import { PanelLeftClose, PanelLeftOpen } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Kbd } from "@/components/ui/kbd";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

import { Brand } from "./brand";
import { OrgSwitcher } from "./org-switcher";
import { SidebarNav } from "./sidebar-nav";
import { SidebarProfile } from "./user-menu";

interface SidebarProps {
  /** Effective state: user preference, or forced on tablet widths. */
  collapsed: boolean;
  /** Whether the user can toggle (false on tablet, where the rail is fixed). */
  canToggle: boolean;
  onToggle: () => void;
  onOpenCommandPalette: () => void;
}

export function Sidebar({ collapsed, canToggle, onToggle, onOpenCommandPalette }: SidebarProps) {
  return (
    <aside
      aria-label="Sidebar"
      data-collapsed={collapsed}
      className={cn(
        "sticky top-0 hidden h-dvh shrink-0 flex-col border-r border-border bg-bg-subtle md:flex",
        "transition-[width] duration-200 ease-[cubic-bezier(0.16,1,0.3,1)]",
        collapsed ? "w-[60px]" : "w-60",
      )}
    >
      <div
        className={cn(
          "flex h-14 items-center",
          collapsed ? "justify-center" : "justify-between px-4",
        )}
      >
        <Brand collapsed={collapsed} />
        {canToggle && !collapsed ? (
          <ToggleButton collapsed={collapsed} onToggle={onToggle} />
        ) : null}
      </div>

      <div className={cn("pb-3", collapsed ? "px-2.5" : "px-3")}>
        <OrgSwitcher collapsed={collapsed} />
      </div>

      <div
        className={cn(
          "relative min-h-0 flex-1 overflow-y-auto pb-4",
          collapsed ? "px-2.5" : "px-3",
        )}
      >
        <SidebarNav collapsed={collapsed} layoutScope="desktop" />
      </div>

      <div
        className={cn(
          "flex flex-col gap-1 border-t border-border py-2",
          collapsed ? "items-center px-2.5" : "px-3",
        )}
      >
        {canToggle && collapsed ? <ToggleButton collapsed={collapsed} onToggle={onToggle} /> : null}
        <SidebarProfile collapsed={collapsed} onOpenCommandPalette={onOpenCommandPalette} />
      </div>
    </aside>
  );
}

function ToggleButton({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  const Icon = collapsed ? PanelLeftOpen : PanelLeftClose;
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <Button
          variant="ghost"
          size="icon-sm"
          onClick={onToggle}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          aria-keyshortcuts="Control+B Meta+B"
        >
          <Icon strokeWidth={1.75} />
        </Button>
      </TooltipTrigger>
      <TooltipContent side="right" className="flex items-center gap-2">
        {collapsed ? "Expand" : "Collapse"}
        <span className="flex gap-0.5">
          <Kbd>Ctrl</Kbd>
          <Kbd>B</Kbd>
        </span>
      </TooltipContent>
    </Tooltip>
  );
}
