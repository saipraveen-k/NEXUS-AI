"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import {
  emailDeliveryNote,
  type ForgotPasswordInput,
  forgotPasswordSchema,
} from "@nexus/shared-types";
import { Loader2, MailCheck } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { ApiError, apiRequest } from "@/lib/api/client";

import { useAuthOptions } from "./use-auth-options";

export function ForgotPasswordForm() {
  const options = useAuthOptions();
  const [sentTo, setSentTo] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ForgotPasswordInput>({
    resolver: zodResolver(forgotPasswordSchema),
    defaultValues: { email: "" },
  });
  const note = options.data ? emailDeliveryNote(options.data.email_delivery) : null;

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await apiRequest("/auth/password/forgot", {
        method: "POST",
        body: values,
        schema: z.null(),
        skipAuthRefresh: true,
      });
      setSentTo(values.email);
    } catch (error) {
      setFormError(error instanceof ApiError ? error.message : "Something went wrong. Try again.");
    }
  });

  return (
    <div className="rounded-xl border border-border bg-surface p-6 shadow-elevated sm:p-7">
      <div className="mb-6 space-y-1">
        <h1 className="text-lg font-semibold tracking-tight text-fg">Reset your password</h1>
        <p className="text-[13px] text-fg-secondary">
          We&apos;ll email a link to choose a new password.
        </p>
      </div>
      {sentTo ? (
        <div role="status" className="space-y-3 text-[13px] text-fg-secondary">
          <p className="flex gap-2 text-fg">
            <MailCheck className="mt-0.5 size-4 shrink-0 text-success" aria-hidden />
            <span>
              If an account exists for <span className="font-medium">{sentTo}</span>, a reset link
              is on its way. It works once and expires within the hour.
            </span>
          </p>
          {note ? <p className="text-warning">{note}</p> : null}
        </div>
      ) : (
        <form onSubmit={onSubmit} noValidate className="space-y-4">
          {formError ? <FormAlert>{formError}</FormAlert> : null}
          {note && options.data?.email_delivery === "off" ? <FormAlert>{note}</FormAlert> : null}
          <Field id="email" label="Email" error={errors.email?.message}>
            <Input
              {...fieldControlProps("email", errors.email?.message)}
              type="email"
              autoComplete="email"
              autoFocus
              placeholder="you@company.com"
              {...register("email")}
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
            {isSubmitting ? "Sending…" : "Send reset link"}
          </Button>
        </form>
      )}
      <p className="mt-6 text-center text-[13px] text-fg-secondary">
        <Link href="/sign-in" className="font-medium text-accent hover:underline">
          Back to sign in
        </Link>
      </p>
    </div>
  );
}
