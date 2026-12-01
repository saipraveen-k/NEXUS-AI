import type { Metadata } from "next";

import { ModulePage } from "@/components/modules/module-page";

export const metadata: Metadata = { title: "Connected Apps" };

export default function Page() {
  return <ModulePage id="connected-apps" />;
}
