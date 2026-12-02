import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/modules/page-header";
import { CommandCenter } from "@/components/tasks/command-center";
import { findNavItem } from "@/config/navigation";

const item = findNavItem("command-center");

export const metadata: Metadata = { title: item.title };

export default function CommandCenterPage() {
  return (
    <>
      <PageHeader title={item.title} description={item.description} />
      <Suspense>
        <CommandCenter />
      </Suspense>
    </>
  );
}
