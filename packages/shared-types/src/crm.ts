import { z } from "zod";

/** Mirrors apps/api/app/schemas/crm.py. Money is integer minor units plus an ISO currency. */

const isoDateTime = z.iso.datetime({ offset: true });
const isoDate = z.iso.date();
const personSchema = z.object({ id: z.uuid(), full_name: z.string() });

export const contactStageSchema = z.enum([
  "lead",
  "prospect",
  "customer",
  "former_customer",
  "partner",
]);
export type ContactStage = z.infer<typeof contactStageSchema>;

export const CONTACT_STAGE_LABEL: Record<ContactStage, string> = {
  lead: "Lead",
  prospect: "Prospect",
  customer: "Customer",
  former_customer: "Former customer",
  partner: "Partner",
};

export const dealStageSchema = z.enum([
  "new",
  "qualified",
  "proposal",
  "negotiation",
  "won",
  "lost",
]);
export type DealStage = z.infer<typeof dealStageSchema>;

export const DEAL_STAGE_LABEL: Record<DealStage, string> = {
  new: "New",
  qualified: "Qualified",
  proposal: "Proposal",
  negotiation: "Negotiation",
  won: "Won",
  lost: "Lost",
};
export const OPEN_DEAL_STAGES: DealStage[] = ["new", "qualified", "proposal", "negotiation"];

export const interactionKindSchema = z.enum(["note", "call", "meeting", "email", "referral"]);
export type InteractionKind = z.infer<typeof interactionKindSchema>;

export const referralDirectionSchema = z.enum(["given", "received"]);
export type ReferralDirection = z.infer<typeof referralDirectionSchema>;

export const referralStatusSchema = z.enum(["open", "contacted", "converted", "closed_lost"]);
export type ReferralStatus = z.infer<typeof referralStatusSchema>;

export const REFERRAL_STATUS_LABEL: Record<ReferralStatus, string> = {
  open: "Open",
  contacted: "Contacted",
  converted: "Converted",
  closed_lost: "Closed, no business",
};

export const contactSchema = z.object({
  id: z.uuid(),
  full_name: z.string(),
  email: z.string().nullable(),
  phone: z.string().nullable(),
  company: z.string().nullable(),
  job_title: z.string().nullable(),
  stage: contactStageSchema,
  source: z.string(),
  notes: z.string(),
  next_follow_up_on: isoDate.nullable(),
  owner: personSchema.nullable(),
  last_interaction_at: isoDateTime.nullable(),
  open_deal_count: z.number().int(),
  created_at: isoDateTime,
  updated_at: isoDateTime,
});
export type Contact = z.infer<typeof contactSchema>;

export const contactPageSchema = z.object({ items: z.array(contactSchema), total: z.number() });
export type ContactPage = z.infer<typeof contactPageSchema>;

export const interactionSchema = z.object({
  id: z.uuid(),
  contact_id: z.uuid(),
  kind: interactionKindSchema,
  occurred_at: isoDateTime,
  summary: z.string(),
  recorded_by_agent: z.string().nullable(),
  task_id: z.uuid().nullable(),
  created_by: personSchema.nullable(),
  created_at: isoDateTime,
});
export type Interaction = z.infer<typeof interactionSchema>;

export const dealSchema = z.object({
  id: z.uuid(),
  contact_id: z.uuid(),
  contact_name: z.string(),
  title: z.string(),
  stage: dealStageSchema,
  amount_minor: z.number().int().nullable(),
  currency: z.string(),
  expected_close_on: isoDate.nullable(),
  closed_at: isoDateTime.nullable(),
  lost_reason: z.string().nullable(),
  owner: personSchema.nullable(),
  created_at: isoDateTime,
  updated_at: isoDateTime,
});
export type Deal = z.infer<typeof dealSchema>;

export const moneyTotalSchema = z.object({ currency: z.string(), amount_minor: z.number().int() });
export type MoneyTotal = z.infer<typeof moneyTotalSchema>;

export const pipelineSummarySchema = z.object({
  stages: z.array(
    z.object({
      stage: dealStageSchema,
      count: z.number().int(),
      unpriced: z.number().int(),
      totals: z.array(moneyTotalSchema),
    }),
  ),
  open_count: z.number().int(),
  open_totals: z.array(moneyTotalSchema),
  won_count: z.number().int(),
  lost_count: z.number().int(),
  win_rate: z.number().nullable(),
});
export type PipelineSummary = z.infer<typeof pipelineSummarySchema>;

export const contactRefSchema = z.object({
  id: z.uuid(),
  full_name: z.string(),
  company: z.string().nullable(),
});

