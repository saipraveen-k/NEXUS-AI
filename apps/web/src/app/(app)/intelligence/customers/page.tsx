import type { Metadata } from "next";

import { CustomersView } from "@/components/crm/customers-view";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("customers");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <CustomersView />
    </>
  );
}
