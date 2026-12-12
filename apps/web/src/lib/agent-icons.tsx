import {
  BookOpen,
  Bot,
  Briefcase,
  Gauge,
  HeartHandshake,
  type LucideIcon,
  type LucideProps,
  Megaphone,
  Search,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  Wallet,
} from "lucide-react";
import type * as React from "react";
import { createElement } from "react";

import { cn } from "@/lib/utils";

/** Icon keys come from the API's allowlist (AGENT_ICONS); unknown keys fall back to Bot. */
const ICONS: Record<string, LucideIcon> = {
  bot: Bot,
  sparkles: Sparkles,
  search: Search,
  "trending-up": TrendingUp,
  "heart-handshake": HeartHandshake,
  megaphone: Megaphone,
  wallet: Wallet,
  gauge: Gauge,
  briefcase: Briefcase,
  "book-open": BookOpen,
  "shield-check": ShieldCheck,
};

export function agentIcon(key: string): LucideIcon {
  return ICONS[key] ?? Bot;
}

/** Renders an agent's icon from its allowlisted key. */
export function AgentIcon({ name, ...props }: { name: string } & LucideProps) {
  return createElement(agentIcon(name), props);
}

/** One colour per agent icon, so each template is recognisable at a glance in both themes. */
const TONES: Record<string, string> = {
  sparkles: "var(--id-violet)",
  search: "var(--id-sky)",
  "trending-up": "var(--id-emerald)",
  "heart-handshake": "var(--id-rose)",
  megaphone: "var(--id-orange)",
  wallet: "var(--id-amber)",
  gauge: "var(--id-cyan)",
  briefcase: "var(--id-violet)",
  "book-open": "var(--id-lime)",
  "shield-check": "var(--id-cyan)",
  bot: "var(--id-sky)",
};

/** Icon in a tinted tile. Inactive agents are shown muted rather than in colour. */
export function AgentTile({
  icon,
  size = "md",
  muted = false,
  className,
}: {
  icon: string;
  size?: "sm" | "md" | "lg";
  muted?: boolean;
  className?: string;
}) {
  return (
    <span
      aria-hidden
      style={
        { "--tone": muted ? "var(--fg-muted)" : (TONES[icon] ?? TONES.bot) } as React.CSSProperties
      }
      className={cn(
        "flex shrink-0 items-center justify-center rounded-lg border agent-tone",
        size === "sm" ? "size-8" : size === "md" ? "size-9" : "size-11 rounded-xl",
        className,
      )}
    >
      {createElement(agentIcon(icon), {
        className: size === "lg" ? "size-5" : "size-4",
        strokeWidth: 1.75,
      })}
    </span>
  );
}
