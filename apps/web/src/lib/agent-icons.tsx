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
import { createElement } from "react";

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
