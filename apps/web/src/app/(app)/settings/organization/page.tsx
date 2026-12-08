import type { Metadata } from "next";

import { ActionPolicyCard } from "@/components/modules/action-policy-card";
import { OrganizationSettingsView } from "@/components/modules/organization-settings-view";
import { PageHeader } from "@/components/modules/page-header";
import { PlanUsageCard } from "@/components/modules/plan-usage-card";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("organization");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <div className="grid max-w-3xl gap-4">
        <OrganizationSettingsView />
        <ActionPolicyCard />
        <PlanUsageCard />
      </div>
    </>
  );
}
