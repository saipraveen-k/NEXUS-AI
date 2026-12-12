"use client";

import { Monitor, Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { useSyncExternalStore } from "react";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";

export type ThemeChoice = "light" | "dark" | "system";

export const THEME_OPTIONS = [
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
  { value: "system", label: "System", icon: Monitor },
] as const satisfies readonly { value: ThemeChoice; label: string; icon: typeof Sun }[];

const noopSubscribe = () => () => {};

/** True after hydration; the stored theme is unknown on the server. */
function useMounted(): boolean {
  return useSyncExternalStore(
    noopSubscribe,
    () => true,
    () => false,
  );
}

/**
 * Switches theme with a short crossfade where the browser supports view transitions and the
 * user hasn't asked for reduced motion; otherwise it switches instantly. Never reloads.
 */
export function applyTheme(setTheme: (theme: string) => void, value: string): void {
  const doc = typeof document === "undefined" ? null : document;
  const reduced =
    typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!doc || reduced || typeof doc.startViewTransition !== "function") {
    setTheme(value);
    return;
  }
  doc.startViewTransition(() => setTheme(value));
}

/** Current choice (light, dark or system) once mounted; null during SSR. */
export function useThemeChoice() {
  const { theme, resolvedTheme, setTheme } = useTheme();
  const mounted = useMounted();
  const choice = mounted ? ((theme ?? "dark") as ThemeChoice) : null;
  return {
    choice,
    resolved: mounted ? (resolvedTheme ?? "dark") : null,
    set: (value: ThemeChoice) => applyTheme(setTheme, value),
  };
}

/** Header icon button: shows the active theme and opens Light / Dark / System. */
export function ThemeMenu() {
  const { choice, resolved, set } = useThemeChoice();
  const Icon = choice === "system" ? Monitor : resolved === "light" ? Sun : Moon;
  const label = choice
    ? `Theme: ${THEME_OPTIONS.find((o) => o.value === choice)?.label ?? "Dark"}`
    : "Theme";
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" aria-label={`${label}. Change theme`}>
          <Icon strokeWidth={1.75} />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-40">
        <DropdownMenuLabel>Theme</DropdownMenuLabel>
        <DropdownMenuRadioGroup
          value={choice ?? ""}
          onValueChange={(value) => set(value as ThemeChoice)}
        >
          {THEME_OPTIONS.map(({ value, label: text, icon: OptionIcon }) => (
            <DropdownMenuRadioItem key={value} value={value}>
              <OptionIcon />
              {text}
            </DropdownMenuRadioItem>
          ))}
        </DropdownMenuRadioGroup>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

/** Compact segmented control: used in the mobile drawer and settings. */
export function ThemeSegmented({ className }: { className?: string }) {
  const { choice, set } = useThemeChoice();
  return (
    <div
      role="radiogroup"
      aria-label="Theme"
      className={cn(
        "grid grid-cols-3 gap-0.5 rounded-lg border border-border bg-bg-subtle p-0.5",
        className,
      )}
    >
      {THEME_OPTIONS.map(({ value, label, icon: Icon }) => {
        const selected = choice === value;
        return (
          <button
            key={value}
            type="button"
            role="radio"
            aria-checked={selected}
            onClick={() => set(value)}
            className={cn(
              "flex h-8 items-center justify-center gap-1.5 rounded-md text-xs font-medium outline-none",
              "transition-colors focus-visible:ring-2 focus-visible:ring-ring",
              selected
                ? "bg-surface-elevated text-fg shadow-card ring-1 ring-border"
                : "text-fg-muted hover:text-fg",
            )}
          >
            <Icon className="size-3.5" strokeWidth={1.75} aria-hidden />
            {label}
          </button>
        );
      })}
    </div>
  );
}
