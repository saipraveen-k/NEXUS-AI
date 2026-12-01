"use client";

import { Bot } from "lucide-react";

import { useAgents } from "@/hooks/use-agents";

import { MetricTile } from "./metric-tile";

/** Live count of active agents in the current organization. */
export function ActiveAgentsTile() {
  const agents = useAgents();
  if (agents.isPending || agents.isError) {
    return (
      <MetricTile
        label="Active agents"
        icon={Bot}
        value={null}
        caption={agents.isError ? "Couldn't load agents" : "Loading…"}
      />
    );
  }
  const active = agents.data.filter((a) => a.status === "active").length;
  const total = agents.data.length;
  return (
    <MetricTile
      label="Active agents"
      icon={Bot}
      value={active}
      caption={total === 0 ? "No agents configured yet" : `${total} configured in total`}
    />
  );
}
