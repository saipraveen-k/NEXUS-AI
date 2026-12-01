"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Keyboard, LogOut, Monitor, Moon, Settings2, Sun } from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import { type ReactNode, useState } from "react";

import { useSession } from "@/components/providers/session-provider";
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

export function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  const letters = parts.length > 1 ? [parts[0], parts[parts.length - 1]] : parts;
  return letters.map((p) => p?.charAt(0).toUpperCase() ?? "").join("") || "?";
}

function UserAvatar({ name, className }: { name: string; className?: string }) {
  return (
    <span
      className={cn(
        "flex size-7 shrink-0 items-center justify-center rounded-full border border-border bg-surface-elevated text-[11px] font-semibold text-fg-secondary",
        className,
      )}
      aria-hidden
    >
      {initials(name)}
    </span>
  );
}

function useSignOut() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const [pending, setPending] = useState(false);
  const signOut = async () => {
    setPending(true);
    try {
      // Revokes the server-side session; cookies are cleared by the response.
      await fetch("/api/v1/auth/logout", { method: "POST", cache: "no-store" });
    } finally {
      queryClient.clear();
      router.replace("/sign-in");
      router.refresh();
    }
  };
  return { signOut, pending };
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
  const { user } = useSession();
  const { signOut, pending } = useSignOut();
  return (
    <DropdownMenuContent align={align} side={side ?? "bottom"} className="w-64">
      <DropdownMenuLabel className="flex flex-col gap-0.5">
        <span className="truncate text-sm text-fg">{user.full_name}</span>
        <span className="truncate font-normal">{user.email}</span>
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
      <DropdownMenuItem disabled={pending} onSelect={() => void signOut()}>
        <LogOut />
        {pending ? "Signing out…" : "Sign out"}
      </DropdownMenuItem>
    </DropdownMenuContent>
  );
}

/** Compact avatar trigger for the top bar. */
export function UserMenu({ onOpenCommandPalette }: { onOpenCommandPalette?: () => void }) {
  const { user } = useSession();
  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        className="rounded-full outline-none focus-visible:ring-2 focus-visible:ring-ring"
        aria-label={`Account menu for ${user.full_name}`}
      >
        <UserAvatar
          name={user.full_name}
          className="transition-colors hover:border-border-strong"
        />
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
  const { user } = useSession();
  const trigger: ReactNode = (
    <DropdownMenuTrigger
      className={cn(
        "flex h-10 w-full items-center gap-2.5 rounded-md px-1.5 text-left outline-none",
        "transition-colors hover:bg-surface-hover focus-visible:ring-2 focus-visible:ring-ring",
        collapsed && "justify-center px-0",
      )}
      aria-label={`Account menu for ${user.full_name}`}
    >
      <UserAvatar name={user.full_name} />
      {collapsed ? null : (
        <span className="min-w-0 flex-1">
          <span className="block truncate text-[13px] font-medium text-fg">{user.full_name}</span>
          <span className="block truncate text-[11px] text-fg-muted">{user.email}</span>
        </span>
      )}
    </DropdownMenuTrigger>
  );
  return (
    <DropdownMenu>
      {collapsed ? (
        <Tooltip>
          <TooltipTrigger asChild>{trigger}</TooltipTrigger>
          <TooltipContent side="right">{user.full_name}</TooltipContent>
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
