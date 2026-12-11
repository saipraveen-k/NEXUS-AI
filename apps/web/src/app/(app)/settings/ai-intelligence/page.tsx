import type { Metadata } from "next";

import { IntelligenceView } from "@/components/intelligence/intelligence-view";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("ai-intelligence");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title="Model Routing" description={item.description} />
      <IntelligenceView />
    </>
  );
}
