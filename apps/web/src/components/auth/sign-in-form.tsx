"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { authResponseSchema, type SignInInput, signInSchema } from "@nexus/shared-types";
import { Loader2 } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";

import { Button } from "@/components/ui/button";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { ApiError, apiRequest } from "@/lib/api/client";
import { safeRedirectPath } from "@/lib/safe-redirect";

export function SignInForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<SignInInput>({
    resolver: zodResolver(signInSchema),
    defaultValues: { email: "", password: "" },
  });

  const onSubmit = handleSubmit(async (values) => {
    setFormError(null);
    try {
      await apiRequest("/auth/login", {
        method: "POST",
        body: values,
        schema: authResponseSchema,
        skipAuthRefresh: true,
      });
      router.replace(safeRedirectPath(searchParams.get("next")));
      router.refresh();
    } catch (error) {
      setFormError(error instanceof ApiError ? error.message : "Sign-in failed. Please try again.");
    }
  });

  return (
    <div className="rounded-xl border border-border bg-surface p-6 shadow-elevated sm:p-7">
      <div className="mb-6 space-y-1">
        <h1 className="text-lg font-semibold tracking-tight text-fg">Sign in</h1>
        <p className="text-[13px] text-fg-secondary">Welcome back to your workspace.</p>
      </div>
      <form onSubmit={onSubmit} noValidate className="space-y-4">
        {formError ? <FormAlert>{formError}</FormAlert> : null}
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
        <Field id="password" label="Password" error={errors.password?.message}>
          <Input
            {...fieldControlProps("password", errors.password?.message)}
            type="password"
            autoComplete="current-password"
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
          {isSubmitting ? "Signing in…" : "Sign in"}
        </Button>
      </form>
      <p className="mt-6 text-center text-[13px] text-fg-secondary">
        New to NEXUS AI?{" "}
        <Link
          href={
            searchParams.get("next")
              ? `/sign-up?next=${encodeURIComponent(searchParams.get("next") ?? "")}`
              : "/sign-up"
          }
          className="font-medium text-accent hover:underline"
        >
          Create an account
        </Link>
      </p>
    </div>
  );
}
