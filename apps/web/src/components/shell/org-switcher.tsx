"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Check, ChevronsUpDown, Plus } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { setActiveOrganizationCookie, useSession } from "@/components/providers/session-provider";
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

const ROLE_LABEL = { owner: "Owner", admin: "Admin", member: "Member", viewer: "Viewer" } as const;

export function OrgAvatar({ name, className }: { name: string; className?: string }) {
  return (
    <span
      aria-hidden
      className={cn(
        "flex size-6 shrink-0 items-center justify-center rounded-md bg-accent-subtle text-[11px] font-semibold text-accent ring-1 ring-accent/20 ring-inset",
        className,
      )}
    >
      {name.trim().charAt(0).toUpperCase() || "?"}
    </span>
  );
}

export function OrgSwitcher({ collapsed = false }: { collapsed?: boolean }) {
  const { user, organization } = useSession();
  const router = useRouter();
  const queryClient = useQueryClient();

  const switchTo = (organizationId: string) => {
    if (organizationId === organization.id) return;
    setActiveOrganizationCookie(organizationId);
    queryClient.clear(); // never show one organization's cached data under another
    router.refresh();
  };

  const trigger = (
    <DropdownMenuTrigger
      className={cn(
        "flex h-10 w-full items-center gap-2.5 rounded-md border border-border bg-surface px-2 text-left outline-none",
        "transition-colors hover:border-border-strong hover:bg-surface-hover focus-visible:ring-2 focus-visible:ring-ring",
        collapsed && "size-10 justify-center px-0",
      )}
      aria-label={`Organization: ${organization.name}. Switch organization`}
    >
      <OrgAvatar name={organization.name} />
      {collapsed ? null : (
        <>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-[13px] font-medium text-fg">
              {organization.name}
            </span>
            <span className="block truncate text-[11px] text-fg-muted">
              {ROLE_LABEL[organization.role]}
            </span>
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
          <TooltipContent side="right">{organization.name}</TooltipContent>
        </Tooltip>
      ) : (
        trigger
      )}
      <DropdownMenuContent align="start" side={collapsed ? "right" : "bottom"} className="w-64">
        <DropdownMenuLabel>Organizations</DropdownMenuLabel>
        {user.memberships.map(({ organization: org, role }) => (
          <DropdownMenuItem key={org.id} onSelect={() => switchTo(org.id)}>
            <OrgAvatar name={org.name} className="size-5 text-[10px]" />
            <span className="min-w-0 flex-1 truncate text-fg">{org.name}</span>
            <span className="text-[11px] text-fg-muted">{ROLE_LABEL[role]}</span>
            {org.id === organization.id ? <Check className="text-accent!" /> : null}
          </DropdownMenuItem>
        ))}
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild>
          <Link href="/onboarding?new=1">
            <Plus />
            Create organization
          </Link>
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
