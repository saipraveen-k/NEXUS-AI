"""Finance: ledger, CSV import, reports, budgets and invoices.

Every figure here is computed deterministically from recorded transactions
(SQL sums of integer minor units, per currency). Nothing is estimated,
converted between currencies or produced by a model. Agents may read these
results and explain them; they cannot write financial records.
"""

import csv
import hashlib
import io
import uuid
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from pydantic import ValidationError
from sqlalchemy import Select, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import AppError, ConflictError, NotFoundError
from app.core.fx import convert_minor, invert
from app.core.money import CURRENCY_PATTERN, MAX_AMOUNT_MINOR, parse_decimal
from app.models.crm import Contact
from app.models.finance import (
    Budget,
    EntryKind,
    ExchangeRate,
    FinanceImport,
    Invoice,
    InvoiceStatus,
    Transaction,
)
from app.models.user import User
from app.schemas.crm import ContactRef, MoneyTotal
from app.schemas.finance import (
    BudgetLine,
    BudgetSet,
    BudgetStatus,
    CategoryTotal,
    ConvertedSummary,
    CurrencySummary,
    ExchangeRateCreate,
    ExchangeRateOut,
    FinanceSummary,
    ImportOut,
    ImportPreview,
    ImportRowError,
    InvoiceCreate,
    InvoiceLineIn,
    InvoiceLineOut,
    InvoiceOut,
    InvoicePayment,
    InvoiceUpdate,
    MonthTotal,
    RateUsed,
    Receivables,
    TransactionCreate,
    TransactionOut,
    TransactionPage,
)
from app.schemas.tasks import PersonRef
from app.services import audit

if TYPE_CHECKING:
    from app.api.deps import OrgContext, RequestContext

MAX_IMPORT_BYTES = 1024 * 1024
MAX_IMPORT_ROWS = 5_000
MAX_REPORTED_ERRORS = 50


class InvalidFinanceInputError(AppError):
    status_code = 422
    code = "invalid_input"


class ImportFileError(AppError):
    """The CSV could not be imported; ``details`` lists the problem rows."""

    status_code = 422
    code = "invalid_import"


class ImportTooLargeError(AppError):
    status_code = 413
    code = "import_too_large"


def latest_calendar_date() -> date:
    from app.services.crm import latest_calendar_date as latest

    return latest()


def utc_today() -> date:
    return datetime.now(UTC).date()


# --- helpers --------------------------------------------------------------------


async def _people(session: AsyncSession, ids: Iterable[uuid.UUID | None]) -> dict[uuid.UUID, str]:
    wanted = {i for i in ids if i}
    if not wanted:
        return {}
    rows = await session.execute(select(User.id, User.full_name).where(User.id.in_(wanted)))
    return {row[0]: row[1] for row in rows.all()}


def _person(people: dict[uuid.UUID, str], user_id: uuid.UUID | None) -> PersonRef | None:
    return PersonRef(id=user_id, full_name=people[user_id]) if user_id in people else None


def _totals(rows: Iterable[tuple[str, int]]) -> list[MoneyTotal]:
    sums: dict[str, int] = defaultdict(int)
    for currency, amount in rows:
        sums[currency] += int(amount)
    return [MoneyTotal(currency=c, amount_minor=a) for c, a in sorted(sums.items())]


def _record(
    session: AsyncSession,
    org: "OrgContext",
    ctx: "RequestContext",
    action: str,
    resource_type: str,
    resource_id: uuid.UUID,
    details: dict[str, Any] | None = None,
) -> None:
    audit.record(
        session,
        action=action,
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
    )


def _check_not_future(day: date, what: str) -> None:
    if day > latest_calendar_date():
        raise InvalidFinanceInputError(f"{what} cannot be in the future.")


# --- transactions ---------------------------------------------------------------


async def _transactions_out(
    session: AsyncSession, items: list[Transaction]
) -> list[TransactionOut]:
    people = await _people(
        session, [t.created_by_id for t in items] + [t.voided_by_id for t in items]
    )
    return [
        TransactionOut(
            id=t.id,
            kind=t.kind,
            occurred_on=t.occurred_on,
            description=t.description,
            category=t.category,
            counterparty=t.counterparty,
            amount_minor=t.amount_minor,
            currency=t.currency,
            source=t.source,
            import_id=t.import_id,
            invoice_id=t.invoice_id,
            created_by=_person(people, t.created_by_id),
            created_at=t.created_at,
            voided_at=t.voided_at,
            voided_by=_person(people, t.voided_by_id),
            void_reason=t.void_reason,
        )
        for t in items
    ]


