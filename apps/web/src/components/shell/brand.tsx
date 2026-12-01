import Link from "next/link";

import { cn } from "@/lib/utils";

export function BrandMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden className={cn("size-6 shrink-0", className)}>
      <rect width="24" height="24" rx="6" fill="var(--accent)" />
      <path
        d="M7.5 16.5V7.5l9 9V7.5"
        stroke="var(--accent-fg)"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function Brand({ collapsed = false }: { collapsed?: boolean }) {
  return (
    <Link
      href="/"
      className="flex items-center gap-2.5 rounded-md outline-none focus-visible:ring-2 focus-visible:ring-ring"
      aria-label="NEXUS AI — Overview"
    >
      <BrandMark />
      {collapsed ? null : (
        <span className="text-[13px] font-semibold tracking-[0.08em] text-fg">
          NEXUS <span className="text-fg-muted">AI</span>
        </span>
      )}
    </Link>
  );
}
