import type { Metadata } from "next";

import { ModulePage } from "@/components/modules/module-page";

export const metadata: Metadata = { title: "Operations Intelligence" };

export default function Page() {
  return <ModulePage id="operations" />;
}
