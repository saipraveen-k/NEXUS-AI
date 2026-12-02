import type { Metadata } from "next";

import { UsageView } from "@/components/insights/usage-view";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("billing");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <UsageView />
    </>
  );
}
