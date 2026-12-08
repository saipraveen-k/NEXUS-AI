"use client";

import {
  type ExchangeRateForm,
  exchangeRateFormSchema,
  type FinanceSummary,
  formatMoney,
} from "@nexus/shared-types";
import { Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useDeleteExchangeRate,
  useExchangeRates,
  useRecordExchangeRate,
} from "@/hooks/use-finance";

import { formatCalendarDate, isoDate, NetAmount, Stat, TD, TH } from "./shared";

type Converted = NonNullable<FinanceSummary["converted"]>;

/** Totals in one currency, with the recorded rates that produced them. */
export function ConvertedTotals({ converted }: { converted: Converted }) {
  const c = converted.currency;
  return (
    <div className="space-y-2" aria-label={`Totals in ${c}`} role="group">
      {converted.complete &&
      converted.income_minor !== null &&
      converted.expense_minor !== null &&
      converted.net_minor !== null ? (
        <div className="grid gap-3 sm:grid-cols-3">
          <Stat
            label={`Income in ${c}`}
            value={formatMoney(converted.income_minor, c)}
            caption="Converted with recorded rates"
          />
          <Stat
            label={`Expenses in ${c}`}
            value={formatMoney(converted.expense_minor, c)}
            caption="Converted with recorded rates"
          />
          <Stat
            label={`Net in ${c}`}
            value={<NetAmount amountMinor={converted.net_minor} currency={c} />}
            caption="Income minus expenses"
          />
        </div>
      ) : (
        <FormAlert>
          Can&apos;t show totals in {c}: no exchange rate is recorded for{" "}
          {converted.missing.join(", ")} on or before the end of this period. Record one below;
          nothing is estimated.
        </FormAlert>
      )}
      {converted.rates.length > 0 ? (
        <p className="text-xs text-fg-muted">
          Rates used:{" "}
          {converted.rates
            .map(
              (r) =>
                `1 ${r.from_currency} = ${r.rate} ${r.to_currency} (${formatCalendarDate(
                  r.effective_on,
                )}, ${r.source}${r.inverted ? ", from the inverse rate" : ""})`,
            )
            .join("; ")}
          .
        </p>
      ) : null}
    </div>
  );
}

const EMPTY = (): ExchangeRateForm => ({
  base_currency: "",
  quote_currency: "",
  rate: "",
  effective_on: isoDate(new Date()),
  source: "",
});

/** Rates the organization recorded. Admins add and delete them. */
export function ExchangeRatesCard({ isAdmin }: { isAdmin: boolean }) {
  const rates = useExchangeRates();
  const record = useRecordExchangeRate();
  const remove = useDeleteExchangeRate();
  const [form, setForm] = useState<ExchangeRateForm>(EMPTY);
  const [errors, setErrors] = useState<Record<string, string>>({});

  const set = (key: keyof ExchangeRateForm) => (e: { target: { value: string } }) =>
    setForm((f) => ({ ...f, [key]: e.target.value }));

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    const parsed = exchangeRateFormSchema.safeParse(form);
    if (!parsed.success) {
      setErrors(Object.fromEntries(parsed.error.issues.map((i) => [String(i.path[0]), i.message])));
      return;
    }
    setErrors({});
    record.mutate(parsed.data, { onSuccess: () => setForm(EMPTY()) });
  };

  return (
    <Card>
      <CardHeader className="flex-col items-start gap-0.5">
        <CardTitle>Exchange rates</CardTitle>
        <CardDescription>
          Rates your team recorded, used to show totals in one currency. A period uses the latest
          rate on or before its end date. Rates are never fetched or guessed.
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        {rates.isPending ? (
          <Skeleton className="h-16" />
        ) : rates.isError ? (
          <FormAlert>{rates.error.message}</FormAlert>
        ) : rates.data.length === 0 ? (
          <p className="text-[13px] text-fg-muted">No rates recorded yet.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-[13px]">
              <thead className="border-y border-border bg-bg-subtle text-left text-fg-secondary">
                <tr>
                  <th className={TH}>Rate</th>
                  <th className={TH}>From</th>
                  <th className={TH}>Source</th>
                  {isAdmin ? (
                    <th className={TH}>
                      <span className="sr-only">Actions</span>
                    </th>
                  ) : null}
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {rates.data.map((r) => (
                  <tr key={r.id}>
                    <td className={`${TD} tabular-nums`}>
                      1 {r.base_currency} = {r.rate} {r.quote_currency}
                    </td>
                    <td className={TD}>{formatCalendarDate(r.effective_on)}</td>
                    <td className={`${TD} text-fg-secondary`}>
                      {r.source}
                      {r.created_by ? ` · ${r.created_by.full_name}` : ""}
                    </td>
                    {isAdmin ? (
                      <td className={`${TD} text-right`}>
                        <Button
                          size="sm"
                          variant="ghost"
                          disabled={remove.isPending}
                          onClick={() => remove.mutate(r.id)}
                          aria-label={`Delete the ${r.base_currency}/${r.quote_currency} rate from ${r.effective_on}`}
                        >
                          <Trash2 />
                        </Button>
                      </td>
                    ) : null}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        {remove.isError ? <FormAlert>{remove.error.message}</FormAlert> : null}

        {isAdmin ? (
          <form onSubmit={onSubmit} noValidate className="space-y-3">
            {record.isError ? <FormAlert>{record.error.message}</FormAlert> : null}
            <div className="grid gap-3 sm:grid-cols-[6rem_6rem_1fr_10rem]">
              <Field id="fx-base" label="1 of" error={errors.base_currency}>
                <Input
                  value={form.base_currency}
                  onChange={set("base_currency")}
                  placeholder="EUR"
                  maxLength={3}
                  {...fieldControlProps("fx-base", errors.base_currency)}
                />
              </Field>
              <Field id="fx-quote" label="In" error={errors.quote_currency}>
                <Input
                  value={form.quote_currency}
                  onChange={set("quote_currency")}
                  placeholder="USD"
                  maxLength={3}
                  {...fieldControlProps("fx-quote", errors.quote_currency)}
                />
              </Field>
              <Field id="fx-rate" label="Rate" error={errors.rate}>
                <Input
                  inputMode="decimal"
                  value={form.rate}
                  onChange={set("rate")}
                  placeholder="1.0825"
                  {...fieldControlProps("fx-rate", errors.rate)}
                />
              </Field>
              <Field id="fx-date" label="From" error={errors.effective_on}>
                <Input
                  type="date"
                  value={form.effective_on}
                  onChange={set("effective_on")}
                  {...fieldControlProps("fx-date", errors.effective_on)}
                />
              </Field>
            </div>
            <Field id="fx-source" label="Source" error={errors.source}>
              <Input
                value={form.source}
                onChange={set("source")}
                placeholder="e.g. ECB reference rate, bank statement"
                maxLength={120}
                {...fieldControlProps("fx-source", errors.source)}
              />
            </Field>
            <Button type="submit" variant="secondary" disabled={record.isPending}>
              Record rate
            </Button>
          </form>
        ) : (
          <p className="text-xs text-fg-muted">Admins and owners record exchange rates.</p>
        )}
      </CardContent>
    </Card>
  );
}
