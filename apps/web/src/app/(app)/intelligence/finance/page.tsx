import type { Metadata } from "next";

import { FinanceView } from "@/components/finance/finance-view";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("finance");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <FinanceView />
    </>
  );
}
