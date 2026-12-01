import type { Metadata } from "next";

import { ModulePage } from "@/components/modules/module-page";

export const metadata: Metadata = { title: "Marketing Intelligence" };

export default function Page() {
  return <ModulePage id="marketing" />;
}
