"use client";

import { CheckCircle2, Loader2, MailCheck } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { FormAlert } from "@/components/ui/field";
import { ApiError, apiRequest } from "@/lib/api/client";

/** Confirms on a click, not on page load: mail scanners that open links can't use it up. */
export function VerifyEmail() {
  const token = useSearchParams().get("token") ?? "";
  const [state, setState] = useState<"idle" | "busy" | "done">("idle");
  const [error, setError] = useState<string | null>(null);

  async function confirm() {
    setState("busy");
    setError(null);
    try {
      await apiRequest("/auth/verify-email", {
        method: "POST",
        body: { token },
        schema: z.undefined(),
        skipAuthRefresh: true,
      });
      setState("done");
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Something went wrong. Try again.");
      setState("idle");
    }
  }

  return (
    <div className="rounded-xl border border-border bg-surface p-6 shadow-elevated sm:p-7">
      <h1 className="mb-1 text-lg font-semibold tracking-tight text-fg">Confirm your email</h1>
      {state === "done" ? (
        <div role="status" className="mt-4 space-y-4 text-[13px]">
          <p className="flex gap-2 text-fg">
            <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" aria-hidden />
            Your email address is verified.
          </p>
          <Button asChild variant="primary" size="lg" className="w-full">
            <Link href="/">Continue to NEXUS AI</Link>
          </Button>
        </div>
      ) : !token ? (
        <div className="mt-4">
          <FormAlert>This page needs the link from the verification email.</FormAlert>
        </div>
      ) : (
        <div className="mt-4 space-y-4 text-[13px] text-fg-secondary">
          <p className="flex gap-2">
            <MailCheck className="mt-0.5 size-4 shrink-0 text-accent" aria-hidden />
            Confirm that you received this link at your email address.
          </p>
          {error ? (
            <FormAlert>
              {error} You can request a new link from the banner after signing in.
            </FormAlert>
          ) : null}
          <Button
            variant="primary"
            size="lg"
            className="w-full"
            disabled={state === "busy"}
            onClick={confirm}
          >
            {state === "busy" ? <Loader2 className="animate-spin" /> : null}
            Confirm my email
          </Button>
        </div>
      )}
    </div>
  );
}
