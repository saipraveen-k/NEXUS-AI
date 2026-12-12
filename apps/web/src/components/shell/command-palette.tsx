"use client";

import { Command } from "cmdk";
import {
  CheckCircle2,
  CornerDownLeft,
  Monitor,
  Moon,
  PanelLeft,
  Sparkles,
  Sun,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { useTheme } from "next-themes";
import type { ReactNode } from "react";

import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Kbd } from "@/components/ui/kbd";
import { NAVIGATION, SECONDARY_PAGES } from "@/config/navigation";

import { applyTheme } from "./theme-toggle";

interface CommandPaletteProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onToggleSidebar: () => void;
}

export function CommandPalette({ open, onOpenChange, onToggleSidebar }: CommandPaletteProps) {
  const router = useRouter();
  const { setTheme } = useTheme();

  const run = (action: () => void) => {
    onOpenChange(false);
    action();
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent
        showClose={false}
        className="max-w-xl overflow-hidden p-0"
        aria-describedby="cmdk-desc"
      >
        <DialogTitle className="sr-only">Command palette</DialogTitle>
        <DialogDescription id="cmdk-desc" className="sr-only">
          Search pages and run commands. Use arrow keys to move and Enter to select.
        </DialogDescription>
        <Command
          label="Command palette"
          loop
          className="flex max-h-[min(70vh,32rem)] flex-col [&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:pt-2 [&_[cmdk-group-heading]]:pb-1 [&_[cmdk-group-heading]]:text-[11px] [&_[cmdk-group-heading]]:font-medium [&_[cmdk-group-heading]]:tracking-wide [&_[cmdk-group-heading]]:text-fg-muted [&_[cmdk-group-heading]]:uppercase"
        >
          <div className="flex items-center gap-2 border-b border-border px-4">
            <Command.Input
              autoFocus
              placeholder="Search pages or type a command…"
              className="h-12 flex-1 bg-transparent text-sm text-fg outline-none placeholder:text-fg-muted"
            />
            <Kbd>Esc</Kbd>
          </div>

          <Command.List className="flex-1 overflow-y-auto p-2">
            <Command.Empty className="px-2 py-8 text-center text-sm text-fg-muted">
              No matching pages or commands.
            </Command.Empty>

            <Command.Group heading="Actions">
              <PaletteItem
                icon={<Sparkles />}
                label="Start a new task"
                keywords={["ask", "task", "agent", "command center"]}
                onSelect={() => run(() => router.push("/command-center"))}
              />
              <PaletteItem
                icon={<CheckCircle2 />}
                label="Open approvals"
                keywords={["review", "approve", "reject"]}
                onSelect={() => run(() => router.push("/approvals"))}
              />
              <PaletteItem
                icon={<PanelLeft />}
                label="Toggle sidebar"
                keywords={["collapse", "expand"]}
                onSelect={() => run(onToggleSidebar)}
              />
            </Command.Group>

            {NAVIGATION.map((group) => (
              <Command.Group key={group.id} heading={group.label}>
                {group.items.map((item) => (
                  <PaletteItem
                    key={item.id}
                    icon={<item.icon />}
                    label={item.title}
                    hint={item.availability === "planned" ? `Phase ${item.phase}` : undefined}
                    keywords={[group.label, ...(item.keywords ?? [])]}
                    onSelect={() => run(() => router.push(item.href))}
                  />
                ))}
              </Command.Group>
            ))}

            <Command.Group heading="Settings">
              {SECONDARY_PAGES.map((item) => (
                <PaletteItem
                  key={item.id}
                  icon={<item.icon />}
                  label={item.title}
                  keywords={item.keywords ?? []}
                  onSelect={() => run(() => router.push(item.href))}
                />
              ))}
              <PaletteItem
                icon={<Moon />}
                label="Theme: Dark"
                keywords={["appearance", "mode"]}
                onSelect={() => run(() => applyTheme(setTheme, "dark"))}
              />
              <PaletteItem
                icon={<Sun />}
                label="Theme: Light"
                keywords={["appearance", "mode"]}
                onSelect={() => run(() => applyTheme(setTheme, "light"))}
              />
              <PaletteItem
                icon={<Monitor />}
                label="Theme: System"
                keywords={["appearance", "mode", "auto"]}
                onSelect={() => run(() => applyTheme(setTheme, "system"))}
              />
            </Command.Group>
          </Command.List>

          <div className="flex items-center justify-between gap-4 border-t border-border px-4 py-2 text-[11px] text-fg-muted">
            <span>Jump to any page, or change the theme.</span>
            <span className="hidden shrink-0 items-center gap-1 sm:flex">
              <CornerDownLeft className="size-3" /> to select
            </span>
          </div>
        </Command>
      </DialogContent>
    </Dialog>
  );
}

function PaletteItem({
  icon,
  label,
  hint,
  keywords,
  onSelect,
}: {
  icon: ReactNode;
  label: string;
  hint?: string | undefined;
  keywords: string[];
  onSelect: () => void;
}) {
  return (
    <Command.Item
      value={label}
      keywords={keywords}
      onSelect={onSelect}
      className="flex h-9 cursor-default items-center gap-2.5 rounded-md px-2 text-sm text-fg-secondary select-none data-[selected=true]:bg-surface-hover data-[selected=true]:text-fg [&_svg]:size-4 [&_svg]:shrink-0 [&_svg]:text-fg-muted"
    >
      {icon}
      <span className="flex-1 truncate">{label}</span>
      {hint ? <span className="text-[11px] text-fg-muted">{hint}</span> : null}
    </Command.Item>
  );
}
