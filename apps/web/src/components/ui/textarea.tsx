import type * as React from "react";

import { cn } from "@/lib/utils";

export function Textarea({ className, ...props }: React.ComponentProps<"textarea">) {
  return (
    <textarea
      data-slot="textarea"
      className={cn(
        "w-full min-w-0 rounded-md border border-border bg-bg-subtle px-3 py-2 text-base leading-relaxed text-fg transition-colors outline-none sm:text-sm",
        "placeholder:text-fg-muted hover:border-border-strong",
        "focus-visible:border-accent focus-visible:ring-2 focus-visible:ring-ring",
        "disabled:cursor-not-allowed disabled:opacity-60",
        "aria-invalid:border-danger",
        className,
      )}
      {...props}
    />
  );
}
