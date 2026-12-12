import type * as React from "react";

import { cn } from "@/lib/utils";

export function Input({ className, type = "text", ...props }: React.ComponentProps<"input">) {
  return (
    <input
      type={type}
      data-slot="input"
      className={cn(
        "h-9 w-full min-w-0 rounded-md border border-border bg-bg-subtle px-3 text-base text-fg transition-colors outline-none sm:text-sm pointer-coarse:h-10",
        "placeholder:text-fg-muted hover:border-border-strong",
        "focus-visible:border-accent focus-visible:ring-2 focus-visible:ring-ring",
        "disabled:cursor-not-allowed disabled:opacity-50",
        "aria-invalid:border-danger aria-invalid:focus-visible:ring-danger/40",
        className,
      )}
      {...props}
    />
  );
}
