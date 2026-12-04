import type { Metadata } from "next";

import { PageHeader } from "@/components/modules/page-header";
import { OperationsView } from "@/components/operations/operations-view";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("operations");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <OperationsView />
    </>
  );
}
