import { z } from "zod";

import { contactRefSchema, moneyTotalSchema } from "./crm";

/**
 * Mirrors apps/api/app/schemas/finance.py. Money is integer minor units plus an ISO
 * currency; every figure is computed by the API from recorded transactions.
 */

const isoDateTime = z.iso.datetime({ offset: true });
const isoDate = z.iso.date();
const personSchema = z.object({ id: z.uuid(), full_name: z.string() });

export const entryKindSchema = z.enum(["income", "expense"]);
export type EntryKind = z.infer<typeof entryKindSchema>;

export const invoiceStatusSchema = z.enum(["draft", "sent", "paid", "void"]);
export type InvoiceStatus = z.infer<typeof invoiceStatusSchema>;

export const INVOICE_STATUS_LABEL: Record<InvoiceStatus, string> = {
  draft: "Draft",
  sent: "Sent",
  paid: "Paid",
  void: "Void",
};

export const transactionSourceSchema = z.enum(["manual", "import", "invoice"]);

export const transactionSchema = z.object({
  id: z.uuid(),
  kind: entryKindSchema,
  occurred_on: isoDate,
  description: z.string(),
  category: z.string(),
  counterparty: z.string().nullable(),
  amount_minor: z.number().int(),
  currency: z.string(),
  source: transactionSourceSchema,
  import_id: z.uuid().nullable(),
  invoice_id: z.uuid().nullable(),
  created_by: personSchema.nullable(),
  created_at: isoDateTime,
  voided_at: isoDateTime.nullable(),
  voided_by: personSchema.nullable(),
  void_reason: z.string().nullable(),
});
export type Transaction = z.infer<typeof transactionSchema>;

export const transactionPageSchema = z.object({
  items: z.array(transactionSchema),
  total: z.number().int(),
});
export type TransactionPage = z.infer<typeof transactionPageSchema>;

const transactionDraftSchema = z.object({
  kind: entryKindSchema,
  occurred_on: isoDate,
  description: z.string(),
  category: z.string(),
  counterparty: z.string().nullable(),
  amount_minor: z.number().int(),
  currency: z.string(),
});

export const importPreviewSchema = z.object({
  filename: z.string(),
  row_count: z.number().int(),
  imported: z.boolean(),
  import_id: z.uuid().nullable(),
  income: z.array(moneyTotalSchema),
  expense: z.array(moneyTotalSchema),
  first_date: isoDate.nullable(),
  last_date: isoDate.nullable(),
  sample: z.array(transactionDraftSchema),
});
export type ImportPreview = z.infer<typeof importPreviewSchema>;

export const importRowErrorSchema = z.object({ row: z.number().int(), message: z.string() });
export type ImportRowError = z.infer<typeof importRowErrorSchema>;

export const financeImportSchema = z.object({
  id: z.uuid(),
  filename: z.string(),
  row_count: z.number().int(),
  created_by: personSchema.nullable(),
  created_at: isoDateTime,
});
export type FinanceImport = z.infer<typeof financeImportSchema>;

export const financeSummarySchema = z.object({
  start: isoDate,
  end: isoDate,
  currencies: z.array(
    z.object({
      currency: z.string(),
      income_minor: z.number().int(),
      expense_minor: z.number().int(),
      net_minor: z.number().int(),
      transaction_count: z.number().int(),
    }),
  ),
  categories: z.array(
    z.object({
      kind: entryKindSchema,
      category: z.string(),
      currency: z.string(),
      amount_minor: z.number().int(),
      transaction_count: z.number().int(),
    }),
  ),
  months: z.array(
    z.object({
      month: isoDate,
      currency: z.string(),
      income_minor: z.number().int(),
      expense_minor: z.number().int(),
      net_minor: z.number().int(),
    }),
  ),
  voided_excluded: z.number().int(),
  converted: z
    .object({
      currency: z.string(),
      complete: z.boolean(),
      income_minor: z.number().int().nullable(),
      expense_minor: z.number().int().nullable(),
      net_minor: z.number().int().nullable(),
      rates: z.array(
        z.object({
          from_currency: z.string(),
          to_currency: z.string(),
          rate: z.string(),
          inverted: z.boolean(),
          effective_on: isoDate,
          source: z.string(),
        }),
      ),
      missing: z.array(z.string()),
    })
    .nullable()
    .default(null),
});
export type FinanceSummary = z.infer<typeof financeSummarySchema>;

