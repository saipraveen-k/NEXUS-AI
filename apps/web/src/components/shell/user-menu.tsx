"use client";

import { Keyboard, LogIn, Monitor, Moon, Settings2, Sun, UserRound } from "lucide-react";
import Link from "next/link";
import { useTheme } from "next-themes";
import type { ReactNode } from "react";

import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuShortcut,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

export const THEME_OPTIONS = [
  { value: "dark", label: "Dark", icon: Moon },
  { value: "light", label: "Light", icon: Sun },
  { value: "system", label: "System", icon: Monitor },
] as const;

function GuestAvatar({ className }: { className?: string }) {
  return (
    <span
      className={cn(
        "flex size-7 shrink-0 items-center justify-center rounded-full border border-border bg-surface-elevated text-fg-muted",
        className,
      )}
      aria-hidden
    >
      <UserRound className="size-3.5" strokeWidth={1.75} />
    </span>
  );
}

function UserMenuContent({
  align,
  side,
  onOpenShortcuts,
}: {
  align: "start" | "end";
  side?: "top" | "bottom" | "right";
  onOpenShortcuts?: (() => void) | undefined;
}) {
  const { theme, setTheme } = useTheme();
  return (
    <DropdownMenuContent align={align} side={side ?? "bottom"} className="w-60">
      <DropdownMenuLabel className="flex flex-col gap-0.5">
        <span className="text-sm text-fg">Not signed in</span>
        <span className="font-normal">Authentication is not configured yet.</span>
      </DropdownMenuLabel>
      <DropdownMenuSeparator />
      <DropdownMenuSub>
        <DropdownMenuSubTrigger>
          <Sun />
          Theme
        </DropdownMenuSubTrigger>
        <DropdownMenuSubContent>
          <DropdownMenuRadioGroup value={theme ?? "dark"} onValueChange={setTheme}>
            {THEME_OPTIONS.map(({ value, label, icon: Icon }) => (
              <DropdownMenuRadioItem key={value} value={value}>
                <Icon />
                {label}
              </DropdownMenuRadioItem>
            ))}
          </DropdownMenuRadioGroup>
        </DropdownMenuSubContent>
      </DropdownMenuSub>
      <DropdownMenuItem asChild>
        <Link href="/preferences">
          <Settings2 />
          Preferences
        </Link>
      </DropdownMenuItem>
      {onOpenShortcuts ? (
        <DropdownMenuItem onSelect={onOpenShortcuts}>
          <Keyboard />
          Command palette
          <DropdownMenuShortcut>Ctrl K</DropdownMenuShortcut>
        </DropdownMenuItem>
      ) : null}
      <DropdownMenuSeparator />
      <DropdownMenuItem disabled>
        <LogIn />
        Sign in
      </DropdownMenuItem>
    </DropdownMenuContent>
  );
}

/** Compact avatar trigger for the top bar. */
export function UserMenu({ onOpenCommandPalette }: { onOpenCommandPalette?: () => void }) {
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        className="rounded-full outline-none focus-visible:ring-2 focus-visible:ring-ring"
        aria-label="Account menu"
      >
        <GuestAvatar className="transition-colors hover:border-border-strong" />
      </DropdownMenuTrigger>
      <UserMenuContent align="end" onOpenShortcuts={onOpenCommandPalette} />
    </DropdownMenu>
  );
}

/** Full-width profile row for the sidebar footer. */
export function SidebarProfile({
  collapsed,
  onOpenCommandPalette,
}: {
  collapsed: boolean;
  onOpenCommandPalette?: () => void;
}) {
  const trigger: ReactNode = (
    <DropdownMenuTrigger
      className={cn(
        "flex h-10 w-full items-center gap-2.5 rounded-md px-1.5 text-left outline-none",
        "transition-colors hover:bg-surface-hover focus-visible:ring-2 focus-visible:ring-ring",
        collapsed && "justify-center px-0",
      )}
      aria-label="Account menu"
    >
      <GuestAvatar />
      {collapsed ? null : (
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[13px] font-medium text-fg">Guest</span>
          <span className="block truncate text-[11px] text-fg-muted">Not signed in</span>
        </span>
      )}
    </DropdownMenuTrigger>
  );
  return (
    <DropdownMenu>
      {collapsed ? (
        <Tooltip>
          <TooltipTrigger asChild>{trigger}</TooltipTrigger>
          <TooltipContent side="right">Account</TooltipContent>
        </Tooltip>
      ) : (
        trigger
      )}
      <UserMenuContent
        align="start"
        side={collapsed ? "right" : "top"}
        onOpenShortcuts={onOpenCommandPalette}
      />
    </DropdownMenu>
  );
}
