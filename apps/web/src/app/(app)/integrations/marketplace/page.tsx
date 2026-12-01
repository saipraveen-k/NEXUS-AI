import type { Metadata } from "next";

import { ModulePage } from "@/components/modules/module-page";

export const metadata: Metadata = { title: "Integration Marketplace" };

export default function Page() {
  return <ModulePage id="marketplace" />;
}
