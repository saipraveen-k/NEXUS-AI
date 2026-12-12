"use client";

import { DEFAULT_ROUTING_POLICY, type IntelligenceStatus, roleAtLeast } from "@nexus/shared-types";
import { useState } from "react";

import { useSession } from "@/components/providers/session-provider";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, fieldControlProps } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import type { SavePolicy } from "@/hooks/use-intelligence";
import { rupeeInputToUsd, USD_TO_INR, usdToRupeeInput } from "@/lib/ai-cost";
import { cn } from "@/lib/utils";

import { formatMoney, providerLabel, SaveState } from "./shared";

const day = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", timeZone: "UTC" });

function amountError(value: string): string | undefined {
  const text = value.trim();
  if (text === "") return undefined;
  if (!/^\d+(\.\d{1,2})?$/.test(text)) return "Enter rupees, such as 400 or 25.50.";
  const amount = Number(text);
  return amount <= 0 || amount > MAX_RUPEES
    ? "Enter more than 0 and at most 93,00,000."
    : undefined;
}

const MAX_RUPEES = 100_000 * USD_TO_INR; // the API's limit, in dollars

/** The dollar text to save. An untouched limit keeps its exact stored value. */
function toUsd(text: string, stored: string | null | undefined): string | null {
  const typed = text.trim();
  if (!typed) return null;
  return stored && typed === usdToRupeeInput(stored) ? stored : rupeeInputToUsd(typed);
}

const FIELDS = [
  ["monthly_budget_usd", "Monthly budget", "For the whole organization. Resets on the 1st (UTC)."],
  ["max_task_cost_usd", "Limit per task", "Across every model call in one task."],
  ["max_attempt_cost_usd", "Limit per model call", "Compared with the most the call could cost."],
] as const;
type FieldKey = (typeof FIELDS)[number][0];

export function BudgetTab({ status, save }: { status: IntelligenceStatus; save: SavePolicy }) {
  const { organization } = useSession();
  const readOnly = !roleAtLeast(organization.role, "admin");
  const { budget } = status;
  const start = status.policy ?? DEFAULT_ROUTING_POLICY;
  const startProviders: Record<string, string> = start.provider_budgets_usd;

  const [amounts, setAmounts] = useState<Record<FieldKey, string>>({
    monthly_budget_usd: usdToRupeeInput(start.monthly_budget_usd),
    max_task_cost_usd: usdToRupeeInput(start.max_task_cost_usd),
    max_attempt_cost_usd: usdToRupeeInput(start.max_attempt_cost_usd),
  });
  const [byProvider, setByProvider] = useState<Record<string, string>>(
    Object.fromEntries(status.providers.map((p) => [p.id, usdToRupeeInput(startProviders[p.id])])),
  );
  const invalid = [...Object.values(amounts), ...Object.values(byProvider)].some(
    (value) => amountError(value) !== undefined,
  );

  const counted = Number(budget.spent_usd) + Number(budget.held_usd);
  const limit = budget.limit_usd === null ? null : Number(budget.limit_usd);
  const full = limit !== null && counted >= limit;

  return (
    <div className="max-w-3xl space-y-4">
      <Card>
        <CardHeader className="flex-col items-start gap-0.5">
          <CardTitle>This month</CardTitle>
          <CardDescription>
            {day.format(new Date(budget.period_start))} to {day.format(new Date(budget.period_end))}
            . Estimated at list price; your provider&apos;s invoice is the actual bill.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-3 text-[13px]">
          <dl className="grid gap-3 sm:grid-cols-3">
            <Amount label="Spent" value={formatMoney(budget.spent_usd)} />
            <Amount label="Held" value={formatMoney(budget.held_usd)} />
            <Amount
              label="Monthly budget"
              value={budget.limit_usd === null ? "No limit" : formatMoney(budget.limit_usd)}
            />
          </dl>
          {limit !== null ? (
            <div
              className="h-1.5 overflow-hidden rounded-full bg-surface-elevated"
              role="progressbar"
              aria-label="Monthly budget used"
              aria-valuemin={0}
              aria-valuemax={limit}
              aria-valuenow={Math.min(counted, limit)}
            >
              <div
                className={cn("h-full rounded-full", full ? "bg-warning" : "bg-accent")}
                style={{ width: `${Math.min(100, (counted / limit) * 100)}%` }}
              />
            </div>
          ) : null}
          <p className="text-xs text-fg-muted">
            &quot;Held&quot; is the most that running calls could cost
            {budget.unknown_cost_calls
              ? `, plus ${budget.unknown_cost_calls} finished ${budget.unknown_cost_calls === 1 ? "call" : "calls"} whose cost the provider didn't report`
              : ""}
            . It counts against the budget.
          </p>
        </CardContent>
      </Card>

      <form
        onSubmit={(event) => {
          event.preventDefault();
          if (invalid) return;
          save.mutate({
            ...Object.fromEntries(FIELDS.map(([key]) => [key, toUsd(amounts[key], start[key])])),
            provider_budgets_usd: Object.fromEntries(
              Object.entries(byProvider)
                .map(([id, value]) => [id, toUsd(value, startProviders[id])])
                .filter(([, value]) => value),
            ),
          });
        }}
      >
        <Card>
          <CardHeader className="flex-col items-start gap-0.5">
            <CardTitle>Limits</CardTitle>
            <CardDescription>
              In rupees, at ₹{USD_TO_INR} per US dollar; leave empty for no limit. A call that could
              go over is moved to a cheaper model, or the task stops before spending.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {readOnly ? (
              <p className="text-xs text-fg-muted">
                Read-only. Admins and owners can change limits.
              </p>
            ) : null}
            <div className="grid gap-4 sm:grid-cols-2">
              {FIELDS.map(([key, label, hint]) => (
                <MoneyField
                  key={key}
                  id={key}
                  label={label}
                  hint={hint}
                  value={amounts[key]}
                  disabled={readOnly}
                  onChange={(value) => setAmounts({ ...amounts, [key]: value })}
                />
              ))}
              {status.providers.map((provider) => (
                <MoneyField
                  key={provider.id}
                  id={`budget-${provider.id}`}
                  label={`${providerLabel(provider.id)} per month`}
                  hint={`Counted so far: ${formatMoney(budget.by_provider[provider.id] ?? "0")}`}
                  value={byProvider[provider.id] ?? ""}
                  disabled={readOnly}
                  onChange={(value) => setByProvider({ ...byProvider, [provider.id]: value })}
                />
              ))}
            </div>
            <SaveState save={save} />
            {!readOnly ? (
              <Button type="submit" variant="primary" disabled={invalid || save.isPending}>
                {save.isPending ? "Saving…" : "Save limits"}
              </Button>
            ) : null}
          </CardContent>
        </Card>
      </form>
    </div>
  );
}

function Amount({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-fg-muted">{label}</dt>
      <dd className="text-lg font-medium text-fg tabular-nums">{value}</dd>
    </div>
  );
}

function MoneyField({
  id,
  label,
  hint,
  value,
  disabled,
  onChange,
}: {
  id: string;
  label: string;
  hint: string;
  value: string;
  disabled: boolean;
  onChange: (value: string) => void;
}) {
  const error = amountError(value);
  return (
    <Field id={id} label={label} hint={hint} error={error}>
      <Input
        {...fieldControlProps(id, error, true)}
        inputMode="decimal"
        placeholder="No limit"
        disabled={disabled}
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />
    </Field>
  );
}
