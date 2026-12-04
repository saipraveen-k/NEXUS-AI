import type { Metadata } from "next";

import { SalesView } from "@/components/crm/sales-view";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("sales");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <SalesView />
    </>
  );
}
