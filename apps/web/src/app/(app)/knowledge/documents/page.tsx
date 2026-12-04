import type { Metadata } from "next";

import { DocumentsView } from "@/components/knowledge/documents-view";
import { PageHeader } from "@/components/modules/page-header";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("documents");

export const metadata: Metadata = { title: item.title };

export default function Page() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <DocumentsView />
    </>
  );
}
