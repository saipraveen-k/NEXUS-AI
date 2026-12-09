# Finance Intelligence

Finance is where an AI system can do the most harm with the least effort: a wrong number in a report, a currency silently mixed, a total that a model "rounded" for readability. NEXUS AI's finance module is built on one rule, stated at the top of `services/finance.py`: *every figure is computed deterministically from recorded transactions — SQL sums of integer minor units, per currency. Agents may read these results and explain them; they cannot write financial records.*

## Data model

Table: Finance tables (`models/finance.py`)

| Table | Purpose | Key fields |
| --- | --- | --- |
| `finance_transactions` | The ledger: one row per income or expense | `kind` (`income`/`expense`), `occurred_on`, `description`, `category`, `counterparty`, `amount_minor`, `currency`, `source`, `import_id`, `invoice_id`, `voided_at`/`voided_by_id`/`void_reason` |
| `finance_imports` | One row per imported CSV file | file name, `sha256` of the file, row count |
| `finance_budgets` | Monthly budget per category | `category`, `month`, `amount_minor`, `currency` |
| `finance_invoices` | Invoices to contacts | `number`, `contact_id`, `status` (`draft`, `sent`, `paid`, `void`), `issue_date`, `due_date`, `lines` (JSON), `subtotal_minor`, `tax_rate_bps`, `tax_minor`, `total_minor`, `sent_at`, `paid_on` |
| `finance_exchange_rates` | Rates the organization recorded | `base_currency`, `quote_currency`, `rate` (`Numeric(24,10)`), `effective_on`, `source` |

Three properties run through the design:

- **Integer money.** All amounts are integers in the currency's minor unit; conversions use Python's `Decimal` with 60-digit precision and round **once**, half to even (`core/fx.py`).
- **Append-only ledger.** Transactions are never edited or deleted. A mistake is corrected by **voiding** — an admin-only action that records who voided the entry, when and why — and voided entries are excluded from every total (`test_voids_are_admin_only_and_append_only`).
- **No invented rates.** The platform never fetches or estimates an exchange rate; it uses only rates that an admin recorded, with their source.

## The Finance page

![The Finance page: income, expenses and net per currency for a period, by category and by month, with budget-versus-actual, receivables, invoices, CSV import and recorded exchange rates. Captured from the local development build on 2026-12-08 (dark theme).](../assets/screenshots/17-1-finance.png "Finance page")

Table: Finance API endpoints (`api/v1/routes/finance.py`)

| Area | Endpoints | Role to change |
| --- | --- | --- |
| Transactions | `GET/POST /transactions`, `POST /transactions/{id}/void`, `GET /categories` | member adds; **admin** voids |
| Import | `POST /imports?filename=&default_currency=&preview=`, `GET /imports` | member |
| Reports | `GET /summary` (period, optional report currency) | — (read) |
| Exchange rates | `GET/POST /exchange-rates`, `DELETE /exchange-rates/{id}` | admin |
| Budgets | `GET /budgets`, `PUT /budgets`, `DELETE /budgets/{id}` | admin |
| Receivables | `GET /receivables` | — (read) |
| Invoices | `GET/POST /invoices`, `GET/PATCH /invoices/{id}`, `POST …/sent`, `POST …/payment`, `POST …/void`, `DELETE` | member; **admin** deletes |

## Importing a bank export

![CSV import: the member uploads a file with a preview flag; the API rejects a file whose SHA-256 was imported before; parses strictly (header aliases, dates, amounts, types); if any row is invalid it reports up to 50 errors and imports nothing; with preview it returns the parsed rows; otherwise it inserts all rows with the import id in one transaction and audits it. Source: `apps/api/app/services/finance.py` (`parse_csv`, `import_csv`).](../diagrams/svg/new-csv-import.svg "CSV import")

Small businesses rarely have an accounting API; they have a bank's CSV export. The importer (`parse_csv`) accepts a header row in any case, with common aliases — `date`/`transaction date`/`occurred_on`, `description`/`memo`/`details`, `amount`, `currency`, `category`, `counterparty`/`payee`, `type`/`kind` (`income`/`credit`, `expense`/`debit`). Without a type column, a negative amount is an expense.

Table: CSV import safeguards

| Safeguard | Rule |
| --- | --- |
| Size | At most 1 MB and 5,000 rows |
| Strictness | **All or nothing**: if any row is invalid, nothing is imported, and up to 50 row errors are reported (`test_csv_import_is_all_or_nothing`) |
| Preview | `preview=true` parses and returns the rows without saving, so a person can check before committing |
| Duplicates | The file's SHA-256 is stored; the same file cannot be imported twice — *"This file was already imported…"* (`test_csv_import_preview_commit_and_duplicates`) |
| Traceability | Each transaction records its `import_id`; the import records file name and row count; the action is audited |

