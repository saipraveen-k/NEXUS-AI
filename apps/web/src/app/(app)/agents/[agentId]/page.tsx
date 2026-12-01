import type { Metadata } from "next";

import { AgentStudio } from "@/components/agents/agent-studio";

export const metadata: Metadata = { title: "Agent" };

export default async function AgentPage({ params }: { params: Promise<{ agentId: string }> }) {
  const { agentId } = await params;
  return <AgentStudio agentId={agentId} />;
}
