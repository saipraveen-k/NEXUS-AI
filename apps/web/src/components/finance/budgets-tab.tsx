"use client";

import {
  type BudgetLine,
  currencyCodeSchema,
  DEFAULT_CURRENCY,
  formatMoney,
  formatRateBps,
  minorToDecimal,
  parseMoney,
} from "@nexus/shared-types";
import { Loader2, PiggyBank, Plus, Trash2 } from "lucide-react";
import { type FormEvent, useId, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import {
  useBudgets,
  useDeleteBudget,
  useFinanceCategories,
  useSetBudget,
} from "@/hooks/use-finance";
import { cn } from "@/lib/utils";

import { formatMonth, LoadError, localToday, NetAmount, TD, TH } from "./shared";

export function BudgetsTab({ isAdmin }: { isAdmin: boolean }) {
  const [month, setMonth] = useState(() => localToday().slice(0, 7));
  const monthStart = `${month}-01`;
  const budgets = useBudgets(monthStart);
  const remove = useDeleteBudget();
  const [editing, setEditing] = useState<{ line: BudgetLine | null } | null>(null);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <label className="space-y-1 text-[13px] text-fg-secondary">
          <span className="block">Month</span>
          <Input
            type="month"
            className="w-44"
            value={month}
            onChange={(e) => e.target.value && setMonth(e.target.value)}
          />
        </label>
        {isAdmin ? (
          <Button size="sm" variant="primary" onClick={() => setEditing({ line: null })}>
            <Plus /> Budget
          </Button>
        ) : null}
      </div>

      {budgets.isPending ? (
        <Skeleton className="h-48" />
      ) : budgets.isError ? (
        <LoadError what="budgets" error={budgets.error} retry={() => void budgets.refetch()} />
      ) : budgets.data.lines.length === 0 ? (
        <Card>
          <EmptyState
            icon={PiggyBank}
            title={`No budgets or spending in ${formatMonth(monthStart)}`}
            description={
              isAdmin
                ? "Set a monthly budget per expense category to compare it with what was actually spent."
                : "An admin can set monthly budgets per expense category."
            }
          />
        </Card>
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-[13px]">
            <thead className="border-b border-border bg-bg-subtle text-left text-fg-secondary">
              <tr>
                <th className={TH}>Category</th>
                <th className={`${TH} text-right`}>Budget</th>
                <th className={`${TH} text-right`}>Spent</th>
                <th className={`${TH} text-right`}>Remaining</th>
                <th className={`${TH} w-48`}>Used</th>
                {isAdmin ? (
                  <th className={TH}>
                    <span className="sr-only">Actions</span>
                  </th>
                ) : null}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {budgets.data.lines.map((line) => (
                <tr key={line.id ?? `${line.category}-${line.currency}`}>
                  <td className={TD}>
                    {line.category}
                    <span className="ml-1 text-xs text-fg-muted">{line.currency}</span>
                  </td>
                  <td className={`${TD} text-right tabular`}>
                    {line.budget_minor === null ? (
                      <span className="text-fg-muted">No budget</span>
                    ) : (
                      formatMoney(line.budget_minor, line.currency)
                    )}
                  </td>
                  <td className={`${TD} text-right tabular`}>
                    {formatMoney(line.actual_minor, line.currency)}
                  </td>
                  <td className={`${TD} text-right`}>
                    {line.remaining_minor === null ? (
                      <span className="text-fg-muted">—</span>
                    ) : (
                      <NetAmount amountMinor={line.remaining_minor} currency={line.currency} />
                    )}
                  </td>
                  <td className={TD}>
                    <UsedBar line={line} />
                  </td>
                  {isAdmin ? (
                    <td className={`${TD} text-right whitespace-nowrap`}>
                      <Button size="sm" variant="ghost" onClick={() => setEditing({ line })}>
                        {line.id ? "Edit" : "Set budget"}
                      </Button>
                      {line.id ? (
                        <Button
                          size="icon-sm"
                          variant="ghost"
                          aria-label={`Remove the ${line.category} budget`}
                          disabled={remove.isPending}
                          onClick={() => line.id && remove.mutate(line.id)}
                        >
                          <Trash2 />
                        </Button>
                      ) : null}
                    </td>
                  ) : null}
                </tr>
              ))}
            </tbody>
          </table>
          {remove.isError ? (
            <p className="px-4 py-2 text-xs text-danger">{remove.error.message}</p>
          ) : null}
          <p className="border-t border-border px-4 py-2 text-xs text-fg-muted">
            Spent is the exact sum of non-voided expenses in each category and currency this month.
            Spending without a budget is listed too.
          </p>
        </Card>
      )}

      <Dialog open={editing !== null} onOpenChange={(open) => !open && setEditing(null)}>
        <DialogContent className="top-[10vh] max-w-md">
          {editing ? (
            <BudgetForm line={editing.line} month={monthStart} onSaved={() => setEditing(null)} />
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function UsedBar({ line }: { line: BudgetLine }) {
  if (line.used_bps === null) {
    return (
      <span className="text-xs text-fg-muted">{line.budget_minor === 0 ? "Budget is 0" : "—"}</span>
    );
  }
  const over = line.used_bps > 10_000;
  return (
    <div className="flex items-center gap-2">
      <div
        className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-elevated"
        role="img"
        aria-label={`${formatRateBps(line.used_bps)} of budget used`}
      >
        <div
          className={cn("h-full rounded-full", over ? "bg-danger" : "bg-accent")}
          style={{ width: `${Math.min(line.used_bps, 10_000) / 100}%` }}
        />
      </div>
      <span className="w-14 text-right text-xs text-fg-secondary tabular">
        {formatRateBps(line.used_bps)}
      </span>
      {over ? <Badge tone="danger">Over</Badge> : null}
    </div>
  );
}

function BudgetForm({
  line,
  month,
  onSaved,
}: {
  line: BudgetLine | null;
  month: string;
  onSaved: () => void;
}) {
  const save = useSetBudget();
  const categories = useFinanceCategories();
  const listId = useId();
  const [category, setCategory] = useState(line?.category ?? "");
  const [currency, setCurrency] = useState(line?.currency ?? DEFAULT_CURRENCY);
  const [amount, setAmount] = useState(
    line?.budget_minor != null ? minorToDecimal(line.budget_minor, line.currency) : "",
  );
  const [errors, setErrors] = useState<Record<string, string>>({});

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    const next: Record<string, string> = {};
    const code = currencyCodeSchema.safeParse(currency);
    if (!category.trim()) next.category = "Name the expense category.";
    if (!code.success) next.currency = code.error.issues[0]?.message ?? "Invalid currency.";
    const minor = code.success ? parseMoney(amount, code.data) : null;
    if (code.success && minor === null) next.amount = "Enter an amount like 1500.00.";
    setErrors(next);
    if (Object.keys(next).length > 0 || !code.success || minor === null) return;
    save.mutate(
      { category: category.trim(), month, amount_minor: minor, currency: code.data },
      { onSuccess: onSaved },
    );
  };

  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col">
      <div className="space-y-1 border-b border-border px-5 py-4">
        <DialogTitle className="text-[15px] font-semibold text-fg">
          {line?.id ? `Edit ${line.category} budget` : "Set a budget"}
        </DialogTitle>
        <DialogDescription className="text-[13px] text-fg-secondary">
          For {formatMonth(month)}. Compared with expenses in the same category and currency.
        </DialogDescription>
      </div>
      <div className="space-y-4 px-5 py-4">
        <Field id="b-category" label="Expense category" error={errors.category}>
          <Input
            list={listId}
            value={category}
            maxLength={60}
            disabled={line !== null}
            onChange={(e) => setCategory(e.target.value)}
            {...fieldControlProps("b-category", errors.category)}
          />
          <datalist id={listId}>
            {(categories.data ?? []).map((c) => (
              <option key={c} value={c} />
            ))}
          </datalist>
        </Field>
        <div className="grid grid-cols-[1fr_7rem] gap-3">
          <Field id="b-amount" label="Monthly budget" error={errors.amount}>
            <Input
              inputMode="decimal"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder="0.00"
              {...fieldControlProps("b-amount", errors.amount)}
            />
          </Field>
          <Field id="b-currency" label="Currency" error={errors.currency}>
            <Input
              value={currency}
              maxLength={3}
              disabled={line !== null}
              onChange={(e) => setCurrency(e.target.value.toUpperCase())}
              {...fieldControlProps("b-currency", errors.currency)}
            />
          </Field>
        </div>
      </div>
      <div className="space-y-3 border-t border-border px-5 py-4">
        {save.isError ? <FormAlert>{save.error.message}</FormAlert> : null}
        <div className="flex justify-end">
          <Button type="submit" variant="primary" disabled={save.isPending}>
            {save.isPending ? <Loader2 className="animate-spin" /> : null}
            Save budget
          </Button>
        </div>
      </div>
    </form>
  );
}
