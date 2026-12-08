import { describe, expect, it } from "vitest";

import { formatMoney, minorToDecimal, parseMoney } from "./crm";
import { isSupportedDocument, splitHighlights } from "./knowledge";

describe("money", () => {
  it("parses typed amounts into exact minor units", () => {
    expect(parseMoney("1,234.50", "USD")).toBe(123_450);
    expect(parseMoney("0.1", "USD")).toBe(10);
    expect(parseMoney("12", "EUR")).toBe(1_200);
    expect(parseMoney("1500", "JPY")).toBe(1_500);
    expect(parseMoney("1.234", "KWD")).toBe(1_234);
  });

  it("rejects anything that is not a plain amount", () => {
    for (const bad of ["", "-5", "1.234", "abc", "1e3", "1.2.3"]) {
      expect(parseMoney(bad, "USD")).toBeNull();
    }
    expect(parseMoney("10.5", "JPY")).toBeNull();
    expect(parseMoney("99999999999999999999", "USD")).toBeNull();
  });

  it("formats without floating point drift", () => {
    expect(minorToDecimal(5, "USD")).toBe("0.05");
    expect(minorToDecimal(123_456_789, "USD")).toBe("1234567.89");
    expect(minorToDecimal(1_500, "JPY")).toBe("1500");
    expect(minorToDecimal(-5, "USD")).toBe("-0.05");
    expect(minorToDecimal(-66_234, "USD")).toBe("-662.34");
    expect(minorToDecimal(-1_500, "JPY")).toBe("-1500");
    expect(formatMoney(-66_234, "USD", "en-US")).toBe("-$662.34");
    expect(formatMoney(123_450, "USD", "en-US")).toBe("$1,234.50");
    expect(formatMoney(1_500, "JPY", "en-US")).toBe("¥1,500");
  });
});

describe("knowledge helpers", () => {
  it("splits search highlights into plain and matched parts", () => {
    expect(splitHighlights("a [[[refund]]] within [[[30]]] days")).toEqual([
      { text: "a ", match: false },
      { text: "refund", match: true },
      { text: " within ", match: false },
      { text: "30", match: true },
      { text: " days", match: false },
    ]);
    expect(splitHighlights("no markers")).toEqual([{ text: "no markers", match: false }]);
    expect(splitHighlights("broken [[[marker")).toEqual([
      { text: "broken [[[marker", match: false },
    ]);
  });

  it("accepts PDF, Word and text formats only", () => {
    expect(isSupportedDocument("Notes.MD")).toBe(true);
    expect(isSupportedDocument("report.pdf")).toBe(true);
    expect(isSupportedDocument("Handbook.DOCX")).toBe(true);
    expect(isSupportedDocument("deck.pptx")).toBe(false);
  });
});
