"use client";

import {
  currencyCodeSchema,
  DEFAULT_CURRENCY,
  formatMoney,
  formatRateBps,
  type Invoice,
  invoiceStatusSchema,
  INVOICE_STATUS_LABEL,
  type InvoiceStatus,
  invoiceTotals,
  minorToDecimal,
  parseMoney,
  parseRatePercent,
} from "@nexus/shared-types";
import { FileText, Loader2, Plus, Trash2 } from "lucide-react";
import { type FormEvent, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { EmptyState } from "@/components/ui/empty-state";
import { Field, fieldControlProps, FormAlert } from "@/components/ui/field";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Textarea } from "@/components/ui/textarea";
import { useContacts } from "@/hooks/use-crm";
import {
  useDeleteInvoice,
  useInvoiceAction,
  useInvoices,
  useReceivables,
  useSaveInvoice,
} from "@/hooks/use-finance";

import {
  formatCalendarDate,
  InvoiceStatusBadge,
  LoadError,
  localToday,
  MoneyTotals,
  Stat,
  TD,
  TH,
} from "./shared";

type DialogState =
  { kind: "closed" } | { kind: "detail"; id: string } | { kind: "edit"; invoice: Invoice | null };

export function InvoicesTab({ canWrite, isAdmin }: { canWrite: boolean; isAdmin: boolean }) {
  const [status, setStatus] = useState<InvoiceStatus | "">("");
  const invoices = useInvoices(status);
  // Unfiltered, so an open invoice stays visible after its status changes.
  const allInvoices = useInvoices("");
  const receivables = useReceivables();
  const contacts = useContacts({});
  const [dialog, setDialog] = useState<DialogState>({ kind: "closed" });
  const close = () => setDialog({ kind: "closed" });
  const contactOptions = contacts.data?.items ?? [];
  const current =
    dialog.kind === "detail" ? (allInvoices.data?.find((i) => i.id === dialog.id) ?? null) : null;

  return (
    <div className="space-y-4">
      {receivables.data ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <Stat
            label="Unpaid (sent)"
            value={
              <MoneyTotals totals={receivables.data.outstanding} empty="None" className="text-xl" />
            }
            caption={`${receivables.data.outstanding_count} invoices awaiting payment`}
          />
          <Stat
            label="Overdue"
            value={
              <MoneyTotals totals={receivables.data.overdue} empty="None" className="text-xl" />
            }
            caption={`${receivables.data.overdue_count} past their due date`}
          />
        </div>
      ) : null}

      <div className="flex flex-wrap items-end justify-between gap-3">
        <Select
          aria-label="Status"
          className="w-40"
          value={status}
          onChange={(e) => setStatus(e.target.value as InvoiceStatus | "")}
        >
          <option value="">All invoices</option>
          {invoiceStatusSchema.options.map((s) => (
            <option key={s} value={s}>
              {INVOICE_STATUS_LABEL[s]}
            </option>
          ))}
        </Select>
        {canWrite ? (
          <Button
            size="sm"
            variant="primary"
            disabled={contactOptions.length === 0}
            title={contactOptions.length === 0 ? "Add a contact in Sales first" : undefined}
            onClick={() => setDialog({ kind: "edit", invoice: null })}
          >
            <Plus /> Invoice
          </Button>
        ) : null}
      </div>

      {invoices.isPending ? (
        <Skeleton className="h-48" />
      ) : invoices.isError ? (
        <LoadError what="invoices" error={invoices.error} retry={() => void invoices.refetch()} />
      ) : invoices.data.length === 0 ? (
        <Card>
          <EmptyState
            icon={FileText}
            title={
              status
                ? `No ${INVOICE_STATUS_LABEL[status].toLowerCase()} invoices`
                : "No invoices yet"
            }
            description={
              contactOptions.length === 0
                ? "Invoices are addressed to contacts. Add your customer in Sales Intelligence first."
                : "Create an invoice for a customer. NEXUS records invoices; it does not email them."
            }
          />
        </Card>
      ) : (
        <Card className="overflow-x-auto">
          <table className="w-full text-[13px]">
            <thead className="border-b border-border bg-bg-subtle text-left text-fg-secondary">
              <tr>
                <th className={TH}>Number</th>
                <th className={TH}>Customer</th>
                <th className={TH}>Issued</th>
                <th className={TH}>Due</th>
                <th className={TH}>Status</th>
                <th className={`${TH} text-right`}>Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border">
              {invoices.data.map((invoice) => (
                <tr key={invoice.id}>
                  <td className={TD}>
                    <button
                      type="button"
                      className="font-medium text-fg hover:underline"
                      onClick={() => setDialog({ kind: "detail", id: invoice.id })}
                    >
                      {invoice.number}
                    </button>
                  </td>
                  <td className={TD}>{invoice.contact.full_name}</td>
                  <td className={`${TD} whitespace-nowrap text-fg-secondary`}>
                    {formatCalendarDate(invoice.issue_date)}
                  </td>
                  <td className={`${TD} whitespace-nowrap text-fg-secondary`}>
                    {formatCalendarDate(invoice.due_date)}
                  </td>
                  <td className={TD}>
                    <InvoiceStatusBadge status={invoice.status} overdue={invoice.overdue} />
                  </td>
                  <td className={`${TD} text-right tabular`}>
                    {formatMoney(invoice.total_minor, invoice.currency)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      <Dialog open={dialog.kind !== "closed"} onOpenChange={(open) => !open && close()}>
        <DialogContent className="top-[5vh] max-w-2xl">
          {dialog.kind === "edit" ? (
            <InvoiceForm invoice={dialog.invoice} contacts={contactOptions} onSaved={close} />
          ) : current ? (
            <InvoiceDetail
              invoice={current}
              canWrite={canWrite}
              isAdmin={isAdmin}
              onEdit={() => setDialog({ kind: "edit", invoice: current })}
              onDeleted={close}
            />
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}

function InvoiceDetail({
  invoice,
  canWrite,
  isAdmin,
  onEdit,
  onDeleted,
}: {
  invoice: Invoice;
  canWrite: boolean;
  isAdmin: boolean;
  onEdit: () => void;
  onDeleted: () => void;
}) {
  const action = useInvoiceAction();
  const remove = useDeleteInvoice();
  const [paying, setPaying] = useState(false);
  const [paidOn, setPaidOn] = useState(localToday());
  const [category, setCategory] = useState("Sales");
  const money = (minor: number) => formatMoney(minor, invoice.currency);
  const open = invoice.status === "draft" || invoice.status === "sent";
  const error = action.error ?? remove.error;

  return (
    <div className="flex max-h-[85vh] flex-col">
      <div className="space-y-1 border-b border-border px-5 py-4">
        <div className="flex items-center gap-2">
          <DialogTitle className="text-[15px] font-semibold text-fg">
            Invoice {invoice.number}
          </DialogTitle>
          <InvoiceStatusBadge status={invoice.status} overdue={invoice.overdue} />
        </div>
        <DialogDescription className="text-[13px] text-fg-secondary">
          {invoice.contact.full_name}
          {invoice.contact.company ? `, ${invoice.contact.company}` : ""} · issued{" "}
          {formatCalendarDate(invoice.issue_date)} · due {formatCalendarDate(invoice.due_date)}
        </DialogDescription>
      </div>
      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4 text-[13px]">
        <table className="w-full">
          <thead className="text-left text-xs text-fg-secondary">
            <tr>
              <th className="pb-1 font-medium">Description</th>
              <th className="pb-1 text-right font-medium">Qty</th>
              <th className="pb-1 text-right font-medium">Unit</th>
              <th className="pb-1 text-right font-medium">Amount</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {invoice.lines.map((line, index) => (
              <tr key={index}>
                <td className="py-1.5">{line.description}</td>
                <td className="py-1.5 text-right tabular">{line.quantity}</td>
                <td className="py-1.5 text-right tabular">{money(line.unit_amount_minor)}</td>
                <td className="py-1.5 text-right tabular">{money(line.amount_minor)}</td>
              </tr>
            ))}
          </tbody>
          <tfoot className="tabular">
            <tr className="border-t border-border">
              <td colSpan={3} className="pt-2 text-right text-fg-secondary">
                Subtotal
              </td>
              <td className="pt-2 text-right">{money(invoice.subtotal_minor)}</td>
            </tr>
            <tr>
              <td colSpan={3} className="text-right text-fg-secondary">
                Tax ({formatRateBps(invoice.tax_rate_bps)})
              </td>
              <td className="text-right">{money(invoice.tax_minor)}</td>
            </tr>
            <tr className="font-semibold">
              <td colSpan={3} className="text-right">
                Total
              </td>
              <td className="text-right">{money(invoice.total_minor)}</td>
            </tr>
          </tfoot>
        </table>
        {invoice.notes ? (
          <p className="rounded-md bg-bg-subtle px-3 py-2 whitespace-pre-wrap text-fg-secondary">
            {invoice.notes}
          </p>
        ) : null}
        {invoice.status === "paid" && invoice.paid_on ? (
          <p className="text-fg-secondary">
            Paid on {formatCalendarDate(invoice.paid_on)}. The payment is in Transactions; an admin
            can void it there to reverse it.
          </p>
        ) : null}
        {invoice.status === "sent" && invoice.sent_at ? (
          <p className="text-fg-secondary">
            Marked as sent on {new Date(invoice.sent_at).toLocaleDateString()}.
          </p>
        ) : null}
        {paying ? (
          <div className="space-y-3 rounded-md border border-border p-3">
            <p className="text-fg">
              Record full payment of <strong>{money(invoice.total_minor)}</strong>. This adds an
              income transaction for exactly this amount.
            </p>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field id="p-date" label="Paid on">
                <Input
                  id="p-date"
                  type="date"
                  max={localToday()}
                  value={paidOn}
                  onChange={(e) => setPaidOn(e.target.value)}
                />
              </Field>
              <Field id="p-category" label="Income category">
                <Input
                  id="p-category"
                  maxLength={60}
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                />
              </Field>
            </div>
          </div>
        ) : null}
        {error ? <FormAlert>{error.message}</FormAlert> : null}
      </div>
      {canWrite && open ? (
        <div className="flex flex-wrap justify-end gap-2 border-t border-border px-5 py-4">
          {paying ? (
            <>
              <Button variant="ghost" onClick={() => setPaying(false)}>
                Cancel
              </Button>
              <Button
                variant="primary"
                disabled={action.isPending || !paidOn || !category.trim()}
                onClick={() =>
                  action.mutate(
                    {
                      id: invoice.id,
                      action: "payment",
                      paid_on: paidOn,
                      category: category.trim(),
                    },
                    { onSuccess: () => setPaying(false) },
                  )
                }
              >
                {action.isPending ? <Loader2 className="animate-spin" /> : null}
                Record payment
              </Button>
            </>
          ) : (
            <>
              {invoice.status === "draft" && isAdmin ? (
                <Button
                  variant="ghost"
                  disabled={remove.isPending}
                  onClick={() => remove.mutate(invoice.id, { onSuccess: onDeleted })}
                >
                  <Trash2 /> Delete draft
                </Button>
              ) : null}
              <Button
                variant="ghost"
                disabled={action.isPending}
                onClick={() => action.mutate({ id: invoice.id, action: "void" })}
              >
                Void
              </Button>
              {invoice.status === "draft" ? (
                <>
                  <Button onClick={onEdit}>Edit</Button>
                  <Button
                    disabled={action.isPending}
                    onClick={() => action.mutate({ id: invoice.id, action: "sent" })}
                    title="Records that you sent it. NEXUS does not email the invoice."
                  >
                    Mark as sent
                  </Button>
                </>
              ) : null}
              <Button
                variant="primary"
                disabled={invoice.total_minor === 0}
                onClick={() => setPaying(true)}
              >
                Record payment
              </Button>
            </>
          )}
        </div>
      ) : null}
    </div>
  );
}

interface LineDraft {
  description: string;
  quantity: string;
  unit: string;
}

function InvoiceForm({
  invoice,
  contacts,
  onSaved,
}: {
  invoice: Invoice | null;
  contacts: { id: string; full_name: string; company: string | null }[];
  onSaved: () => void;
}) {
  const save = useSaveInvoice(invoice?.id ?? null);
  const today = localToday();
  const [number, setNumber] = useState(invoice?.number ?? "");
  const [contactId, setContactId] = useState(invoice?.contact.id ?? "");
  const [issueDate, setIssueDate] = useState(invoice?.issue_date ?? today);
  const [dueDate, setDueDate] = useState(invoice?.due_date ?? today);
  const [currency, setCurrency] = useState(invoice?.currency ?? DEFAULT_CURRENCY);
  const [taxRate, setTaxRate] = useState(
    invoice ? formatRateBps(invoice.tax_rate_bps).replace("%", "") : "0",
  );
  const [notes, setNotes] = useState(invoice?.notes ?? "");
  const [lines, setLines] = useState<LineDraft[]>(
    invoice?.lines.map((l) => ({
      description: l.description,
      quantity: String(l.quantity),
      unit: minorToDecimal(l.unit_amount_minor, invoice.currency),
    })) ?? [{ description: "", quantity: "1", unit: "" }],
  );
  const [errors, setErrors] = useState<Record<string, string>>({});

  const code = currencyCodeSchema.safeParse(currency);
  const parsedLines = lines.map((l) => ({
    description: l.description.trim(),
    quantity: /^\d{1,7}$/.test(l.quantity.trim()) ? Number(l.quantity) : null,
    unit_amount_minor: code.success ? parseMoney(l.unit, code.data) : null,
  }));
  const rateBps = parseRatePercent(taxRate);
  const validLines = parsedLines.every(
    (l) => l.description && l.quantity !== null && l.quantity >= 1 && l.unit_amount_minor !== null,
  );
  const preview =
    validLines && rateBps !== null && code.success
      ? invoiceTotals(parsedLines as { quantity: number; unit_amount_minor: number }[], rateBps)
      : null;

  const updateLine = (index: number, patch: Partial<LineDraft>) =>
    setLines((all) => all.map((l, i) => (i === index ? { ...l, ...patch } : l)));

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    const next: Record<string, string> = {};
    if (!number.trim()) next.number = "Give the invoice a number.";
    if (!contactId) next.contact = "Choose the customer.";
    if (!code.success) next.currency = code.error.issues[0]?.message ?? "Invalid currency.";
    if (!issueDate) next.issue = "Choose a date.";
    if (!dueDate || dueDate < issueDate) next.due = "The due date can't be before the issue date.";
    if (rateBps === null) next.tax = "A percentage like 8.25, up to 100.";
    if (!validLines) {
      next.lines =
        "Every line needs a description, a whole quantity of at least 1, and a price like 120.00.";
    }
    setErrors(next);
    if (Object.keys(next).length > 0 || !code.success || rateBps === null) return;
    save.mutate(
      {
        number: number.trim(),
        contact_id: contactId,
        issue_date: issueDate,
        due_date: dueDate,
        currency: code.data,
        lines: parsedLines.map((l) => ({
          description: l.description,
          quantity: l.quantity ?? 1,
          unit_amount_minor: l.unit_amount_minor ?? 0,
        })),
        tax_rate_bps: rateBps,
        notes,
      },
      { onSuccess: onSaved },
    );
  };

  return (
    <form onSubmit={onSubmit} noValidate className="flex max-h-[88vh] flex-col">
      <div className="space-y-1 border-b border-border px-5 py-4">
        <DialogTitle className="text-[15px] font-semibold text-fg">
          {invoice ? `Edit draft ${invoice.number}` : "New invoice"}
        </DialogTitle>
        <DialogDescription className="text-[13px] text-fg-secondary">
          Saved as a draft. Totals are computed by the server in exact minor units; tax is rounded
          once, on the subtotal.
        </DialogDescription>
      </div>
      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
        <div className="grid gap-3 sm:grid-cols-2">
          <Field id="n-number" label="Invoice number" error={errors.number}>
            <Input
              value={number}
              maxLength={40}
              placeholder="INV-0001"
              onChange={(e) => setNumber(e.target.value)}
              {...fieldControlProps("n-number", errors.number)}
            />
          </Field>
          <Field id="n-contact" label="Customer" error={errors.contact}>
            <Select
              value={contactId}
              disabled={invoice !== null}
              onChange={(e) => setContactId(e.target.value)}
              {...fieldControlProps("n-contact", errors.contact)}
            >
              <option value="">Choose…</option>
              {contacts.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.company ? `${c.full_name} (${c.company})` : c.full_name}
                </option>
              ))}
            </Select>
          </Field>
        </div>
        <div className="grid gap-3 sm:grid-cols-3">
          <Field id="n-issue" label="Issue date" error={errors.issue}>
            <Input
              type="date"
              value={issueDate}
              onChange={(e) => setIssueDate(e.target.value)}
              {...fieldControlProps("n-issue", errors.issue)}
            />
          </Field>
          <Field id="n-due" label="Due date" error={errors.due}>
            <Input
              type="date"
              value={dueDate}
              onChange={(e) => setDueDate(e.target.value)}
              {...fieldControlProps("n-due", errors.due)}
            />
          </Field>
          <Field id="n-currency" label="Currency" error={errors.currency}>
            <Input
              value={currency}
              maxLength={3}
              onChange={(e) => setCurrency(e.target.value.toUpperCase())}
              {...fieldControlProps("n-currency", errors.currency)}
            />
          </Field>
        </div>

        <fieldset className="space-y-2">
          <legend className="text-[13px] font-medium text-fg">Lines</legend>
          {lines.map((line, index) => (
            <div key={index} className="grid grid-cols-[1fr_4.5rem_7rem_auto] items-center gap-2">
              <Input
                aria-label={`Line ${index + 1} description`}
                placeholder="Description"
                maxLength={300}
                value={line.description}
                onChange={(e) => updateLine(index, { description: e.target.value })}
              />
              <Input
                aria-label={`Line ${index + 1} quantity`}
                inputMode="numeric"
                value={line.quantity}
                onChange={(e) => updateLine(index, { quantity: e.target.value })}
              />
              <Input
                aria-label={`Line ${index + 1} unit price`}
                inputMode="decimal"
                placeholder="0.00"
                value={line.unit}
                onChange={(e) => updateLine(index, { unit: e.target.value })}
              />
              <Button
                type="button"
                size="icon-sm"
                variant="ghost"
                aria-label={`Remove line ${index + 1}`}
                disabled={lines.length === 1}
                onClick={() => setLines((all) => all.filter((_, i) => i !== index))}
              >
                <Trash2 />
              </Button>
            </div>
          ))}
          {errors.lines ? <p className="text-xs text-danger">{errors.lines}</p> : null}
          <Button
            type="button"
            size="sm"
            variant="ghost"
            disabled={lines.length >= 100}
            onClick={() =>
              setLines((all) => [...all, { description: "", quantity: "1", unit: "" }])
            }
          >
            <Plus /> Add line
          </Button>
        </fieldset>

        <div className="grid gap-3 sm:grid-cols-[8rem_1fr]">
          <Field id="n-tax" label="Tax rate (%)" error={errors.tax}>
            <Input
              inputMode="decimal"
              value={taxRate}
              onChange={(e) => setTaxRate(e.target.value)}
              {...fieldControlProps("n-tax", errors.tax)}
            />
          </Field>
          <div className="self-end rounded-md bg-bg-subtle px-3 py-2 text-[13px] tabular">
            {preview && code.success ? (
              <span>
                Subtotal {formatMoney(preview.subtotal, code.data)} · Tax{" "}
                {formatMoney(preview.tax, code.data)} ·{" "}
                <strong>Total {formatMoney(preview.total, code.data)}</strong>
              </span>
            ) : (
              <span className="text-fg-muted">Totals appear when every line is valid.</span>
            )}
          </div>
        </div>
        <Field id="n-notes" label="Notes (optional)">
          <Textarea
            id="n-notes"
            rows={3}
            maxLength={5000}
            value={notes}
            onChange={(e) => setNotes(e.target.value)}
            placeholder="Payment terms, bank details for the customer…"
          />
        </Field>
      </div>
      <div className="space-y-3 border-t border-border px-5 py-4">
        {save.isError ? <FormAlert>{save.error.message}</FormAlert> : null}
        <div className="flex justify-end">
          <Button type="submit" variant="primary" disabled={save.isPending}>
            {save.isPending ? <Loader2 className="animate-spin" /> : null}
            {invoice ? "Save draft" : "Create draft"}
          </Button>
        </div>
      </div>
    </form>
  );
}
