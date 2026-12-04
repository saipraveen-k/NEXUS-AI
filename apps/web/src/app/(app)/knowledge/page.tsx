import type { Metadata } from "next";

import { KnowledgeSearch } from "@/components/knowledge/knowledge-search";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("knowledge-base");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <KnowledgeSearch />
    </>
  );
}
