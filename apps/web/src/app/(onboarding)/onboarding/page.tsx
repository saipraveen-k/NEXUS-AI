import { Building2, ShieldCheck } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";

import { CreateOrganizationForm } from "@/components/onboarding/create-organization-form";
import { BrandMark } from "@/components/shell/brand";
import { getSession } from "@/lib/api/server";

export const metadata: Metadata = { title: "Set up your organization" };

export default async function OnboardingPage({
  searchParams,
}: {
  searchParams: Promise<{ new?: string }>;
}) {
  const user = await getSession();
  if (!user) redirect("/sign-in?next=/onboarding");
  const addingAnother = (await searchParams).new === "1";
  if (user.memberships.length > 0 && !addingAnother) redirect("/");

  const firstName = user.full_name.split(" ")[0] ?? user.full_name;

  return (
    <div className="flex min-h-dvh flex-col items-center justify-center bg-bg px-4 py-12">
      <div className="w-full max-w-md">
        <div className="mb-8 flex items-center gap-3">
          <BrandMark className="size-8" />
          <div>
            <p className="text-xs text-fg-muted">
              {addingAnother ? "New organization" : "Step 1 of 1"}
            </p>
            <h1 className="text-lg font-semibold tracking-tight text-fg">
              {addingAnother ? "Create another organization" : `Welcome, ${firstName}`}
            </h1>
          </div>
        </div>

        <div className="rounded-xl border border-border bg-surface p-6 shadow-elevated sm:p-7">
          <div className="mb-5 flex gap-3">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-lg border border-border bg-bg-subtle text-accent">
              <Building2 className="size-4" strokeWidth={1.75} />
            </span>
            <p className="text-[13px] leading-relaxed text-fg-secondary">
              An organization is a private workspace. Its data, agents and members are isolated from
              every other organization at the database level.
            </p>
          </div>
          <CreateOrganizationForm />
        </div>

        <p className="mt-4 flex items-center justify-center gap-1.5 text-xs text-fg-muted">
          <ShieldCheck className="size-3.5" aria-hidden />
          You&apos;ll be the owner. Invite teammates once invitations are available.
        </p>
        {addingAnother ? (
          <p className="mt-6 text-center text-[13px]">
            <Link href="/" className="text-fg-secondary hover:text-fg">
              Cancel
            </Link>
          </p>
        ) : null}
      </div>
    </div>
  );
}
