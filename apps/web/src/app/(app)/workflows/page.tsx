import type { Metadata } from "next";

import { PageHeader } from "@/components/modules/page-header";
import { WorkflowsView } from "@/components/workflows/workflows-view";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("workflows");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <WorkflowsView />
    </>
  );
}
