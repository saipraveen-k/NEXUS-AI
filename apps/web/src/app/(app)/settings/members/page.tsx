import type { Metadata } from "next";

import { MembersView } from "@/components/modules/members-view";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("members");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <MembersView />
    </>
  );
}
