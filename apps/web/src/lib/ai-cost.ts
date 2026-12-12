/**
 * AI costs in rupees. Providers price and bill in US dollars, so the API stores dollars and
 * only the display converts, at one fixed rate. The API's copy is in `app/core/currency.py`.
 */
export const USD_TO_INR = 93;

const rupees = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  minimumFractionDigits: 2,
  maximumFractionDigits: 2,
});

/** Rupees from a dollar amount. Small amounts keep the digits that matter. */
export function formatAiCost(usd: string | number | null): string {
  if (usd === null) return "Unknown";
  const amount = Number(usd) * USD_TO_INR;
  if (amount > 0 && amount < 0.0001) return "<₹0.0001";
  if (amount > 0 && amount < 0.01) return `₹${amount.toFixed(4).replace(/0+$/, "")}`;
  return rupees.format(amount);
}

/** A dollar limit from the API as plain rupees for an input field. */
export function usdToRupeeInput(usd: string | null | undefined): string {
  return usd ? String(Number((Number(usd) * USD_TO_INR).toFixed(2))) : "";
}

/** Typed rupees as the API's dollar text, rounded down so a limit never grows. */
export function rupeeInputToUsd(rupeesText: string): string {
  const paise = Math.round(Number(rupeesText) * 100);
  return (Math.floor((paise * 10_000) / USD_TO_INR) / 1_000_000).toFixed(6);
}
