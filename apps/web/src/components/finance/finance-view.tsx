"use client";

import { type FinanceSummary, roleAtLeast } from "@nexus/shared-types";
import { FileText, LayoutDashboard, ListOrdered, PiggyBank, Wallet } from "lucide-react";
import { useState } from "react";

import { useSession } from "@/components/providers/session-provider";
import { Card, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { Select } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useFinanceSummary, useReceivables } from "@/hooks/use-finance";
import { useIsClient } from "@/hooks/use-is-client";

import { BudgetsTab } from "./budgets-tab";
import { ConvertedTotals, ExchangeRatesCard } from "./exchange-rates";
import { InvoicesTab } from "./invoices-tab";
import {
  formatCalendarDate,
  formatMonth,
  LoadError,
  MoneyTotals,
  NetAmount,
  PERIOD_LABEL,
  type PeriodId,
  periodRange,
  Stat,
  TD,
  TH,
} from "./shared";
import { TransactionsTab } from "./transactions-tab";

export function FinanceView() {
  const { organization } = useSession();
  const canWrite = roleAtLeast(organization.role, "member");
  const isAdmin = roleAtLeast(organization.role, "admin");
  const [tab, setTab] = useState("overview");
  // Periods and dates follow the browser's calendar, which the server can't know.
  const isClient = useIsClient();
  if (!isClient) return <Skeleton className="h-72" />;

  return (
    <Tabs value={tab} onValueChange={setTab} className="space-y-4">
      <TabsList>
        <TabsTrigger value="overview">
          <LayoutDashboard aria-hidden /> Overview
        </TabsTrigger>
        <TabsTrigger value="transactions">
          <ListOrdered aria-hidden /> Transactions
        </TabsTrigger>
        <TabsTrigger value="budgets">
          <PiggyBank aria-hidden /> Budgets
        </TabsTrigger>
        <TabsTrigger value="invoices">
          <FileText aria-hidden /> Invoices
        </TabsTrigger>
      </TabsList>
      <TabsContent value="overview">
        <OverviewTab isAdmin={isAdmin} onAddTransactions={() => setTab("transactions")} />
      </TabsContent>
      <TabsContent value="transactions">
        <TransactionsTab canWrite={canWrite} isAdmin={isAdmin} />
      </TabsContent>
      <TabsContent value="budgets">
        <BudgetsTab isAdmin={isAdmin} />
      </TabsContent>
      <TabsContent value="invoices">
        <InvoicesTab canWrite={canWrite} isAdmin={isAdmin} />
      </TabsContent>
    </Tabs>
  );
}

