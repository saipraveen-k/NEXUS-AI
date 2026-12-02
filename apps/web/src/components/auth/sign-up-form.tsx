"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import {
  authResponseSchema,
  PASSWORD_MIN_LENGTH,
  type SignUpInput,
  signUpSchema,
} from "@nexus/shared-types";
import { Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { type Path, useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { ApiError, apiRequest, fieldErrors } from "@/lib/api/client";
import { safeRedirectPath } from "@/lib/safe-redirect";

export function SignUpForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const next = searchParams.get("next");
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<SignUpInput>({
    resolver: zodResolver(signUpSchema),
    defaultValues: { full_name: "", email: "", password: "" },
  });

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await apiRequest("/auth/register", {
        method: "POST",
        body: values,
        schema: authResponseSchema,
        skipAuthRefresh: true,
      });
      // New accounts have no organization yet, unless they came from an invitation link.
      router.replace(next ? safeRedirectPath(next) : "/onboarding");
      router.refresh();
    } catch (error) {
      const perField = fieldErrors(error);
      const known = Object.entries(perField).filter(([field]) => field in values);
      for (const [field, message] of known) {
        setError(field as Path<SignUpInput>, { message });
      }
      if (known.length === 0) {
        setFormError(
          error instanceof ApiError ? error.message : "Sign-up failed. Please try again.",
        );
      }
    }
  });

  return (
    <div className="rounded-xl border border-border bg-surface p-6 shadow-elevated sm:p-7">
      <div className="mb-6 space-y-1">
        <h1 className="text-lg font-semibold tracking-tight text-fg">Create your account</h1>
        <p className="text-[13px] text-fg-secondary">You&apos;ll set up your organization next.</p>
      </div>
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        {formError ? <FormAlert>{formError}</FormAlert> : null}
        <Field id="full_name" label="Full name" error={errors.full_name?.message}>
          <Input
            {...fieldControlProps("full_name", errors.full_name?.message)}
            autoComplete="name"
            autoFocus
            {...register("full_name")}
          />
        </Field>
        <Field id="email" label="Work email" error={errors.email?.message}>
          <Input
            {...fieldControlProps("email", errors.email?.message)}
            type="email"
            autoComplete="email"
            placeholder="you@company.com"
            {...register("email")}
          />
        </Field>
        <Field
          id="password"
          label="Password"
          error={errors.password?.message}
          hint={`At least ${PASSWORD_MIN_LENGTH} characters. A passphrase works well.`}
        >
          <Input
            {...fieldControlProps("password", errors.password?.message, true)}
            type="password"
            autoComplete="new-password"
            {...register("password")}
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
          {isSubmitting ? "Creating account…" : "Create account"}
        </Button>
      </form>
      <p className="mt-6 text-center text-[13px] text-fg-secondary">
        Already have an account?{" "}
        <Link
          href={next ? `/sign-in?next=${encodeURIComponent(next)}` : "/sign-in"}
          className="font-medium text-accent hover:underline"
        >
          Sign in
        </Link>
      </p>
    </div>
  );
}
