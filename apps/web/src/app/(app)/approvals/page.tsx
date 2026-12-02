import type { Metadata } from "next";

import { ApprovalsView } from "@/components/approvals/approvals-view";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("approvals");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <ApprovalsView />
    </>
  );
}
