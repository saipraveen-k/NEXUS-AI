import type { Metadata } from "next";

import { ActivityView } from "@/components/insights/activity-view";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("activity");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <ActivityView />
    </>
  );
}
