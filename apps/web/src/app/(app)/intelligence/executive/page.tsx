import type { Metadata } from "next";

import { ExecutiveView } from "@/components/executive/executive-view";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("executive");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <ExecutiveView />
    </>
  );
}
