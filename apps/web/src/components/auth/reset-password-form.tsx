"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { type ResetPasswordInput, resetPasswordSchema } from "@nexus/shared-types";
import { CheckCircle2, Loader2 } from "lucide-react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { ApiError, apiRequest } from "@/lib/api/client";

export function ResetPasswordForm() {
  const token = useSearchParams().get("token") ?? "";
  const [done, setDone] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ResetPasswordInput>({
    resolver: zodResolver(resetPasswordSchema),
    defaultValues: { password: "", confirm: "" },
  });

  const onSubmit = handleSubmit(async ({ password }) => {
    setFormError(null);
    try {
      await apiRequest("/auth/password/reset", {
        method: "POST",
        body: { token, password },
        schema: z.undefined(),
        skipAuthRefresh: true,
      });
      setDone(true);
    } catch (error) {
      setFormError(error instanceof ApiError ? error.message : "Something went wrong. Try again.");
    }
  });

  return (
    <div className="rounded-xl border border-border bg-surface p-6 shadow-elevated sm:p-7">
      <div className="mb-6 space-y-1">
        <h1 className="text-lg font-semibold tracking-tight text-fg">Choose a new password</h1>
        <p className="text-[13px] text-fg-secondary">
          Every device signed in to your account will be signed out.
        </p>
      </div>
      {done ? (
        <div role="status" className="space-y-4 text-[13px]">
          <p className="flex gap-2 text-fg">
            <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-success" aria-hidden />
            Your password was changed. Sign in with the new one.
          </p>
          <Button asChild variant="primary" size="lg" className="w-full">
            <Link href="/sign-in">Sign in</Link>
          </Button>
        </div>
      ) : !token ? (
        <FormAlert>
          This page needs the link from the reset email.{" "}
          <Link href="/forgot-password" className="underline">
            Request a new link
          </Link>
          .
        </FormAlert>
      ) : (
        <form onSubmit={onSubmit} noValidate className="space-y-4">
          {formError ? (
            <FormAlert>
              {formError}{" "}
              <Link href="/forgot-password" className="underline">
                Request a new link
              </Link>
            </FormAlert>
          ) : null}
          <Field id="password" label="New password" error={errors.password?.message}>
            <Input
              {...fieldControlProps("password", errors.password?.message)}
              type="password"
              autoComplete="new-password"
              autoFocus
              {...register("password")}
            />
          </Field>
          <Field id="confirm" label="Repeat the new password" error={errors.confirm?.message}>
            <Input
              {...fieldControlProps("confirm", errors.confirm?.message)}
              type="password"
              autoComplete="new-password"
              {...register("confirm")}
            />
          </Field>
          <Button
            type="submit"
            variant="primary"
            size="lg"
            className="w-full"
            disabled={isSubmitting}
          >
            {isSubmitting ? <Loader2 className="animate-spin" /> : null}
            {isSubmitting ? "Saving…" : "Set new password"}
          </Button>
        </form>
      )}
    </div>
  );
}