/** A rate recorded by the organization: 1 base_currency = rate quote_currency. */
export const exchangeRateSchema = z.object({
  id: z.uuid(),
  base_currency: z.string(),
  quote_currency: z.string(),
  rate: z.string(),
  effective_on: isoDate,
  source: z.string(),
  created_by: z.object({ id: z.uuid(), full_name: z.string() }).nullable(),
  created_at: z.iso.datetime({ offset: true }),
});
export type ExchangeRate = z.infer<typeof exchangeRateSchema>;

const currencyCode = z
  .string()
  .trim()
  .toUpperCase()
  .regex(/^[A-Z]{3}$/, "Use a 3-letter code such as USD.");

export const exchangeRateFormSchema = z
  .object({
    base_currency: currencyCode,
    quote_currency: currencyCode,
    rate: z
      .string()
      .trim()
      .regex(/^\d{1,14}(\.\d{1,10})?$/, "Enter a number with up to 10 decimal places.")
      .refine((v) => Number(v) > 0, "The rate must be more than zero."),
    effective_on: z.string().regex(/^\d{4}-\d{2}-\d{2}$/, "Choose a date."),
    source: z.string().trim().min(1, "Say where the rate comes from.").max(120),
  })
  .refine((v) => v.base_currency !== v.quote_currency, {
    path: ["quote_currency"],
    message: "Choose two different currencies.",
  });
export type ExchangeRateForm = z.infer<typeof exchangeRateFormSchema>;

export const budgetLineSchema = z.object({
  id: z.uuid().nullable(),
  category: z.string(),
  currency: z.string(),
  budget_minor: z.number().int().nullable(),
  actual_minor: z.number().int(),
  remaining_minor: z.number().int().nullable(),
  used_bps: z.number().int().nullable(),
});
export type BudgetLine = z.infer<typeof budgetLineSchema>;

export const budgetStatusSchema = z.object({ month: isoDate, lines: z.array(budgetLineSchema) });
export type BudgetStatus = z.infer<typeof budgetStatusSchema>;

export const invoiceLineSchema = z.object({
  description: z.string(),
  quantity: z.number().int(),
  unit_amount_minor: z.number().int(),
  amount_minor: z.number().int(),
});
export type InvoiceLine = z.infer<typeof invoiceLineSchema>;

export const invoiceSchema = z.object({
  id: z.uuid(),
  number: z.string(),
  contact: contactRefSchema,
  status: invoiceStatusSchema,
  issue_date: isoDate,
  due_date: isoDate,
  currency: z.string(),
  lines: z.array(invoiceLineSchema),
  subtotal_minor: z.number().int(),
  tax_rate_bps: z.number().int(),
  tax_minor: z.number().int(),
  total_minor: z.number().int(),
  notes: z.string(),
  sent_at: isoDateTime.nullable(),
  paid_on: isoDate.nullable(),
  overdue: z.boolean(),
  payment_transaction_id: z.uuid().nullable(),
  created_by: personSchema.nullable(),
  created_at: isoDateTime,
  updated_at: isoDateTime,
});
export type Invoice = z.infer<typeof invoiceSchema>;

export const receivablesSchema = z.object({
  outstanding_count: z.number().int(),
  outstanding: z.array(moneyTotalSchema),
  overdue_count: z.number().int(),
  overdue: z.array(moneyTotalSchema),
});
export type Receivables = z.infer<typeof receivablesSchema>;

/**
 * Invoice totals exactly as the API computes them: line = quantity x unit, tax rounded
 * half up once on the subtotal. Used only to preview a draft before it is saved; the
 * saved invoice always shows the API's figures.
 */
export function invoiceTotals(
  lines: { quantity: number; unit_amount_minor: number }[],
  taxRateBps: number,
): { subtotal: number; tax: number; total: number } {
  const subtotal = lines.reduce((sum, line) => sum + line.quantity * line.unit_amount_minor, 0);
  const tax = Math.floor((subtotal * taxRateBps + 5_000) / 10_000);
  return { subtotal, tax, total: subtotal + tax };
}

/** "12.5%" style label for a rate in basis points, without floating-point noise. */
export function formatRateBps(bps: number): string {
  const whole = Math.trunc(bps / 100);
  const fraction = String(bps % 100)
    .padStart(2, "0")
    .replace(/0+$/, "");
  return fraction ? `${whole}.${fraction}%` : `${whole}%`;
}

/** Parse "8.25" (percent) into basis points, or null if it has more than 2 decimals. */
export function parseRatePercent(input: string): number | null {
  const match = /^(\d{1,3})(?:\.(\d{1,2}))?$/.exec(input.trim());
  if (!match) return null;
  const bps = Number(match[1]) * 100 + Number((match[2] ?? "").padEnd(2, "0"));
  return bps <= 10_000 ? bps : null;
}
