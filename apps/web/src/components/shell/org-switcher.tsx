"use client";

import { Building2, ChevronsUpDown, Plus } from "lucide-react";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

/**
 * Organization switcher. Organizations are created after sign-in, which is not
 * configured yet, so this shows the honest "no organization" state.
 */
export function OrgSwitcher({ collapsed = false }: { collapsed?: boolean }) {
  const trigger = (
    <DropdownMenuTrigger
      className={cn(
        "flex h-10 w-full items-center gap-2.5 rounded-md border border-border bg-surface px-2 text-left outline-none",
        "transition-colors hover:border-border-strong hover:bg-surface-hover focus-visible:ring-2 focus-visible:ring-ring",
        collapsed && "size-10 justify-center px-0",
      )}
      aria-label="Switch organization"
    >
      <span className="flex size-6 shrink-0 items-center justify-center rounded-md border border-dashed border-border-strong text-fg-muted">
        <Building2 className="size-3.5" strokeWidth={1.75} />
      </span>
      {collapsed ? null : (
        <>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-[13px] font-medium text-fg">No organization</span>
            <span className="block truncate text-[11px] text-fg-muted">Sign in to set up</span>
          </span>
          <ChevronsUpDown className="size-3.5 shrink-0 text-fg-muted" />
        </>
      )}
    </DropdownMenuTrigger>
  );

  return (
    <DropdownMenu>
      {collapsed ? (
        <Tooltip>
          <TooltipTrigger asChild>{trigger}</TooltipTrigger>
          <TooltipContent side="right">No organization</TooltipContent>
        </Tooltip>
      ) : (
        trigger
      )}
      <DropdownMenuContent align="start" className="w-64">
        <DropdownMenuLabel>Organizations</DropdownMenuLabel>
        <p className="px-2 pb-2 text-xs leading-relaxed text-fg-muted">
          You are not a member of any organization yet. Organizations are created during onboarding,
          after authentication is enabled.
        </p>
        <DropdownMenuSeparator />
        <DropdownMenuItem disabled>
          <Plus />
          Create organization
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
