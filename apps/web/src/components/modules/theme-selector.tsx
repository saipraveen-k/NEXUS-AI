"use client";

import { Check } from "lucide-react";
import { useTheme } from "next-themes";
import { useSyncExternalStore } from "react";

import { THEME_OPTIONS } from "@/components/shell/user-menu";
import { cn } from "@/lib/utils";

const noopSubscribe = () => () => {};

/** Theme picker. Choice is persisted by next-themes in localStorage. */
export function ThemeSelector() {
  const { theme, setTheme } = useTheme();
  // Theme is unknown during SSR; render neutral state until mounted.
  const mounted = useSyncExternalStore(
    noopSubscribe,
    () => true,
    () => false,
  );
  const current = mounted ? (theme ?? "dark") : null;

  return (
    <div role="radiogroup" aria-label="Theme" className="grid gap-3 sm:grid-cols-3">
      {THEME_OPTIONS.map(({ value, label, icon: Icon }) => {
        const selected = current === value;
        return (
          <button
            key={value}
            type="button"
            role="radio"
            aria-checked={selected}
            onClick={() => setTheme(value)}
            className={cn(
              "group flex flex-col gap-3 rounded-lg border p-3 text-left transition-colors outline-none",
              "focus-visible:ring-2 focus-visible:ring-ring",
              selected
                ? "border-accent bg-accent-subtle"
                : "border-border bg-surface hover:border-border-strong",
            )}
          >
            <ThemePreview variant={value} />
            <span className="flex items-center justify-between">
              <span className="flex items-center gap-2 text-[13px] font-medium text-fg">
                <Icon className="size-4 text-fg-muted" strokeWidth={1.75} />
                {label}
              </span>
              {selected ? <Check className="size-4 text-accent" aria-hidden /> : null}
            </span>
          </button>
        );
      })}
    </div>
  );
}

function ThemePreview({ variant }: { variant: "dark" | "light" | "system" }) {
  const dark = { bg: "#09090b", side: "#111114", card: "#18181b", line: "#29292f" };
  const light = { bg: "#fafafa", side: "#f4f4f5", card: "#ffffff", line: "#e4e4e7" };
  const panel = (p: typeof dark, clip?: string) => (
    <div className="absolute inset-0 flex" style={{ background: p.bg, clipPath: clip }}>
      <div className="w-1/4" style={{ background: p.side, borderRight: `1px solid ${p.line}` }} />
      <div className="flex flex-1 flex-col gap-1.5 p-2">
        <div className="h-1.5 w-1/2 rounded-sm" style={{ background: p.line }} />
        <div
          className="h-6 rounded-sm"
          style={{ background: p.card, border: `1px solid ${p.line}` }}
        />
        <div className="h-1.5 w-1/3 rounded-sm" style={{ background: "#8b5cf6" }} />
      </div>
    </div>
  );
  return (
    <div aria-hidden className="relative h-20 overflow-hidden rounded-md border border-border">
      {variant === "light" ? panel(light) : panel(dark)}
      {variant === "system" ? panel(light, "polygon(100% 0, 100% 100%, 0 100%)") : null}
    </div>
  );
}
