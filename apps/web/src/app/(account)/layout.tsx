import type { ReactNode } from "react";

import { BrandMark } from "@/components/shell/brand";

/** Account pages that work whether or not the user is signed in (email links). */
export default function AccountLayout({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col items-center justify-center bg-bg px-4 py-12">
      <div className="w-full max-w-sm">
        <div className="mb-8 flex flex-col items-center gap-3 text-center">
          <BrandMark className="size-9" />
          <p className="text-[13px] font-semibold tracking-[0.08em] text-fg">
            NEXUS <span className="text-fg-muted">AI</span>
          </p>
        </div>
        {children}
      </div>
    </div>
  );
}
