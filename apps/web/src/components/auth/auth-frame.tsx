import { BookOpenCheck, Network, ShieldCheck } from "lucide-react";
import type { ReactNode } from "react";

import { BrandMark } from "@/components/shell/brand";
import { ThemeMenu } from "@/components/shell/theme-toggle";

const POINTS = [
  {
    icon: Network,
    title: "A team of specialist agents",
    text: "A Supervisor plans the work and hands each part to the right agent.",
  },
  {
    icon: BookOpenCheck,
    title: "Answers from your own business",
    text: "Agents read your documents, customers and ledger, and show their sources.",
  },
  {
    icon: ShieldCheck,
    title: "Nothing changes without you",
    text: "Every action waits for approval, and runs exactly as you approved it.",
  },
] as const;

function Wordmark({ className }: { className?: string }) {
  return (
    <p className={className}>
      NEXUS <span className="text-fg-muted">AI</span>
    </p>
  );
}

/**
 * Split-screen frame for sign-in, sign-up and account pages. The brand panel shows from `lg`
 * up; smaller screens get a single focused column.
 */
export function AuthFrame({
  children,
  width = "sm",
}: {
  children: ReactNode;
  width?: "sm" | "md";
}) {
  return (
    <div className="grid min-h-dvh bg-bg lg:grid-cols-[minmax(0,5fr)_minmax(0,6fr)]">
      <aside
        aria-label="About NEXUS AI"
        className="relative hidden overflow-hidden border-r border-border bg-sidebar lg:flex lg:flex-col lg:justify-between lg:p-12 xl:p-16"
      >
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0"
          style={{
            background:
              "radial-gradient(70% 55% at 15% 0%, var(--glow) 0%, transparent 70%), radial-gradient(50% 40% at 100% 100%, var(--accent-secondary-subtle) 0%, transparent 70%)",
          }}
        />
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 opacity-[0.35]"
          style={{
            backgroundImage:
              "linear-gradient(var(--border) 1px, transparent 1px), linear-gradient(90deg, var(--border) 1px, transparent 1px)",
            backgroundSize: "48px 48px",
            maskImage: "radial-gradient(80% 60% at 30% 30%, black, transparent)",
          }}
        />

        <div className="relative flex items-center gap-2.5">
          <BrandMark className="size-8" />
          <Wordmark className="text-sm font-semibold tracking-[0.08em] text-fg" />
        </div>

        <div className="relative max-w-md space-y-10">
          <div className="space-y-4">
            <p className="text-xs font-medium tracking-[0.14em] text-accent-secondary uppercase">
              The Autonomous Business Operating System
            </p>
            <h2 className="text-4xl leading-[1.1] font-semibold tracking-tight text-balance text-fg xl:text-[2.75rem]">
              Your AI Workforce.
              <br />
              One Business Brain.
            </h2>
          </div>
          <ul className="space-y-5">
            {POINTS.map(({ icon: Icon, title, text }) => (
              <li key={title} className="flex gap-3.5">
                <span className="flex size-9 shrink-0 items-center justify-center rounded-lg border border-border bg-surface text-accent shadow-card">
                  <Icon className="size-4" strokeWidth={1.75} aria-hidden />
                </span>
                <span>
                  <span className="block text-sm font-medium text-fg">{title}</span>
                  <span className="block text-sm leading-relaxed text-fg-secondary">{text}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>

        <p className="relative text-xs text-fg-muted">Built for small and medium businesses.</p>
      </aside>

      <main className="relative flex min-w-0 flex-col">
        <div className="flex items-center justify-between px-4 pt-4 sm:px-6">
          <div className="flex items-center gap-2 lg:invisible">
            <BrandMark className="size-7" />
            <Wordmark className="text-[13px] font-semibold tracking-[0.08em] text-fg" />
          </div>
          <ThemeMenu />
        </div>
        <div className="flex flex-1 items-center justify-center px-4 py-10 sm:px-6">
          <div className={width === "md" ? "w-full max-w-md" : "w-full max-w-sm"}>{children}</div>
        </div>
        <p className="safe-bottom px-4 text-center text-xs text-fg-muted lg:hidden">
          Your AI Workforce. One Business Brain.
        </p>
      </main>
    </div>
  );
}
