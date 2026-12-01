import type { Metadata } from "next";

import { ModulePage } from "@/components/modules/module-page";

export const metadata: Metadata = { title: "Audit Logs" };

export default function Page() {
  return <ModulePage id="audit-logs" />;
}
