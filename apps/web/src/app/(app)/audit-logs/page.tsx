import type { Metadata } from "next";

import { AuditLogView } from "@/components/modules/audit-log-view";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("audit-logs");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <AuditLogView />
    </>
  );
}