export const referralSchema = z.object({
  id: z.uuid(),
  direction: referralDirectionSchema,
  partner: contactRefSchema,
  referred: contactRefSchema,
  chapter: z.string().nullable(),
  status: referralStatusSchema,
  amount_minor: z.number().int().nullable(),
  currency: z.string(),
  referred_on: isoDate,
  notes: z.string(),
  created_by: personSchema.nullable(),
  created_at: isoDateTime,
  updated_at: isoDateTime,
});
export type Referral = z.infer<typeof referralSchema>;

export const referralSummarySchema = z.object({
  given: z.number().int(),
  received: z.number().int(),
  converted_given: z.number().int(),
  converted_received: z.number().int(),
  business_from_received: z.array(moneyTotalSchema),
  business_from_given: z.array(moneyTotalSchema),
  partners: z.array(
    z.object({
      partner: contactRefSchema,
      given: z.number().int(),
      received: z.number().int(),
      converted_received: z.number().int(),
    }),
  ),
});
export type ReferralSummary = z.infer<typeof referralSummarySchema>;

export const contactDetailSchema = contactSchema.extend({
  interactions: z.array(interactionSchema),
  deals: z.array(dealSchema),
  referrals: z.array(referralSchema),
});
export type ContactDetail = z.infer<typeof contactDetailSchema>;

export const followUpSchema = z.object({
  contact: contactSchema,
  due_on: isoDate,
  overdue: z.boolean(),
});
export type FollowUp = z.infer<typeof followUpSchema>;

// --- forms -------------------------------------------------------------------

const optionalText = (max: number) => z.string().trim().max(max);

export const contactFormSchema = z.object({
  full_name: z.string().trim().min(1, "Enter a name.").max(200),
  email: z.union([z.literal(""), z.email("Enter a valid email address.")]),
  phone: optionalText(40),
  company: optionalText(200),
  job_title: optionalText(120),
  stage: contactStageSchema,
  source: z.string().trim().min(1, "Where did this contact come from?").max(60),
  notes: optionalText(10_000),
  next_follow_up_on: z.union([z.literal(""), isoDate]),
});
export type ContactFormValues = z.infer<typeof contactFormSchema>;

/** The currency new records start in. Existing records keep their own. */
export const DEFAULT_CURRENCY = "INR";

export const currencyCodeSchema = z
  .string()
  .trim()
  .toUpperCase()
  .regex(/^[A-Z]{3}$/, "Use a 3-letter currency code, like USD.");

// --- money -------------------------------------------------------------------

const ZERO_DECIMAL = new Set(
  "BIF CLP DJF GNF ISK JPY KMF KRW PYG RWF UGX UYI VND VUV XAF XOF XPF".split(" "),
);
const THREE_DECIMAL = new Set("BHD IQD JOD KWD LYD OMR TND".split(" "));

/** ISO 4217 minor-unit exponent (same table as the API). */
export function minorUnitExponent(currency: string): number {
  if (ZERO_DECIMAL.has(currency)) return 0;
  if (THREE_DECIMAL.has(currency)) return 3;
  return 2;
}

/**
 * Parse a typed amount ("1,234.50") into integer minor units without floating point.
 * Returns null for anything that is not a plain non-negative amount with at most the
 * currency's number of decimals.
 */
export function parseMoney(input: string, currency: string): number | null {
  const exponent = minorUnitExponent(currency);
  const cleaned = input.trim().replace(/,/g, "");
  const match = /^(\d+)(?:\.(\d*))?$/.exec(cleaned);
  if (!match) return null;
  const whole = match[1] ?? "0";
  const fraction = match[2] ?? "";
  if (fraction.length > exponent) return null;
  const minor =
    BigInt(whole) * 10n ** BigInt(exponent) + BigInt(fraction.padEnd(exponent, "0") || "0");
  if (minor > BigInt(Number.MAX_SAFE_INTEGER)) return null;
  return Number(minor);
}

/** Exact decimal string for minor units ("123450", "USD") → "1234.50". */
export function minorToDecimal(amountMinor: number, currency: string): string {
  const exponent = minorUnitExponent(currency);
  const sign = amountMinor < 0 ? "-" : "";
  const magnitude = String(Math.abs(amountMinor));
  if (exponent === 0) return `${sign}${magnitude}`;
  const digits = magnitude.padStart(exponent + 1, "0");
  return `${sign}${digits.slice(0, -exponent)}.${digits.slice(-exponent)}`;
}

/** Localized currency display of an exact amount; no rounding beyond the currency's own digits. */
export function formatMoney(amountMinor: number, currency: string, locale?: string): string {
  const exponent = minorUnitExponent(currency);
  const decimal = minorToDecimal(amountMinor, currency);
  try {
    return new Intl.NumberFormat(locale ?? (currency === "INR" ? "en-IN" : undefined), {
      style: "currency",
      currency,
      minimumFractionDigits: exponent,
      maximumFractionDigits: exponent,
      // Intl accepts decimal strings exactly; the cast covers older lib typings.
    }).format(decimal as unknown as number);
  } catch {
    return `${decimal} ${currency}`;
  }
}
