"use client";

import { TriangleAlert } from "lucide-react";
import { createContext, type ReactNode, useCallback, useContext, useRef, useState } from "react";

import { Button } from "./button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "./dialog";

export interface ConfirmOptions {
  title: string;
  description: ReactNode;
  confirmLabel?: string;
  /** "danger" for deletions and disconnections. */
  tone?: "danger" | "default";
}

type Confirm = (options: ConfirmOptions) => Promise<boolean>;

const ConfirmContext = createContext<Confirm | null>(null);

/**
 * Themed replacement for window.confirm. `await confirm({...})` resolves true only when the
 * person presses the confirm button; closing the dialog any other way resolves false.
 */
export function ConfirmProvider({ children }: { children: ReactNode }) {
  const [options, setOptions] = useState<ConfirmOptions | null>(null);
  const resolver = useRef<((value: boolean) => void) | null>(null);

  const confirm = useCallback<Confirm>((next) => {
    resolver.current?.(false);
    setOptions(next);
    return new Promise<boolean>((resolve) => {
      resolver.current = resolve;
    });
  }, []);

  const settle = (value: boolean) => {
    resolver.current?.(value);
    resolver.current = null;
    setOptions(null);
  };

  const danger = (options?.tone ?? "danger") === "danger";
  return (
    <ConfirmContext value={confirm}>
      {children}
      <Dialog open={options !== null} onOpenChange={(open) => (open ? null : settle(false))}>
        <DialogContent showClose={false} className="max-w-md" role="alertdialog">
          <div className="flex gap-3 p-5">
            {danger ? (
              <span className="flex size-9 shrink-0 items-center justify-center rounded-full bg-danger-subtle text-danger">
                <TriangleAlert className="size-4" aria-hidden />
              </span>
            ) : null}
            <div className="min-w-0 space-y-1.5">
              <DialogTitle className="text-[15px] font-semibold text-fg">
                {options?.title}
              </DialogTitle>
              <DialogDescription className="text-sm leading-relaxed text-fg-secondary">
                {options?.description}
              </DialogDescription>
            </div>
          </div>
          <div className="flex flex-col-reverse gap-2 border-t border-border bg-bg-subtle px-5 py-3 sm:flex-row sm:justify-end">
            <Button variant="secondary" onClick={() => settle(false)} autoFocus>
              Cancel
            </Button>
            <Button variant={danger ? "danger" : "primary"} onClick={() => settle(true)}>
              {options?.confirmLabel ?? "Confirm"}
            </Button>
          </div>
        </DialogContent>
      </Dialog>
    </ConfirmContext>
  );
}

/** Falls back to window.confirm outside the provider (isolated tests, for example). */
export function useConfirm(): Confirm {
  const confirm = useContext(ConfirmContext);
  return (
    confirm ??
    ((options) =>
      Promise.resolve(
        window.confirm(
          typeof options.description === "string" ? options.description : options.title,
        ),
      ))
  );
}
