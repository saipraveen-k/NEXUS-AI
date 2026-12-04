import type { Metadata } from "next";

import { MarketingView } from "@/components/marketing/marketing-view";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("marketing");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <MarketingView />
    </>
  );
}
