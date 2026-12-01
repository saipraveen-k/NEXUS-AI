import type { Metadata } from "next";

import { OrganizationSettingsView } from "@/components/modules/organization-settings-view";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("organization");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <OrganizationSettingsView />
    </>
  );
}
