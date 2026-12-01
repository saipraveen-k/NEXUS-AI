import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { BrandMark } from "@/components/shell/brand";
import { getSession } from "@/lib/api/server";

export default async function AuthLayout({ children }: { children: ReactNode }) {
  if (await getSession()) redirect("/");

  return (
    <div className="relative flex min-h-dvh flex-col items-center justify-center bg-bg px-4 py-12">
      <div
        aria-hidden
        className="pointer-events-none absolute inset-x-0 top-0 h-72 opacity-60"
        style={{
          background:
            "radial-gradient(60% 100% at 50% 0%, var(--accent-subtle) 0%, transparent 100%)",
        }}
      />
      <div className="relative w-full max-w-sm">
        <div className="mb-8 flex flex-col items-center gap-3 text-center">
          <BrandMark className="size-9" />
          <p className="text-[13px] font-semibold tracking-[0.08em] text-fg">
            NEXUS <span className="text-fg-muted">AI</span>
          </p>
        </div>
        {children}
      </div>
      <p className="relative mt-10 text-center text-xs text-fg-muted">
        The Autonomous Business Operating System
      </p>
    </div>
  );
}