def _filtered(
    query: Select[Any],
    *,
    start: date | None,
    end: date | None,
    kind: EntryKind | None = None,
    category: str | None = None,
    q: str | None = None,
    include_voided: bool = False,
) -> Select[Any]:
    if start:
        query = query.where(Transaction.occurred_on >= start)
    if end:
        query = query.where(Transaction.occurred_on <= end)
    if kind:
        query = query.where(Transaction.kind == kind)
    if category:
        query = query.where(Transaction.category == category)
    if q:
        pattern = f"%{q.replace('%', r'\%').replace('_', r'\_')}%"
        query = query.where(
            or_(Transaction.description.ilike(pattern), Transaction.counterparty.ilike(pattern))
        )
    if not include_voided:
        query = query.where(Transaction.voided_at.is_(None))
    return query


async def list_transactions(
    session: AsyncSession,
    *,
    start: date | None,
    end: date | None,
    kind: EntryKind | None,
    category: str | None,
    q: str | None,
    include_voided: bool,
    limit: int,
    offset: int,
) -> TransactionPage:
    filters: dict[str, Any] = {
        "start": start,
        "end": end,
        "kind": kind,
        "category": category,
        "q": q.strip() if q else None,
        "include_voided": include_voided,
    }
    total = await session.scalar(
        _filtered(select(func.count()).select_from(Transaction), **filters)
    )
    items = list(
        (
            await session.scalars(
                _filtered(select(Transaction), **filters)
                .order_by(Transaction.occurred_on.desc(), Transaction.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
        ).all()
    )
    return TransactionPage(items=await _transactions_out(session, items), total=int(total or 0))


async def create_transaction(
    session: AsyncSession, *, org: "OrgContext", data: TransactionCreate, ctx: "RequestContext"
) -> TransactionOut:
    _check_not_future(data.occurred_on, "A transaction date")
    transaction = Transaction(
        organization_id=org.organization_id,
        source="manual",
        created_by_id=org.principal.user_id,
        **data.model_dump(),
    )
    session.add(transaction)
    await session.flush()
    _record(
        session,
        org,
        ctx,
        "finance.transaction_created",
        "finance_transaction",
        transaction.id,
        {"kind": data.kind.value, "amount_minor": data.amount_minor, "currency": data.currency},
    )
    await session.commit()
    return (await _transactions_out(session, [transaction]))[0]


async def void_transaction(
    session: AsyncSession,
    *,
    org: "OrgContext",
    transaction_id: uuid.UUID,
    reason: str,
    ctx: "RequestContext",
) -> TransactionOut:
    # Check first without a lock: a voided row no longer passes the update policy, so
    # locking it would hide it and report "not found" instead of "already void".
    existing = await session.scalar(
        select(Transaction.voided_at).where(Transaction.id == transaction_id)
    )
    if existing is not None:
        raise ConflictError("This transaction is already void.")
    transaction = await session.scalar(
        select(Transaction).where(Transaction.id == transaction_id).with_for_update()
    )
    if transaction is None:
        raise NotFoundError("Transaction not found.")
    if transaction.voided_at is not None:
        raise ConflictError("This transaction is already void.")
    transaction.voided_at = datetime.now(UTC)
    transaction.voided_by_id = org.principal.user_id
    transaction.void_reason = reason
    if transaction.invoice_id is not None:
        # The payment is reversed, so the invoice is unpaid again.
        invoice = await session.scalar(select(Invoice).where(Invoice.id == transaction.invoice_id))
        if invoice is not None and invoice.status == InvoiceStatus.PAID:
            invoice.status = InvoiceStatus.SENT
            invoice.paid_on = None
    _record(
        session,
        org,
        ctx,
        "finance.transaction_voided",
        "finance_transaction",
        transaction.id,
        {
            "reason": reason,
            "amount_minor": transaction.amount_minor,
            "currency": transaction.currency,
        },
    )
    await session.commit()
    return (await _transactions_out(session, [transaction]))[0]


async def categories(session: AsyncSession) -> list[str]:
    rows = await session.scalars(
        select(Transaction.category).union(select(Budget.category)).order_by(Transaction.category)
    )
    return list(rows.all())


# --- CSV import -----------------------------------------------------------------

_HEADER_ALIASES = {
    "date": "date",
    "occurred_on": "date",
    "transaction date": "date",
    "description": "description",
    "memo": "description",
    "details": "description",
    "amount": "amount",
    "currency": "currency",
    "category": "category",
    "counterparty": "counterparty",
    "payee": "counterparty",
    "type": "type",
    "kind": "type",
}
_TYPE_VALUES = {
    "income": EntryKind.INCOME,
    "credit": EntryKind.INCOME,
    "expense": EntryKind.EXPENSE,
    "debit": EntryKind.EXPENSE,
}


def parse_csv(
    raw: bytes, *, default_currency: str
) -> tuple[list[TransactionCreate], list[ImportRowError]]:
    """Strictly parse a transactions CSV. Rows are returned only if every row is valid.

    Columns (header required, case-insensitive): ``date`` (YYYY-MM-DD), ``description``,
    ``amount``; optional ``currency``, ``category``, ``counterparty`` and ``type``
    (income/expense). Without ``type``, a negative amount is an expense.
    """
    if len(raw) > MAX_IMPORT_BYTES:
        raise ImportTooLargeError("Import files can be at most 1 MB. Split the file.")
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportFileError("The file is not UTF-8 text. Export it as CSV (UTF-8).") from exc
    if "\x00" in text:
        raise ImportFileError("The file is not a CSV text file.")
    try:
        dialect = csv.Sniffer().sniff(text[:4096], delimiters=",;\t")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(text), dialect)
    try:
        header = next(reader)
    except StopIteration as exc:
        raise ImportFileError("The file is empty.") from exc
    columns = [_HEADER_ALIASES.get(h.strip().lower()) for h in header]
    missing = {"date", "description", "amount"} - {c for c in columns if c}
    if missing:
        raise ImportFileError(
            "The header row must include date, description and amount columns. Missing: "
            + ", ".join(sorted(missing))
            + "."
        )

    today_limit = latest_calendar_date()
    rows: list[TransactionCreate] = []
    errors: list[ImportRowError] = []
    for line_number, values in enumerate(reader, start=2):
        if not any(v.strip() for v in values):
            continue
        if len(rows) + len(errors) >= MAX_IMPORT_ROWS:
            raise ImportTooLargeError(f"Import at most {MAX_IMPORT_ROWS} rows per file.")
        record = {c: v.strip() for c, v in zip(columns, values, strict=False) if c}

        def fail(message: str, line: int = line_number) -> None:
            if len(errors) < MAX_REPORTED_ERRORS:
                errors.append(ImportRowError(row=line, message=message))

        currency = (record.get("currency") or default_currency).upper()
        if not CURRENCY_PATTERN.match(currency):
            fail(f'"{currency}" is not a 3-letter currency code.')
            continue
        raw_date = record.get("date", "")
        try:
            if len(raw_date) != 10:
                raise ValueError
            occurred_on = date.fromisoformat(raw_date)
        except ValueError:
            fail(f'"{raw_date}" is not a date in YYYY-MM-DD format.')
            continue
        if occurred_on > today_limit:
            fail("The date is in the future.")
            continue
        amount = parse_decimal(record.get("amount", ""), currency)
        if amount is None or amount == 0:
            fail(f'"{record.get("amount", "")}" is not a valid non-zero {currency} amount.')
            continue
        raw_type = (record.get("type") or "").lower()
        if raw_type:
            if raw_type not in _TYPE_VALUES:
                fail(f'Type must be income or expense, not "{raw_type}".')
                continue
            if amount < 0:
                fail("With a type column, amounts must be positive.")
                continue
            kind = _TYPE_VALUES[raw_type]
        else:
            kind = EntryKind.EXPENSE if amount < 0 else EntryKind.INCOME
        try:
            rows.append(
                TransactionCreate(
                    kind=kind,
                    occurred_on=occurred_on,
                    description=record.get("description", ""),
                    category=record.get("category") or "Uncategorized",
                    counterparty=record.get("counterparty") or None,
                    amount_minor=abs(amount),
                    currency=currency,
                )
            )
        except ValidationError as exc:
            first = exc.errors()[0]
            field = ".".join(str(p) for p in first["loc"])
            fail(f"{field}: {first['msg']}")
    if not rows and not errors:
        raise ImportFileError("The file has a header but no transactions.")
    return rows, errors


async def import_csv(
    session: AsyncSession,
    *,
    org: "OrgContext",
    raw: bytes,
    filename: str,
    default_currency: str,
    preview: bool,
    ctx: "RequestContext",
) -> ImportPreview:
    rows, errors = parse_csv(raw, default_currency=default_currency)
    if errors:
        raise ImportFileError(
            f"{len(errors)}{'+' if len(errors) >= MAX_REPORTED_ERRORS else ''} rows have "
            "problems. Nothing was imported.",
            details=[e.model_dump() for e in errors],
        )
    digest = hashlib.sha256(raw).hexdigest()
    previous = await session.scalar(select(FinanceImport).where(FinanceImport.sha256 == digest))
    if previous is not None:
        raise ConflictError(
            f'This file was already imported ("{previous.filename}", '
            f"{previous.created_at:%Y-%m-%d}). Nothing was imported."
        )
    result = ImportPreview(
        filename=filename,
        row_count=len(rows),
        imported=False,
        import_id=None,
        income=_totals((r.currency, r.amount_minor) for r in rows if r.kind == EntryKind.INCOME),
        expense=_totals((r.currency, r.amount_minor) for r in rows if r.kind == EntryKind.EXPENSE),
        first_date=min(r.occurred_on for r in rows),
        last_date=max(r.occurred_on for r in rows),
        sample=rows[:5],
    )
    if preview:
        return result
    batch = FinanceImport(
        organization_id=org.organization_id,
        filename=filename,
        sha256=digest,
        row_count=len(rows),
        created_by_id=org.principal.user_id,
    )
    session.add(batch)
    await session.flush()
    session.add_all(
        Transaction(
            organization_id=org.organization_id,
            source="import",
            import_id=batch.id,
            created_by_id=org.principal.user_id,
            **r.model_dump(),
        )
        for r in rows
    )
    _record(
        session,
        org,
        ctx,
        "finance.transactions_imported",
        "finance_import",
        batch.id,
        {"filename": filename, "rows": len(rows)},
    )
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("This file was already imported. Nothing was imported.") from exc
    return result.model_copy(update={"imported": True, "import_id": batch.id})


async def list_imports(session: AsyncSession) -> list[ImportOut]:
    items = list(
        (
            await session.scalars(
                select(FinanceImport).order_by(FinanceImport.created_at.desc()).limit(100)
            )
        ).all()
    )
    people = await _people(session, [i.created_by_id for i in items])
    return [
        ImportOut(
            id=i.id,
            filename=i.filename,
            row_count=i.row_count,
            created_by=_person(people, i.created_by_id),
            created_at=i.created_at,
        )
        for i in items
    ]


# --- reports --------------------------------------------------------------------


async def summary(
    session: AsyncSession, *, start: date, end: date, report_currency: str | None = None
) -> FinanceSummary:
    if start > end:
        raise InvalidFinanceInputError("The start date must be on or before the end date.")
    if (end - start).days > 366 * 5:
        raise InvalidFinanceInputError("Choose a period of at most five years.")
    in_period = (
        Transaction.occurred_on >= start,
        Transaction.occurred_on <= end,
        Transaction.voided_at.is_(None),
    )
    month = func.date_trunc("month", Transaction.occurred_on).cast(Transaction.occurred_on.type)
    totals = (
        await session.execute(
            select(
                Transaction.currency,
                Transaction.kind,
                func.sum(Transaction.amount_minor),
                func.count(),
            )
            .where(*in_period)
            .group_by(Transaction.currency, Transaction.kind)
        )
    ).all()
    by_category = (
        await session.execute(
            select(
                Transaction.kind,
                Transaction.category,
                Transaction.currency,
                func.sum(Transaction.amount_minor),
                func.count(),
            )
            .where(*in_period)
            .group_by(Transaction.kind, Transaction.category, Transaction.currency)
        )
    ).all()
    by_month = (
        await session.execute(
            select(
                month, Transaction.currency, Transaction.kind, func.sum(Transaction.amount_minor)
            )
            .where(*in_period)
            .group_by(month, Transaction.currency, Transaction.kind)
        )
    ).all()
    voided = await session.scalar(
        select(func.count())
        .select_from(Transaction)
        .where(
            Transaction.occurred_on >= start,
            Transaction.occurred_on <= end,
            Transaction.voided_at.is_not(None),
        )
    )

    per_currency: dict[str, dict[str, int]] = defaultdict(
        lambda: {"income": 0, "expense": 0, "count": 0}
    )
    for currency, kind, amount, count in totals:
        per_currency[currency][kind.value] += int(amount)
        per_currency[currency]["count"] += int(count)
    per_month: dict[tuple[date, str], dict[str, int]] = defaultdict(
        lambda: {"income": 0, "expense": 0}
    )
    for month_start, currency, kind, amount in by_month:
        per_month[(month_start, currency)][kind.value] += int(amount)

    return FinanceSummary(
        start=start,
        end=end,
        currencies=[
            CurrencySummary(
                currency=c,
                income_minor=v["income"],
                expense_minor=v["expense"],
                net_minor=v["income"] - v["expense"],
                transaction_count=v["count"],
            )
            for c, v in sorted(per_currency.items())
        ],
        categories=sorted(
            (
                CategoryTotal(
                    kind=kind,
                    category=category,
                    currency=currency,
                    amount_minor=int(amount),
                    transaction_count=int(count),
                )
                for kind, category, currency, amount, count in by_category
            ),
            key=lambda c: (c.kind.value, c.currency, -c.amount_minor, c.category),
        ),
        months=[
            MonthTotal(
                month=m,
                currency=c,
                income_minor=v["income"],
                expense_minor=v["expense"],
                net_minor=v["income"] - v["expense"],
            )
            for (m, c), v in sorted(per_month.items())
        ],
        voided_excluded=int(voided or 0),
        converted=await _convert(session, per_currency, report_currency, end)
        if report_currency
        else None,
    )


# --- exchange rates -------------------------------------------------------------


async def _rate_for(
    session: AsyncSession, from_currency: str, to_currency: str, on: date
) -> RateUsed | None:
    """The latest rate recorded on or before ``on`` for the pair, in either direction
    (a direct rate wins a tie)."""
    rows = (
        await session.scalars(
            select(ExchangeRate)
            .where(
                or_(
                    (ExchangeRate.base_currency == from_currency)
                    & (ExchangeRate.quote_currency == to_currency),
                    (ExchangeRate.base_currency == to_currency)
                    & (ExchangeRate.quote_currency == from_currency),
                ),
                ExchangeRate.effective_on <= on,
            )
            .order_by(ExchangeRate.effective_on.desc())
            .limit(2)
        )
    ).all()
    if not rows:
        return None
    best = rows[0]
    if len(rows) > 1 and rows[1].effective_on == best.effective_on:
        best = next(r for r in rows if r.base_currency == from_currency)
    inverted = best.base_currency != from_currency
    rate = invert(best.rate) if inverted else best.rate
    return RateUsed(
        from_currency=from_currency,
        to_currency=to_currency,
        rate=format(rate.normalize(), "f"),
        inverted=inverted,
        effective_on=best.effective_on,
        source=best.source,
    )


async def _convert(
    session: AsyncSession,
    per_currency: dict[str, dict[str, int]],
    target: str,
    on: date,
) -> ConvertedSummary:
    income = expense = 0
    rates: list[RateUsed] = []
    missing: list[str] = []
    for currency, values in sorted(per_currency.items()):
        if currency == target:
            income += values["income"]
            expense += values["expense"]
            continue
        used = await _rate_for(session, currency, target, on)
        if used is None:
            missing.append(currency)
            continue
        rates.append(used)
        rate = Decimal(used.rate)
        income += convert_minor(values["income"], currency, target, rate)
        expense += convert_minor(values["expense"], currency, target, rate)
    complete = not missing
    return ConvertedSummary(
        currency=target,
        complete=complete,
        income_minor=income if complete else None,
        expense_minor=expense if complete else None,
        net_minor=income - expense if complete else None,
        rates=rates,
        missing=missing,
    )


def _rate_out(rate: ExchangeRate, people: dict[uuid.UUID, str]) -> ExchangeRateOut:
    return ExchangeRateOut(
        id=rate.id,
        base_currency=rate.base_currency,
        quote_currency=rate.quote_currency,
        rate=format(rate.rate.normalize(), "f"),
        effective_on=rate.effective_on,
        source=rate.source,
        created_by=_person(people, rate.created_by_id),
        created_at=rate.created_at,
    )


async def list_rates(session: AsyncSession) -> list[ExchangeRateOut]:
    rates = (
        await session.scalars(
            select(ExchangeRate)
            .order_by(
                ExchangeRate.effective_on.desc(),
                ExchangeRate.base_currency,
                ExchangeRate.quote_currency,
            )
            .limit(500)
        )
    ).all()
    people = await _people(session, (r.created_by_id for r in rates))
    return [_rate_out(r, people) for r in rates]


async def create_rate(
    session: AsyncSession, *, org: "OrgContext", data: ExchangeRateCreate, ctx: "RequestContext"
) -> ExchangeRateOut:
    rate = ExchangeRate(
        organization_id=org.organization_id,
        created_by_id=org.principal.user_id,
        **data.model_dump(),
    )
    try:
        async with session.begin_nested():
            session.add(rate)
            await session.flush()
    except IntegrityError as exc:
        raise ConflictError(
            f"A {data.base_currency}/{data.quote_currency} rate for "
            f"{data.effective_on.isoformat()} is already recorded. Delete it first to correct it."
        ) from exc
    await session.refresh(rate)
    _record(
        session,
        org,
        ctx,
        "finance.exchange_rate_recorded",
        "finance_exchange_rate",
        rate.id,
        {
            "pair": f"{rate.base_currency}/{rate.quote_currency}",
            "rate": format(rate.rate.normalize(), "f"),
            "effective_on": rate.effective_on.isoformat(),
            "source": rate.source,
        },
    )
    await session.commit()
    return _rate_out(rate, await _people(session, [rate.created_by_id]))


async def delete_rate(
    session: AsyncSession, *, org: "OrgContext", rate_id: uuid.UUID, ctx: "RequestContext"
) -> None:
    rate = await session.scalar(select(ExchangeRate).where(ExchangeRate.id == rate_id))
    if rate is None:
        raise NotFoundError("Exchange rate not found.")
    _record(
        session,
        org,
        ctx,
        "finance.exchange_rate_deleted",
        "finance_exchange_rate",
        rate.id,
        {
            "pair": f"{rate.base_currency}/{rate.quote_currency}",
            "rate": format(rate.rate.normalize(), "f"),
            "effective_on": rate.effective_on.isoformat(),
        },
    )
    await session.delete(rate)
    await session.commit()


# --- budgets --------------------------------------------------------------------


def _month_end(month: date) -> date:
    following = date(month.year + (month.month == 12), month.month % 12 + 1, 1)
    return date.fromordinal(following.toordinal() - 1)


async def set_budget(
    session: AsyncSession, *, org: "OrgContext", data: BudgetSet, ctx: "RequestContext"
) -> BudgetLine:
    budget = await session.scalar(
        select(Budget).where(
            Budget.month == data.month,
            Budget.category == data.category,
            Budget.currency == data.currency,
        )
    )
    if budget is None:
        budget = Budget(
            organization_id=org.organization_id,
            created_by_id=org.principal.user_id,
            **data.model_dump(),
        )
        session.add(budget)
    else:
        budget.amount_minor = data.amount_minor
    await session.flush()
    _record(
        session,
        org,
        ctx,
        "finance.budget_set",
        "finance_budget",
        budget.id,
        {
            "category": data.category,
            "month": data.month.isoformat(),
            "amount_minor": data.amount_minor,
            "currency": data.currency,
        },
    )
    await session.commit()
    status = await budget_status(session, month=data.month)
    return next(line for line in status.lines if line.id == budget.id)


async def delete_budget(
    session: AsyncSession, *, org: "OrgContext", budget_id: uuid.UUID, ctx: "RequestContext"
) -> None:
    budget = await session.scalar(select(Budget).where(Budget.id == budget_id))
    if budget is None:
        raise NotFoundError("Budget not found.")
    _record(
        session,
        org,
        ctx,
        "finance.budget_deleted",
        "finance_budget",
        budget.id,
        {"category": budget.category, "month": budget.month.isoformat()},
    )
    await session.delete(budget)
    await session.commit()


async def budget_status(session: AsyncSession, *, month: date) -> BudgetStatus:
    """Budget against actual expenses for one month, per category and currency.
    Expense categories without a budget are listed too, so nothing is hidden."""
    month = month.replace(day=1)
    budgets = list((await session.scalars(select(Budget).where(Budget.month == month))).all())
    actual_rows = (
        await session.execute(
            select(Transaction.category, Transaction.currency, func.sum(Transaction.amount_minor))
            .where(
                Transaction.kind == EntryKind.EXPENSE,
                Transaction.voided_at.is_(None),
                Transaction.occurred_on >= month,
                Transaction.occurred_on <= _month_end(month),
            )
            .group_by(Transaction.category, Transaction.currency)
        )
    ).all()
    actual = {(category, currency): int(amount) for category, currency, amount in actual_rows}
    lines: list[BudgetLine] = []
    for b in budgets:
        spent = actual.pop((b.category, b.currency), 0)
        lines.append(
            BudgetLine(
                id=b.id,
                category=b.category,
                currency=b.currency,
                budget_minor=b.amount_minor,
                actual_minor=spent,
                remaining_minor=b.amount_minor - spent,
                used_bps=(spent * 10_000) // b.amount_minor if b.amount_minor else None,
            )
        )
    for (category, currency), spent in actual.items():
        lines.append(
            BudgetLine(
                id=None,
                category=category,
                currency=currency,
                budget_minor=None,
                actual_minor=spent,
                remaining_minor=None,
                used_bps=None,
            )
        )
    lines.sort(key=lambda line: (line.budget_minor is None, line.currency, line.category))
    return BudgetStatus(month=month, lines=lines)


# --- invoices -------------------------------------------------------------------


def compute_lines(
    lines: list[InvoiceLineIn], tax_rate_bps: int
) -> tuple[list[InvoiceLineOut], int, int, int]:
    """Line amounts, subtotal, tax (rounded half up once, on the subtotal) and total."""
    out = [
        InvoiceLineOut(**line.model_dump(), amount_minor=line.quantity * line.unit_amount_minor)
        for line in lines
    ]
    subtotal = sum(line.amount_minor for line in out)
    tax = (subtotal * tax_rate_bps + 5_000) // 10_000
    total = subtotal + tax
    if total > MAX_AMOUNT_MINOR:
        raise InvalidFinanceInputError("The invoice total is too large.")
    return out, subtotal, tax, total


async def _invoices_out(session: AsyncSession, invoices: list[Invoice]) -> list[InvoiceOut]:
    if not invoices:
        return []
    contacts = {
        c.id: c
        for c in (
            await session.scalars(
                select(Contact).where(Contact.id.in_({i.contact_id for i in invoices}))
            )
        ).all()
    }
    payments = {
        row[0]: row[1]
        for row in (
            await session.execute(
                select(Transaction.invoice_id, Transaction.id).where(
                    Transaction.invoice_id.in_([i.id for i in invoices]),
                    Transaction.voided_at.is_(None),
                )
            )
        ).all()
    }
    people = await _people(session, [i.created_by_id for i in invoices])
    today = utc_today()
    out = []
    for i in invoices:
        contact = contacts.get(i.contact_id)
        out.append(
            InvoiceOut(
                id=i.id,
                number=i.number,
                contact=ContactRef(
                    id=i.contact_id,
                    full_name=contact.full_name if contact else "Unknown contact",
                    company=contact.company if contact else None,
                ),
                status=i.status,
                issue_date=i.issue_date,
                due_date=i.due_date,
                currency=i.currency,
                lines=[InvoiceLineOut(**line) for line in i.lines],
                subtotal_minor=i.subtotal_minor,
                tax_rate_bps=i.tax_rate_bps,
                tax_minor=i.tax_minor,
                total_minor=i.total_minor,
                notes=i.notes,
                sent_at=i.sent_at,
                paid_on=i.paid_on,
                overdue=i.status == InvoiceStatus.SENT and i.due_date < today,
                payment_transaction_id=payments.get(i.id),
                created_by=_person(people, i.created_by_id),
                created_at=i.created_at,
                updated_at=i.updated_at,
            )
        )
    return out


async def _get_invoice(
    session: AsyncSession, invoice_id: uuid.UUID, *, lock: bool = False
) -> Invoice:
    query = select(Invoice).where(Invoice.id == invoice_id)
    if lock:
        query = query.with_for_update()
    invoice = await session.scalar(query)
    if invoice is None:
        raise NotFoundError("Invoice not found.")
    return invoice


async def list_invoices(session: AsyncSession, *, status: InvoiceStatus | None) -> list[InvoiceOut]:
    query = (
        select(Invoice).order_by(Invoice.issue_date.desc(), Invoice.created_at.desc()).limit(500)
    )
    if status:
        query = query.where(Invoice.status == status)
    return await _invoices_out(session, list((await session.scalars(query)).all()))


async def get_invoice(session: AsyncSession, invoice_id: uuid.UUID) -> InvoiceOut:
    return (await _invoices_out(session, [await _get_invoice(session, invoice_id)]))[0]


async def _commit_number(session: AsyncSession) -> None:
    try:
        await session.commit()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("An invoice with this number already exists.") from exc


async def create_invoice(
    session: AsyncSession, *, org: "OrgContext", data: InvoiceCreate, ctx: "RequestContext"
) -> InvoiceOut:
    if data.due_date < data.issue_date:
        raise InvalidFinanceInputError("The due date cannot be before the issue date.")
    contact = await session.scalar(select(Contact.id).where(Contact.id == data.contact_id))
    if contact is None:
        raise NotFoundError("Contact not found.")
    lines, subtotal, tax, total = compute_lines(data.lines, data.tax_rate_bps)
    invoice = Invoice(
        organization_id=org.organization_id,
        number=data.number,
        contact_id=data.contact_id,
        status=InvoiceStatus.DRAFT,
        issue_date=data.issue_date,
        due_date=data.due_date,
        currency=data.currency,
        lines=[line.model_dump() for line in lines],
        subtotal_minor=subtotal,
        tax_rate_bps=data.tax_rate_bps,
        tax_minor=tax,
        total_minor=total,
        notes=data.notes,
        created_by_id=org.principal.user_id,
    )
    session.add(invoice)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise ConflictError("An invoice with this number already exists.") from exc
    _record(
        session,
        org,
        ctx,
        "finance.invoice_created",
        "finance_invoice",
        invoice.id,
        {"number": data.number, "total_minor": total, "currency": data.currency},
    )
    await _commit_number(session)
    return await get_invoice(session, invoice.id)


async def update_invoice(
    session: AsyncSession,
    *,
    org: "OrgContext",
    invoice_id: uuid.UUID,
    data: InvoiceUpdate,
    ctx: "RequestContext",
) -> InvoiceOut:
    invoice = await _get_invoice(session, invoice_id, lock=True)
    if invoice.status != InvoiceStatus.DRAFT:
        raise ConflictError("Only draft invoices can be edited. Void it and create a new one.")
    changes = data.model_dump(exclude_unset=True)
    for field in ("number", "issue_date", "due_date", "currency", "notes"):
        if changes.get(field) is not None:
            setattr(invoice, field, changes[field])
    if invoice.due_date < invoice.issue_date:
        raise InvalidFinanceInputError("The due date cannot be before the issue date.")
    if data.lines is not None or data.tax_rate_bps is not None:
        lines_in = data.lines or [
            InvoiceLineIn(**{k: v for k, v in line.items() if k != "amount_minor"})
            for line in invoice.lines
        ]
        rate = data.tax_rate_bps if data.tax_rate_bps is not None else invoice.tax_rate_bps
        lines, subtotal, tax, total = compute_lines(lines_in, rate)
        invoice.lines = [line.model_dump() for line in lines]
        invoice.tax_rate_bps = rate
        invoice.subtotal_minor, invoice.tax_minor, invoice.total_minor = subtotal, tax, total
    _record(
        session,
        org,
        ctx,
        "finance.invoice_updated",
        "finance_invoice",
        invoice.id,
        {"fields": sorted(changes)},
    )
    await _commit_number(session)
    return await get_invoice(session, invoice.id)


async def mark_sent(
    session: AsyncSession, *, org: "OrgContext", invoice_id: uuid.UUID, ctx: "RequestContext"
) -> InvoiceOut:
    """Record that the invoice was sent to the customer. NEXUS does not send it."""
    invoice = await _get_invoice(session, invoice_id, lock=True)
    if invoice.status != InvoiceStatus.DRAFT:
        raise ConflictError(f"This invoice is {invoice.status.value}, not a draft.")
    invoice.status = InvoiceStatus.SENT
    invoice.sent_at = datetime.now(UTC)
    _record(
        session,
        org,
        ctx,
        "finance.invoice_sent",
        "finance_invoice",
        invoice.id,
        {"number": invoice.number},
    )
    await session.commit()
    return await get_invoice(session, invoice.id)


async def mark_paid(
    session: AsyncSession,
    *,
    org: "OrgContext",
    invoice_id: uuid.UUID,
    data: InvoicePayment,
    ctx: "RequestContext",
) -> InvoiceOut:
    """Record full payment: the invoice becomes paid and an income transaction for its
    exact total is added to the ledger."""
    invoice = await _get_invoice(session, invoice_id, lock=True)
    if invoice.status not in (InvoiceStatus.DRAFT, InvoiceStatus.SENT):
        raise ConflictError(f"This invoice is {invoice.status.value}.")
    if invoice.total_minor <= 0:
        raise InvalidFinanceInputError("This invoice has nothing to pay.")
    _check_not_future(data.paid_on, "A payment date")
    contact = await session.scalar(select(Contact).where(Contact.id == invoice.contact_id))
    invoice.status = InvoiceStatus.PAID
    invoice.paid_on = data.paid_on
    if invoice.sent_at is None:
        invoice.sent_at = datetime.now(UTC)
    session.add(
        Transaction(
            organization_id=org.organization_id,
            kind=EntryKind.INCOME,
            occurred_on=data.paid_on,
            description=f"Payment of invoice {invoice.number}",
            category=data.category,
            counterparty=contact.full_name if contact else None,
            amount_minor=invoice.total_minor,
            currency=invoice.currency,
            source="invoice",
            invoice_id=invoice.id,
            created_by_id=org.principal.user_id,
        )
    )
    _record(
        session,
        org,
        ctx,
        "finance.invoice_paid",
        "finance_invoice",
        invoice.id,
        {
            "number": invoice.number,
            "total_minor": invoice.total_minor,
            "currency": invoice.currency,
        },
    )
    await session.commit()
    return await get_invoice(session, invoice.id)


async def void_invoice(
    session: AsyncSession, *, org: "OrgContext", invoice_id: uuid.UUID, ctx: "RequestContext"
) -> InvoiceOut:
    invoice = await _get_invoice(session, invoice_id, lock=True)
    if invoice.status == InvoiceStatus.PAID:
        raise ConflictError(
            "Paid invoices cannot be voided. An admin can void the payment transaction first."
        )
    if invoice.status == InvoiceStatus.VOID:
        raise ConflictError("This invoice is already void.")
    invoice.status = InvoiceStatus.VOID
    _record(
        session,
        org,
        ctx,
        "finance.invoice_voided",
        "finance_invoice",
        invoice.id,
        {"number": invoice.number},
    )
    await session.commit()
    return await get_invoice(session, invoice.id)


async def delete_invoice(
    session: AsyncSession, *, org: "OrgContext", invoice_id: uuid.UUID, ctx: "RequestContext"
) -> None:
    invoice = await _get_invoice(session, invoice_id)
    if invoice.status != InvoiceStatus.DRAFT:
        raise ConflictError("Only drafts can be deleted. Void the invoice instead.")
    _record(
        session,
        org,
        ctx,
        "finance.invoice_deleted",
        "finance_invoice",
        invoice.id,
        {"number": invoice.number},
    )
    await session.delete(invoice)
    await session.commit()


async def receivables(session: AsyncSession) -> Receivables:
    rows = (
        await session.execute(
            select(Invoice.currency, Invoice.total_minor, Invoice.due_date).where(
                Invoice.status == InvoiceStatus.SENT
            )
        )
    ).all()
    today = utc_today()
    overdue = [(c, t) for c, t, due in rows if due < today]
    return Receivables(
        outstanding_count=len(rows),
        outstanding=_totals((c, t) for c, t, _ in rows),
        overdue_count=len(overdue),
        overdue=_totals(overdue),
    )
