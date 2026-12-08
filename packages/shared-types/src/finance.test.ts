import { describe, expect, it } from "vitest";

import {
  exchangeRateFormSchema,
  formatRateBps,
  invoiceSchema,
  invoiceTotals,
  parseRatePercent,
} from "./finance";

describe("invoice totals", () => {
  it("matches the API: tax rounded half up once, on the subtotal", () => {
    const lines = [
      { quantity: 3, unit_amount_minor: 333 },
      { quantity: 1, unit_amount_minor: 6 },
    ];
    expect(invoiceTotals(lines, 825)).toEqual({ subtotal: 1005, tax: 83, total: 1088 });
    const halves = [
      { quantity: 1, unit_amount_minor: 50 },
      { quantity: 1, unit_amount_minor: 50 },
    ];
    expect(invoiceTotals(halves, 50).tax).toBe(1);
    expect(invoiceTotals([{ quantity: 1, unit_amount_minor: 99 }], 50).tax).toBe(0);
    expect(invoiceTotals([], 2_000)).toEqual({ subtotal: 0, tax: 0, total: 0 });
  });
});

describe("tax rates", () => {
  it("parses percentages into basis points exactly", () => {
    expect(parseRatePercent("8.25")).toBe(825);
    expect(parseRatePercent("20")).toBe(2_000);
    expect(parseRatePercent("0.5")).toBe(50);
    expect(parseRatePercent("100")).toBe(10_000);
    for (const bad of ["", "-1", "8.255", "101", "abc", "8,25"]) {
      expect(parseRatePercent(bad)).toBeNull();
    }
  });

  it("formats basis points without float noise", () => {
    expect(formatRateBps(825)).toBe("8.25%");
    expect(formatRateBps(2_000)).toBe("20%");
    expect(formatRateBps(50)).toBe("0.5%");
    expect(formatRateBps(0)).toBe("0%");
  });
});

describe("invoice schema", () => {
  it("rejects a payload with a fractional amount", () => {
    const base = {
      id: "6f1c7a2e-1b9d-4a9f-8a51-0d7f4b2c9e11",
      number: "INV-1",
      contact: { id: "6f1c7a2e-1b9d-4a9f-8a51-0d7f4b2c9e12", full_name: "Grace", company: null },
      status: "draft",
      issue_date: "2026-11-01",
      due_date: "2026-11-15",
      currency: "USD",
      lines: [{ description: "Work", quantity: 1, unit_amount_minor: 100, amount_minor: 100 }],
      subtotal_minor: 100,
      tax_rate_bps: 0,
      tax_minor: 0,
      total_minor: 100,
      notes: "",
      sent_at: null,
      paid_on: null,
      overdue: false,
      payment_transaction_id: null,
      created_by: null,
      created_at: "2026-11-01T00:00:00Z",
      updated_at: "2026-11-01T00:00:00Z",
    };
    expect(invoiceSchema.safeParse(base).success).toBe(true);
    expect(invoiceSchema.safeParse({ ...base, total_minor: 100.5 }).success).toBe(false);
  });
});

describe("exchangeRateFormSchema", () => {
  const valid = {
    base_currency: "eur",
    quote_currency: "USD",
    rate: "1.0825",
    effective_on: "2026-11-01",
    source: "ECB reference",
  };

  it("normalises codes and accepts exact decimals", () => {
    const parsed = exchangeRateFormSchema.parse(valid);
    expect(parsed.base_currency).toBe("EUR");
    expect(parsed.rate).toBe("1.0825");
  });

  it("rejects zero, too many decimals and identical currencies", () => {
    expect(exchangeRateFormSchema.safeParse({ ...valid, rate: "0" }).success).toBe(false);
    expect(exchangeRateFormSchema.safeParse({ ...valid, rate: "1.12345678901" }).success).toBe(
      false,
    );
    expect(exchangeRateFormSchema.safeParse({ ...valid, quote_currency: "EUR" }).success).toBe(
      false,
    );
  });
});