function OverviewTab({
  isAdmin,
  onAddTransactions,
}: {
  isAdmin: boolean;
  onAddTransactions: () => void;
}) {
  const [period, setPeriod] = useState<PeriodId>("month");
  const [custom, setCustom] = useState(() => periodRange("month"));
  const [reportCurrency, setReportCurrency] = useState("");
  const [start, end] = period === "custom" ? custom : periodRange(period);
  const validCustom = start !== "" && end !== "" && start <= end;
  const summary = useFinanceSummary(start, end, reportCurrency);
  const currencies = summary.data?.currencies.map((c) => c.currency) ?? [];
  const reportOptions = [...new Set([...currencies, ...(reportCurrency ? [reportCurrency] : [])])];
  const receivables = useReceivables();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <label className="space-y-1 text-[13px] text-fg-secondary">
          <span className="block">Period</span>
          <Select
            className="w-44"
            value={period}
            onChange={(e) => {
              const next = e.target.value as PeriodId;
              if (next === "custom") setCustom([start, end]);
              setPeriod(next);
            }}
          >
            {(Object.keys(PERIOD_LABEL) as PeriodId[]).map((id) => (
              <option key={id} value={id}>
                {PERIOD_LABEL[id]}
              </option>
            ))}
          </Select>
        </label>
        {period === "custom" ? (
          <>
            <label className="space-y-1 text-[13px] text-fg-secondary">
              <span className="block">From</span>
              <Input
                type="date"
                value={custom[0]}
                onChange={(e) => setCustom([e.target.value, custom[1]])}
              />
            </label>
            <label className="space-y-1 text-[13px] text-fg-secondary">
              <span className="block">To</span>
              <Input
                type="date"
                value={custom[1]}
                onChange={(e) => setCustom([custom[0], e.target.value])}
              />
            </label>
          </>
        ) : (
          <p className="pb-2 text-[13px] text-fg-muted">
            {formatCalendarDate(start)} – {formatCalendarDate(end)}
          </p>
        )}
        {reportOptions.length > 1 || reportCurrency ? (
          <label className="space-y-1 text-[13px] text-fg-secondary">
            <span className="block">Show totals in</span>
            <Select
              className="w-44"
              value={reportCurrency}
              onChange={(e) => setReportCurrency(e.target.value)}
            >
              <option value="">Each currency</option>
              {reportOptions.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </Select>
          </label>
        ) : null}
      </div>

      {period === "custom" && !validCustom ? (
        <p className="text-[13px] text-danger">Choose a start date on or before the end date.</p>
      ) : summary.isPending ? (
        <Skeleton className="h-64" />
      ) : summary.isError ? (
        <LoadError what="the summary" error={summary.error} retry={() => void summary.refetch()} />
      ) : summary.data.currencies.length === 0 ? (
        <Card>
          <EmptyState
            icon={Wallet}
            title="No transactions in this period"
            description="Record transactions or import a bank CSV. Every figure here is an exact sum of what's recorded; nothing is estimated."
            action={
              <button
                type="button"
                className="text-[13px] font-medium text-accent hover:underline"
                onClick={onAddTransactions}
              >
                Go to transactions
              </button>
            }
          />
        </Card>
      ) : (
        <>
          {summary.data.converted ? <ConvertedTotals converted={summary.data.converted} /> : null}
          <SummaryDetail summary={summary.data} />
        </>
      )}

      {receivables.data && receivables.data.outstanding_count > 0 ? (
        <div className="grid gap-3 sm:grid-cols-2">
          <Stat
            label="Unpaid invoices"
            value={<MoneyTotals totals={receivables.data.outstanding} className="text-xl" />}
            caption={`${receivables.data.outstanding_count} sent and not yet paid`}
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

      <ExchangeRatesCard isAdmin={isAdmin} />
    </div>
  );
}

function SummaryDetail({ summary }: { summary: FinanceSummary }) {
  const income = summary.categories.filter((c) => c.kind === "income");
  const expense = summary.categories.filter((c) => c.kind === "expense");
  return (
    <div className="space-y-4">
      {summary.currencies.map((c) => (
        <div key={c.currency} className="grid gap-3 sm:grid-cols-3">
          <Stat
            label={`Income (${c.currency})`}
            value={
              <MoneyTotals totals={[{ currency: c.currency, amount_minor: c.income_minor }]} />
            }
            caption={`${c.transaction_count} transactions in ${c.currency}`}
          />
          <Stat
            label={`Expenses (${c.currency})`}
            value={
              <MoneyTotals totals={[{ currency: c.currency, amount_minor: c.expense_minor }]} />
            }
            caption="Recorded spending"
          />
          <Stat
            label={`Net (${c.currency})`}
            value={<NetAmount amountMinor={c.net_minor} currency={c.currency} />}
            caption="Income minus expenses"
          />
        </div>
      ))}

      {summary.months.length > 1 ? (
        <Card>
          <CardHeader>
            <CardTitle>By month</CardTitle>
            <CardDescription>Exact totals per month and currency.</CardDescription>
          </CardHeader>
          <div className="overflow-x-auto">
            <table className="w-full text-[13px]">
              <thead className="border-y border-border bg-bg-subtle text-left text-fg-secondary">
                <tr>
                  <th className={TH}>Month</th>
                  <th className={`${TH} text-right`}>Income</th>
                  <th className={`${TH} text-right`}>Expenses</th>
                  <th className={`${TH} text-right`}>Net</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-border">
                {summary.months.map((m) => (
                  <tr key={`${m.month}-${m.currency}`}>
                    <td className={TD}>
                      {formatMonth(m.month)}
                      {summary.currencies.length > 1 ? (
                        <span className="ml-1 text-fg-muted">{m.currency}</span>
                      ) : null}
                    </td>
                    <td className={`${TD} text-right`}>
                      <MoneyTotals
                        totals={[{ currency: m.currency, amount_minor: m.income_minor }]}
                      />
                    </td>
                    <td className={`${TD} text-right`}>
                      <MoneyTotals
                        totals={[{ currency: m.currency, amount_minor: m.expense_minor }]}
                      />
                    </td>
                    <td className={`${TD} text-right`}>
                      <NetAmount amountMinor={m.net_minor} currency={m.currency} />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-2">
        <CategoryTable title="Income by category" rows={income} />
        <CategoryTable title="Expenses by category" rows={expense} />
      </div>

      <p className="text-xs text-fg-muted">
        Figures are exact sums of recorded transactions in each currency. Conversions, when shown,
        use only exchange rates your team recorded.
        {summary.voided_excluded > 0
          ? ` ${summary.voided_excluded} voided ${
              summary.voided_excluded === 1 ? "transaction is" : "transactions are"
            } excluded.`
          : ""}
      </p>
    </div>
  );
}

function CategoryTable({ title, rows }: { title: string; rows: FinanceSummary["categories"] }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      {rows.length === 0 ? (
        <p className="px-4 pb-4 text-[13px] text-fg-muted">None in this period.</p>
      ) : (
        <table className="w-full text-[13px]">
          <thead className="border-y border-border bg-bg-subtle text-left text-fg-secondary">
            <tr>
              <th className={TH}>Category</th>
              <th className={`${TH} text-right`}>Transactions</th>
              <th className={`${TH} text-right`}>Amount</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {rows.map((r) => (
              <tr key={`${r.category}-${r.currency}`}>
                <td className={TD}>{r.category}</td>
                <td className={`${TD} text-right text-fg-secondary tabular`}>
                  {r.transaction_count}
                </td>
                <td className={`${TD} text-right`}>
                  <MoneyTotals totals={[{ currency: r.currency, amount_minor: r.amount_minor }]} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Card>
  );
}
