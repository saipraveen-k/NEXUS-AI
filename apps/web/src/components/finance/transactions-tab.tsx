"use client";

import {
  currencyCodeSchema,
  DEFAULT_CURRENCY,
  type EntryKind,
  type ImportPreview,
  importRowErrorSchema,
  parseMoney,
  type Transaction,
} from "@nexus/shared-types";
import { Ban, FileUp, ListOrdered, Loader2, Plus } from "lucide-react";
import { type FormEvent, useId, useState } from "react";
import { z } from "zod";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import {
  type TransactionFilters,
  useCreateTransaction,
  useFinanceCategories,
  useImportCsv,
  useImports,
  useTransactions,
  useVoidTransaction,
} from "@/hooks/use-finance";
import { ApiError } from "@/lib/api/client";

import {
  formatCalendarDate,
  LoadError,
  localToday,
  MoneyTotals,
  SignedAmount,
  SOURCE_LABEL,
  TD,
  TH,
  toNull,
} from "./shared";

type DialogState =
  | { kind: "closed" }
  | { kind: "add" }
  | { kind: "import" }
  | { kind: "void"; transaction: Transaction };

export function TransactionsTab({ canWrite, isAdmin }: { canWrite: boolean; isAdmin: boolean }) {
  const [filters, setFilters] = useState<TransactionFilters>({ kind: "", q: "", category: "" });
  const [dialog, setDialog] = useState<DialogState>({ kind: "closed" });
  const transactions = useTransactions(filters);
  const categories = useFinanceCategories();
  const close = () => setDialog({ kind: "closed" });
  const set = (patch: Partial<TransactionFilters>) => setFilters((f) => ({ ...f, ...patch }));
  const filtered = Boolean(
    filters.q || filters.kind || filters.category || filters.start || filters.end,
  );

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div className="flex flex-wrap items-end gap-2">
          <Input
            aria-label="Search descriptions and counterparties"
            placeholder="Search…"
            className="w-48"
            value={filters.q}
            onChange={(e) => set({ q: e.target.value })}
          />
          <Select
            aria-label="Kind"
            className="w-32"
            value={filters.kind}
            onChange={(e) => set({ kind: e.target.value as EntryKind | "" })}
          >
            <option value="">All kinds</option>
            <option value="income">Income</option>
            <option value="expense">Expenses</option>
          </Select>
          <Select
            aria-label="Category"
            className="w-40"
            value={filters.category}
            onChange={(e) => set({ category: e.target.value })}
          >
            <option value="">All categories</option>
            {(categories.data ?? []).map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </Select>
          <Input
            type="date"
            aria-label="From"
            className="w-36"
            value={filters.start ?? ""}
            onChange={(e) => set({ start: e.target.value })}
          />
          <Input
            type="date"
            aria-label="To"
            className="w-36"
            value={filters.end ?? ""}
            onChange={(e) => set({ end: e.target.value })}
          />
          <label className="flex h-8 items-center gap-2 text-[13px] text-fg-secondary">
            <input
              type="checkbox"
              checked={filters.includeVoided ?? false}
              onChange={(e) => set({ includeVoided: e.target.checked })}
            />
            Show voided
          </label>
        </div>
        {canWrite ? (
          <div className="flex gap-2">
            <Button size="sm" onClick={() => setDialog({ kind: "import" })}>
              <FileUp /> Import CSV
            </Button>
            <Button size="sm" variant="primary" onClick={() => setDialog({ kind: "add" })}>
              <Plus /> Transaction
            </Button>
          </div>
        ) : null}
      </div>

      {transactions.isPending ? (
        <Skeleton className="h-64" />
      ) : transactions.isError ? (
        <LoadError
          what="transactions"
          error={transactions.error}
          retry={() => void transactions.refetch()}
        />
      ) : transactions.data.items.length === 0 ? (
        <Card>
          <EmptyState
            icon={ListOrdered}
            title={filtered ? "No matching transactions" : "No transactions yet"}
            description={
              filtered
                ? "Try a different search or period."
                : "Enter income and expenses, or import a CSV export from your bank or accounting tool."
            }
          />
        </Card>
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-[13px]">
            <thead className="border-b border-border bg-bg-subtle text-left text-fg-secondary">
              <tr>
                <th className={TH}>Date</th>
                <th className={TH}>Description</th>
                <th className={TH}>Category</th>
                <th className={TH}>Source</th>
                <th className={`${TH} text-right`}>Amount</th>
                {isAdmin ? (
                  <th className={TH}>
                    <span className="sr-only">Actions</span>
                  </th>
                ) : null}
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {transactions.data.items.map((t) => {
                const voided = t.voided_at !== null;
                return (
                  <tr key={t.id} className={voided ? "bg-bg-subtle" : undefined}>
                    <td className={`${TD} whitespace-nowrap text-fg-secondary`}>
                      {formatCalendarDate(t.occurred_on)}
                    </td>
                    <td className={TD}>
                      <span className={voided ? "text-fg-muted line-through" : "text-fg"}>
                        {t.description}
                      </span>
                      {t.counterparty ? (
                        <span className="block text-xs text-fg-muted">{t.counterparty}</span>
                      ) : null}
                      {voided ? (
                        <span className="block text-xs text-fg-muted">
                          Voided by {t.voided_by?.full_name ?? "a former member"}: {t.void_reason}
                        </span>
                      ) : null}
                    </td>
                    <td className={TD}>{t.category}</td>
                    <td className={TD}>
                      {voided ? (
                        <Badge tone="neutral">Void</Badge>
                      ) : (
                        <span className="text-xs text-fg-secondary">
                          {SOURCE_LABEL[t.source] ?? t.source}
                        </span>
                      )}
                    </td>
                    <td className={`${TD} text-right`}>
                      <SignedAmount
                        kind={t.kind}
                        amountMinor={t.amount_minor}
                        currency={t.currency}
                        muted={voided}
                      />
                    </td>
                    {isAdmin ? (
                      <td className={`${TD} text-right`}>
                        {voided ? null : (
                          <Button
                            size="icon-sm"
                            variant="ghost"
                            aria-label={`Void ${t.description}`}
                            onClick={() => setDialog({ kind: "void", transaction: t })}
                          >
                            <Ban />
                          </Button>
                        )}
                      </td>
                    ) : null}
                  </tr>
                );
              })}
            </tbody>
          </table>
          <p className="border-t border-border px-4 py-2 text-xs text-fg-muted">
            Showing {transactions.data.items.length} of {transactions.data.total}. Transactions are
            never edited or deleted; an admin can void a wrong entry, and it stays visible here.
          </p>
        </Card>
      )}

      <ImportHistory />

      <Dialog open={dialog.kind !== "closed"} onOpenChange={(open) => !open && close()}>
        <DialogContent className="top-[6vh] max-w-xl">
          {dialog.kind === "add" ? (
            <TransactionForm categories={categories.data ?? []} onSaved={close} />
          ) : dialog.kind === "import" ? (
            <ImportForm onDone={close} />
          ) : dialog.kind === "void" ? (
            <VoidForm transaction={dialog.transaction} onDone={close} />
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function ImportHistory() {
  const imports = useImports();
  if (!imports.data || imports.data.length === 0) return null;
  return (
    <Card>
      <CardHeader>
        <CardTitle>Imports</CardTitle>
        <CardDescription>Each file can be imported once.</CardDescription>
      </CardHeader>
      <ul className="divide-y divide-border border-t border-border text-[13px]">
        {imports.data.map((i) => (
          <li key={i.id} className="flex flex-wrap justify-between gap-2 px-4 py-2">
            <span className="text-fg">{i.filename}</span>
            <span className="text-fg-secondary">
              {i.row_count} rows · {i.created_by?.full_name ?? "Former member"} ·{" "}
              {new Date(i.created_at).toLocaleDateString()}
            </span>
          </li>
        ))}
      </ul>
    </Card>
  );
}

function FormHeader({ title, description }: { title: string; description: string }) {
  return (
    <div className="space-y-1 border-b border-border px-5 py-4">
      <DialogTitle className="text-[15px] font-semibold text-fg">{title}</DialogTitle>
      <DialogDescription className="text-[13px] text-fg-secondary">{description}</DialogDescription>
    </div>
  );
}

function TransactionForm({ categories, onSaved }: { categories: string[]; onSaved: () => void }) {
  const save = useCreateTransaction();
  const listId = useId();
  const [kind, setKind] = useState<EntryKind>("expense");
  const [day, setDay] = useState(localToday());
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("");
  const [counterparty, setCounterparty] = useState("");
  const [amount, setAmount] = useState("");
  const [currency, setCurrency] = useState(DEFAULT_CURRENCY);
  const [errors, setErrors] = useState<Record<string, string>>({});

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    const next: Record<string, string> = {};
    const code = currencyCodeSchema.safeParse(currency);
    if (!code.success) next.currency = code.error.issues[0]?.message ?? "Invalid currency.";
    const minor = code.success ? parseMoney(amount, code.data) : null;
    if (code.success && (minor === null || minor === 0)) {
      next.amount =
        "Enter a positive amount like 49.99, with no more decimals than the currency uses.";
    }
    if (!description.trim()) next.description = "Describe the transaction.";
    if (!day) next.day = "Choose a date.";
    else if (day > localToday()) next.day = "The date can't be in the future.";
    setErrors(next);
    if (Object.keys(next).length > 0 || !code.success || minor === null) return;
    save.mutate(
      {
        kind,
        occurred_on: day,
        description: description.trim(),
        category: category.trim() || "Uncategorized",
        counterparty: toNull(counterparty),
        amount_minor: minor,
        currency: code.data,
      },
      { onSuccess: onSaved },
    );
  };

  return (
    <form onSubmit={onSubmit} noValidate className="flex max-h-[80vh] flex-col">
      <FormHeader
        title="New transaction"
        description="Recorded transactions can't be edited later; an admin can void a mistake."
      />
      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field id="t-kind" label="Kind">
            <Select id="t-kind" value={kind} onChange={(e) => setKind(e.target.value as EntryKind)}>
              <option value="expense">Expense</option>
              <option value="income">Income</option>
            </Select>
          </Field>
          <Field id="t-date" label="Date" error={errors.day}>
            <Input
              type="date"
              value={day}
              max={localToday()}
              onChange={(e) => setDay(e.target.value)}
              {...fieldControlProps("t-date", errors.day)}
            />
          </Field>
        </div>
        <Field id="t-desc" label="Description" error={errors.description}>
          <Input
            value={description}
            maxLength={300}
            onChange={(e) => setDescription(e.target.value)}
            placeholder="Hosting for November"
            {...fieldControlProps("t-desc", errors.description)}
          />
        </Field>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field id="t-amount" label="Amount" error={errors.amount}>
            <Input
              inputMode="decimal"
              value={amount}
              onChange={(e) => setAmount(e.target.value)}
              placeholder="0.00"
              {...fieldControlProps("t-amount", errors.amount)}
            />
          </Field>
          <Field id="t-currency" label="Currency" error={errors.currency}>
            <Input
              value={currency}
              maxLength={3}
              onChange={(e) => setCurrency(e.target.value.toUpperCase())}
              {...fieldControlProps("t-currency", errors.currency)}
            />
          </Field>
        </div>
        <div className="grid gap-3 sm:grid-cols-2">
          <Field id="t-category" label="Category (optional)">
            <Input
              id="t-category"
              list={listId}
              maxLength={60}
              value={category}
              onChange={(e) => setCategory(e.target.value)}
              placeholder="Uncategorized"
            />
            <datalist id={listId}>
              {categories.map((c) => (
                <option key={c} value={c} />
              ))}
            </datalist>
          </Field>
          <Field id="t-counterparty" label="Counterparty (optional)">
            <Input
              id="t-counterparty"
              maxLength={160}
              value={counterparty}
              onChange={(e) => setCounterparty(e.target.value)}
            />
          </Field>
        </div>
      </div>
      <div className="space-y-3 border-t border-border px-5 py-4">
        {save.isError ? <FormAlert>{save.error.message}</FormAlert> : null}
        <div className="flex justify-end">
          <Button type="submit" variant="primary" disabled={save.isPending}>
            {save.isPending ? <Loader2 className="animate-spin" /> : null}
            Record transaction
          </Button>
        </div>
      </div>
    </form>
  );
}

const rowErrorsSchema = z.array(importRowErrorSchema);

function ImportForm({ onDone }: { onDone: () => void }) {
  const run = useImportCsv();
  const [file, setFile] = useState<File | null>(null);
  const [currency, setCurrency] = useState(DEFAULT_CURRENCY);
  const [preview, setPreview] = useState<ImportPreview | null>(null);
  const [imported, setImported] = useState<ImportPreview | null>(null);
  const code = currencyCodeSchema.safeParse(currency);
  const rowErrors =
    run.error instanceof ApiError ? rowErrorsSchema.safeParse(run.error.details) : null;

  const check = () => {
    if (!file || !code.success) return;
    setPreview(null);
    run.mutate(
      { file, currency: code.data, preview: true },
      { onSuccess: (result) => setPreview(result) },
    );
  };
  const commit = () => {
    if (!file || !code.success) return;
    run.mutate(
      { file, currency: code.data, preview: false },
      { onSuccess: (result) => setImported(result) },
    );
  };

  if (imported) {
    return (
      <div className="flex flex-col">
        <FormHeader
          title="Import complete"
          description={`${imported.row_count} transactions from ${imported.filename} were added.`}
        />
        <div className="flex justify-end px-5 py-4">
          <Button variant="primary" onClick={onDone}>
            Done
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex max-h-[85vh] flex-col">
      <FormHeader
        title="Import transactions from CSV"
        description="Check the file first; nothing is recorded until you confirm. The whole file is imported or none of it."
      />
      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
        <div className="rounded-md border border-border bg-bg-subtle px-3 py-2 text-xs text-fg-secondary">
          A header row with <strong>date</strong> (YYYY-MM-DD), <strong>description</strong> and{" "}
          <strong>amount</strong>. Optional: currency, category, counterparty (or payee), and type
          (income/expense). Without a type column, negative amounts are expenses. UTF-8, up to 1 MB
          and 5,000 rows.
        </div>
        <div className="grid gap-3 sm:grid-cols-[1fr_8rem]">
          <Field id="i-file" label="CSV file">
            <Input
              id="i-file"
              type="file"
              accept=".csv,text/csv"
              onChange={(e) => {
                setFile(e.target.files?.[0] ?? null);
                setPreview(null);
                run.reset();
              }}
            />
          </Field>
          <Field
            id="i-currency"
            label="Default currency"
            error={code.success ? undefined : "3-letter code"}
          >
            <Input
              value={currency}
              maxLength={3}
              onChange={(e) => {
                setCurrency(e.target.value.toUpperCase());
                setPreview(null);
              }}
              {...fieldControlProps("i-currency", code.success ? undefined : "3-letter code")}
            />
          </Field>
        </div>

        {run.isError ? (
          <FormAlert>
            {run.error.message}
            {rowErrors?.success && rowErrors.data.length > 0 ? (
              <ul className="mt-2 list-disc space-y-0.5 pl-4">
                {rowErrors.data.map((e) => (
                  <li key={`${e.row}-${e.message}`}>
                    Row {e.row}: {e.message}
                  </li>
                ))}
              </ul>
            ) : null}
          </FormAlert>
        ) : null}

        {preview ? (
          <div className="space-y-3 rounded-md border border-border p-3 text-[13px]">
            <p className="font-medium text-fg">
              {preview.row_count} transactions
              {preview.first_date && preview.last_date
                ? `, ${formatCalendarDate(preview.first_date)} – ${formatCalendarDate(preview.last_date)}`
                : ""}
            </p>
            <dl className="grid grid-cols-2 gap-2">
              <div>
                <dt className="text-xs text-fg-secondary">Income</dt>
                <dd>
                  <MoneyTotals totals={preview.income} empty="None" />
                </dd>
              </div>
              <div>
                <dt className="text-xs text-fg-secondary">Expenses</dt>
                <dd>
                  <MoneyTotals totals={preview.expense} empty="None" />
                </dd>
              </div>
            </dl>
            <table className="w-full text-xs">
              <caption className="pb-1 text-left text-fg-muted">
                First {preview.sample.length} rows as they will be recorded
              </caption>
              <tbody className="divide-y divide-border">
                {preview.sample.map((r, index) => (
                  <tr key={index}>
                    <td className="py-1 pr-2 whitespace-nowrap text-fg-secondary">
                      {r.occurred_on}
                    </td>
                    <td className="py-1 pr-2">{r.description}</td>
                    <td className="py-1 pr-2 text-fg-secondary">{r.category}</td>
                    <td className="py-1 text-right">
                      <SignedAmount
                        kind={r.kind}
                        amountMinor={r.amount_minor}
                        currency={r.currency}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </div>
      <div className="flex justify-end gap-2 border-t border-border px-5 py-4">
        {preview ? (
          <Button variant="primary" onClick={commit} disabled={run.isPending}>
            {run.isPending ? <Loader2 className="animate-spin" /> : null}
            Import {preview.row_count} transactions
          </Button>
        ) : (
          <Button
            variant="primary"
            onClick={check}
            disabled={!file || !code.success || run.isPending}
          >
            {run.isPending ? <Loader2 className="animate-spin" /> : null}
            Check file
          </Button>
        )}
      </div>
    </div>
  );
}

function VoidForm({ transaction, onDone }: { transaction: Transaction; onDone: () => void }) {
  const run = useVoidTransaction();
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string>();
  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    if (reason.trim().length < 3) {
      setError("Say why, in a few words.");
      return;
    }
    setError(undefined);
    run.mutate({ id: transaction.id, reason: reason.trim() }, { onSuccess: onDone });
  };
  return (
    <form onSubmit={onSubmit} noValidate className="flex flex-col">
      <FormHeader
        title={`Void "${transaction.description}"?`}
        description={
          transaction.invoice_id
            ? "This reverses an invoice payment: the invoice becomes unpaid again. The transaction stays in the ledger, marked void, and is excluded from totals."
            : "The transaction stays in the ledger, marked void, and is excluded from totals. This can't be undone."
        }
      />
      <div className="space-y-4 px-5 py-4">
        <p className="text-[13px]">
          <SignedAmount
            kind={transaction.kind}
            amountMinor={transaction.amount_minor}
            currency={transaction.currency}
          />{" "}
          on {formatCalendarDate(transaction.occurred_on)}
        </p>
        <Field id="v-reason" label="Reason" error={error}>
          <Input
            value={reason}
            maxLength={300}
            onChange={(e) => setReason(e.target.value)}
            placeholder="Duplicate of the bank import"
            {...fieldControlProps("v-reason", error)}
          />
        </Field>
      </div>
      <div className="space-y-3 border-t border-border px-5 py-4">
        {run.isError ? <FormAlert>{run.error.message}</FormAlert> : null}
        <div className="flex justify-end">
          <Button type="submit" variant="danger" disabled={run.isPending}>
            {run.isPending ? <Loader2 className="animate-spin" /> : null}
            Void transaction
          </Button>
        </div>
      </div>
    </form>
  );
}
