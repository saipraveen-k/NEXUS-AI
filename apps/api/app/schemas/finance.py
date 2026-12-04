import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.core.money import MAX_AMOUNT_MINOR
from app.models.finance import EntryKind, InvoiceStatus
from app.schemas.crm import ContactRef, Currency, MoneyTotal
from app.schemas.tasks import PersonRef

Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
PositiveMinor = Annotated[int, Field(gt=0, le=MAX_AMOUNT_MINOR)]
NonNegativeMinor = Annotated[int, Field(ge=0, le=MAX_AMOUNT_MINOR)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


# --- transactions ---------------------------------------------------------------


class TransactionCreate(_Strict):
    kind: EntryKind
    occurred_on: date
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
    ]
    category: Category = "Uncategorized"
    counterparty: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] | None
    ) = None
    amount_minor: PositiveMinor
    currency: Currency = "USD"

    @field_validator("counterparty", mode="before")
    @classmethod
    def _blank(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value


class VoidRequest(_Strict):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


class TransactionOut(BaseModel):
    id: uuid.UUID
    kind: EntryKind
    occurred_on: date
    description: str
    category: str
    counterparty: str | None
    amount_minor: int
    currency: str
    source: str
    import_id: uuid.UUID | None
    invoice_id: uuid.UUID | None
    created_by: PersonRef | None
    created_at: datetime
    voided_at: datetime | None
    voided_by: PersonRef | None
    void_reason: str | None


class TransactionPage(BaseModel):
    items: list[TransactionOut]
    total: int


# --- imports ----------------------------------------------------------------------


class ImportRowError(BaseModel):
    row: int
    message: str


class ImportPreview(BaseModel):
    """Result of checking (and, unless previewing, recording) a CSV file."""

    filename: str
    row_count: int
    imported: bool
    import_id: uuid.UUID | None
    income: list[MoneyTotal]
    expense: list[MoneyTotal]
    first_date: date | None
    last_date: date | None
    sample: list[TransactionCreate]


class ImportOut(BaseModel):
    id: uuid.UUID
    filename: str
    row_count: int
    created_by: PersonRef | None
    created_at: datetime


# --- reports ----------------------------------------------------------------------


class CurrencySummary(BaseModel):
    currency: str
    income_minor: int
    expense_minor: int
    net_minor: int
    transaction_count: int


class CategoryTotal(BaseModel):
    kind: EntryKind
    category: str
    currency: str
    amount_minor: int
    transaction_count: int


class MonthTotal(BaseModel):
    month: date
    currency: str
    income_minor: int
    expense_minor: int
    net_minor: int


class FinanceSummary(BaseModel):
    """Exact totals from recorded, non-voided transactions in the period."""

    start: date
    end: date
    currencies: list[CurrencySummary]
    categories: list[CategoryTotal]
    months: list[MonthTotal]
    voided_excluded: int


# --- budgets ----------------------------------------------------------------------


class BudgetSet(_Strict):
    category: Category
    month: date
    amount_minor: NonNegativeMinor
    currency: Currency = "USD"

    @field_validator("month")
    @classmethod
    def _first_of_month(cls, value: date) -> date:
        return value.replace(day=1)


class BudgetLine(BaseModel):
    id: uuid.UUID | None
    category: str
    currency: str
    budget_minor: int | None
    actual_minor: int
    # budget - actual; negative means over budget. None when there is no budget.
    remaining_minor: int | None
    # actual / budget in basis points (10000 = 100%). None when there is no budget or it is 0.
    used_bps: int | None


class BudgetStatus(BaseModel):
    month: date
    lines: list[BudgetLine]


# --- invoices ---------------------------------------------------------------------


class InvoiceLineIn(_Strict):
    description: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)
    ]
    quantity: Annotated[int, Field(ge=1, le=1_000_000)] = 1
    unit_amount_minor: NonNegativeMinor


class InvoiceLineOut(InvoiceLineIn):
    amount_minor: int


class InvoiceCreate(_Strict):
    number: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
    contact_id: uuid.UUID
    issue_date: date
    due_date: date
    currency: Currency = "USD"
    lines: Annotated[list[InvoiceLineIn], Field(min_length=1, max_length=100)]
    tax_rate_bps: Annotated[int, Field(ge=0, le=10_000)] = 0
    notes: Annotated[str, StringConstraints(max_length=5_000)] = ""


class InvoiceUpdate(_Strict):
    """Only drafts can be edited."""

    number: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)] | None
    ) = None
    issue_date: date | None = None
    due_date: date | None = None
    currency: Currency | None = None
    lines: Annotated[list[InvoiceLineIn], Field(min_length=1, max_length=100)] | None = None
    tax_rate_bps: Annotated[int, Field(ge=0, le=10_000)] | None = None
    notes: Annotated[str, StringConstraints(max_length=5_000)] | None = None


class InvoicePayment(_Strict):
    paid_on: date
    category: Category = "Sales"


class InvoiceOut(BaseModel):
    id: uuid.UUID
    number: str
    contact: ContactRef
    status: InvoiceStatus
    issue_date: date
    due_date: date
    currency: str
    lines: list[InvoiceLineOut]
    subtotal_minor: int
    tax_rate_bps: int
    tax_minor: int
    total_minor: int
    notes: str
    sent_at: datetime | None
    paid_on: date | None
    overdue: bool
    payment_transaction_id: uuid.UUID | None
    created_by: PersonRef | None
    created_at: datetime
    updated_at: datetime


class Receivables(BaseModel):
    """Sent, unpaid invoices."""

    outstanding_count: int
    outstanding: list[MoneyTotal]
    overdue_count: int
    overdue: list[MoneyTotal]
