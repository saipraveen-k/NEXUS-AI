import type { Metadata } from "next";

import { AgentsView } from "@/components/agents/agents-view";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("agents");

export const metadata: Metadata = { title: item.title };

export default function AgentsPage() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <AgentsView />
    </>
  );
}
