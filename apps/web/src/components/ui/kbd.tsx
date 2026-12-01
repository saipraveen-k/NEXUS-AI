import type * as React from "react";

import { cn } from "@/lib/utils";

export function Kbd({ className, ...props }: React.ComponentProps<"kbd">) {
  return (
    <kbd
      className={cn(
        "inline-flex h-5 min-w-5 items-center justify-center rounded-sm border border-border bg-bg-subtle px-1 font-sans text-[10px] font-medium text-fg-muted",
        className,
      )}
      {...props}
    />
  );
}
