import type { ReactNode } from "react";

import { AuthFrame } from "@/components/auth/auth-frame";

/** Account pages that work whether or not the user is signed in (email links). */
export default function AccountLayout({ children }: { children: ReactNode }) {
  return <AuthFrame>{children}</AuthFrame>;
}
