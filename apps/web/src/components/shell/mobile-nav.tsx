"use client";

import { X } from "lucide-react";

import {
  Dialog,
  DialogClose,
  DialogDescription,
  DialogTitle,
  SheetContent,
} from "@/components/ui/dialog";

import { Brand } from "./brand";
import { OrgSwitcher } from "./org-switcher";
import { SidebarNav } from "./sidebar-nav";
import { ThemeSegmented } from "./theme-toggle";
import { SidebarProfile } from "./user-menu";

export function MobileNav({
  open,
  onOpenChange,
  onOpenCommandPalette,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onOpenCommandPalette: () => void;
}) {
  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <SheetContent aria-describedby="mobile-nav-description">
        <DialogTitle className="sr-only">Navigation</DialogTitle>
        <DialogDescription id="mobile-nav-description" className="sr-only">
          Primary navigation for NEXUS AI
        </DialogDescription>
        <div className="flex h-14 items-center justify-between px-4">
          <Brand />
          <DialogClose
            className="rounded-md p-1.5 text-fg-muted transition-colors hover:bg-surface-hover hover:text-fg"
            aria-label="Close navigation"
          >
            <X className="size-4" />
          </DialogClose>
        </div>
        <div className="px-3 pb-3">
          <OrgSwitcher />
        </div>
        <div className="relative min-h-0 flex-1 overflow-y-auto px-3 pb-4">
          <SidebarNav
            collapsed={false}
            layoutScope="mobile"
            onNavigate={() => onOpenChange(false)}
          />
        </div>
        <div className="safe-bottom space-y-2 border-t border-border px-3 pt-3">
          <ThemeSegmented />
          <SidebarProfile
            collapsed={false}
            onOpenCommandPalette={() => {
              onOpenChange(false);
              onOpenCommandPalette();
            }}
          />
        </div>
      </SheetContent>
    </Dialog>
  );
}
