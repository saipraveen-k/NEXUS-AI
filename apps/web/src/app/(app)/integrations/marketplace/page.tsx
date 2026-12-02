import type { Metadata } from "next";

import { MarketplaceView } from "@/components/integrations/integrations-view";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("marketplace");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <MarketplaceView />
    </>
  );
}