## Reports and multi-currency

`summary` returns, for a period of at most five years, income, expenses and net **per currency**, by category and by month, all computed by SQL `SUM` over non-voided transactions. A business that earns in USD and pays some suppliers in EUR sees two honest columns, not one blended number.

![Converting a summary into a report currency: for each currency in the period, the latest rate recorded on or before the period end is looked up in either direction (a direct rate wins a tie); if every currency has a rate, totals are converted exactly and the rates used are listed; if any is missing, the converted totals are null and the missing currencies are named. Source: `docs/architecture/flows.md` ("Exchange-rate conversion"), rendered unchanged.](../diagrams/svg/repo-flows-exchange-rate-conversion.svg "Exchange-rate conversion")

If a person asks for a **report currency**, the summary adds a converted view. It is all-or-nothing in the same spirit as the import: if any currency in the period lacks a recorded rate on or before the period's end, the converted totals are **null** and the missing currencies are listed. The schema's own comment says it: *"Only complete … Nothing is estimated."* Every rate used is returned with its date and source, so a reader can check the conversion.

> **Analysis.** A model asked "what was our net income in USD?" with mixed-currency data will usually produce *a* number. NEXUS AI's finance tools make that impossible to do silently: either the conversion is complete and traceable, or the answer says which rates are missing. This is the property the Executive module (Chapter 20) builds on.

## Budgets, receivables and invoices

- **Budgets** are monthly amounts per category, set by admins; `budget_status` compares them with actual expenses and shows what remains (`test_budgets_against_actuals`).
- **Invoices** have lines, a tax rate in basis points, and computed subtotal, tax and total. Their lifecycle is `draft → sent → paid`, or `void`. Recording a **payment** marks the invoice paid and creates the matching **income transaction** in the ledger, linked by `invoice_id`; reversing the payment voids that transaction and makes the invoice unpaid again (`test_invoice_lifecycle_and_payment`). Marking an invoice *sent* records the date; it does **not** email it.
- **Receivables** report the totals of sent, unpaid invoices and of those past their due date, per currency.

## What agents can do

Table: Finance tools (all Level 0 — read only)

| Tool | Returns |
| --- | --- |
| `finance.summary` | Income, expenses and net per currency for a period, by category and by month |
| `finance.budget_status` | Monthly budgets per category against actual expenses, with remaining amounts |
| `finance.list_transactions` | Up to 50 transactions in a period, optionally filtered by kind, category or text |
| `finance.receivables` | Totals of sent, unpaid invoices and of those overdue |

There is **no finance write tool**. An agent cannot add, void or import a transaction, set a budget, or create, send or mark an invoice. The Finance Agent's role is to read, explain and recommend.

> **Internal evidence.** `test_finance_agent_reads_exact_figures` checks that an agent's tool results carry the exact minor-unit figures. In the recorded live Research run of 2026-12-08 (Chapter 10), the agent called `finance.summary` and reported income of $860.88, which matched the database exactly.

## QuickBooks

Organizations using QuickBooks Online can import transactions through the QuickBooks integration (Chapter 25), at most 366 days and 2,000 records per object type per run. This requires an Intuit OAuth connection; it is covered by tests with a fake client and is classified **Requires external credentials or configuration**.

## Status

Table: Finance capabilities and their status

| Capability | Status |
| --- | --- |
| Append-only ledger with admin voids | Implemented and verified (8 integration tests in `test_finance.py`) |
| Strict CSV import with preview and duplicate detection | Implemented and verified |
| Per-currency reports; exact conversion with recorded rates | Implemented and verified |
| Budgets, invoices with payments, receivables | Implemented and verified |
| Read-only agent tools with exact figures | Implemented and verified (test and live run) |
| QuickBooks import | Implemented but not independently verified; requires external credentials |
| Emailing invoices, payment collection, bank feeds, tax filing | Not implemented |
| Forecasting and anomaly detection | Proposed future enhancement |

> **Analysis.** This is a ledger and reporting tool, not accounting software: there is no double-entry bookkeeping, chart of accounts, reconciliation or tax compliance, and the product should not be described as replacing an accountant. Within that scope, its discipline — integer money, append-only records, all-or-nothing imports and conversions, and read-only agents — is stronger than many spreadsheet-based processes it would replace. One documentation inconsistency was found: the service's module docstring says nothing is "converted between currencies", which predates the exchange-rate feature (Chapter 40).
