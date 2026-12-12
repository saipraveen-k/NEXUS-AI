"""Finance: ledger transactions, CSV import, summaries, budgets and invoices.

Organization: X-Organization-ID. Everyone in the organization reads. Members record
transactions, import CSV files and manage invoices. Admins set budgets, void
transactions and delete draft invoices. Enforced here and by row-level security.

All figures are deterministic sums of recorded entries per currency.
"""

import uuid
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, Response, status

from app.api.deps import OrgContext, OrgContextDep, OrgDbDep, RequestContextDep, require_role
from app.models.finance import EntryKind, InvoiceStatus
from app.models.organization import MembershipRole
from app.schemas.errors import error_responses
from app.schemas.finance import (
    BudgetLine,
    BudgetSet,
    BudgetStatus,
    ExchangeRateCreate,
    ExchangeRateOut,
    FinanceSummary,
    ImportOut,
    ImportPreview,
    InvoiceCreate,
    InvoiceOut,
    InvoicePayment,
    InvoiceUpdate,
    Receivables,
    TransactionCreate,
    TransactionOut,
    TransactionPage,
    VoidRequest,
)
from app.services import finance

router = APIRouter(prefix="/finance", tags=["finance"])

MemberDep = Annotated[OrgContext, Depends(require_role(MembershipRole.MEMBER))]
AdminDep = Annotated[OrgContext, Depends(require_role(MembershipRole.ADMIN))]
READ = error_responses(401, 404, 422)
WRITE = error_responses(401, 403, 404, 409, 422)
CurrencyQuery = Annotated[str, Query(pattern=r"^[A-Z]{3}$")]


# --- transactions ---------------------------------------------------------------


@router.get("/transactions", response_model=TransactionPage, responses=READ)
async def list_transactions(
    _org: OrgContextDep,
    session: OrgDbDep,
    start: date | None = None,
    end: date | None = None,
    kind: EntryKind | None = None,
    category: Annotated[str | None, Query(max_length=60)] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    include_voided: bool = False,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TransactionPage:
    return await finance.list_transactions(
        session,
        start=start,
        end=end,
        kind=kind,
        category=category,
        q=q,
        include_voided=include_voided,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/transactions",
    response_model=TransactionOut,
    status_code=status.HTTP_201_CREATED,
    responses=WRITE,
)
async def create_transaction(
    body: TransactionCreate, org: MemberDep, session: OrgDbDep, ctx: RequestContextDep
) -> TransactionOut:
    return await finance.create_transaction(session, org=org, data=body, ctx=ctx)


@router.post(
    "/transactions/{transaction_id}/void",
    response_model=TransactionOut,
    responses=WRITE,
    summary="Void a transaction (it stays in the ledger, excluded from totals)",
)
async def void_transaction(
    transaction_id: uuid.UUID,
    body: VoidRequest,
    org: AdminDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> TransactionOut:
    return await finance.void_transaction(
        session, org=org, transaction_id=transaction_id, reason=body.reason, ctx=ctx
    )


@router.get("/categories", response_model=list[str], responses=READ)
async def list_categories(_org: OrgContextDep, session: OrgDbDep) -> list[str]:
    return await finance.categories(session)


@router.post(
    "/imports",
    response_model=ImportPreview,
    responses=error_responses(401, 403, 409, 413, 422),
    summary="Import transactions from a CSV file (request body is the file)",
)
async def import_transactions(
    request: Request,
    org: MemberDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
    filename: Annotated[str, Query(min_length=1, max_length=255)],
    default_currency: CurrencyQuery = "INR",
    preview: bool = False,
) -> ImportPreview:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > finance.MAX_IMPORT_BYTES:
        raise finance.ImportTooLargeError("Import files can be at most 1 MB. Split the file.")
    raw = bytearray()
    async for part in request.stream():
        raw.extend(part)
        if len(raw) > finance.MAX_IMPORT_BYTES:
            raise finance.ImportTooLargeError("Import files can be at most 1 MB. Split the file.")
    name = filename.replace("\\", "/").rsplit("/", 1)[-1]
    return await finance.import_csv(
        session,
        org=org,
        raw=bytes(raw),
        filename=name,
        default_currency=default_currency,
        preview=preview,
        ctx=ctx,
    )


@router.get("/imports", response_model=list[ImportOut], responses=READ)
async def list_imports(_org: OrgContextDep, session: OrgDbDep) -> list[ImportOut]:
    return await finance.list_imports(session)


# --- reports --------------------------------------------------------------------


@router.get(
    "/summary",
    response_model=FinanceSummary,
    responses=READ,
    summary="Income, expenses and net per currency, by category and by month",
)
async def read_summary(
    _org: OrgContextDep,
    session: OrgDbDep,
    start: date | None = None,
    end: date | None = None,
    report_currency: Annotated[
        str | None,
        Query(
            pattern=r"^[A-Z]{3}$",
            description="Also convert totals into this currency with recorded exchange rates",
        ),
    ] = None,
) -> FinanceSummary:
    today = finance.utc_today()
    return await finance.summary(
        session,
        start=start or today.replace(day=1),
        end=end or today,
        report_currency=report_currency,
    )


# --- exchange rates -------------------------------------------------------------


@router.get(
    "/exchange-rates",
    response_model=list[ExchangeRateOut],
    responses=READ,
    summary="Exchange rates recorded by this organization, newest first",
)
async def list_exchange_rates(_org: OrgContextDep, session: OrgDbDep) -> list[ExchangeRateOut]:
    return await finance.list_rates(session)


@router.post(
    "/exchange-rates",
    response_model=ExchangeRateOut,
    status_code=status.HTTP_201_CREATED,
    responses=WRITE,
    summary="Record an exchange rate (admins): 1 base = rate quote from a date",
)
async def create_exchange_rate(
    body: ExchangeRateCreate, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> ExchangeRateOut:
    return await finance.create_rate(session, org=org, data=body, ctx=ctx)


@router.delete(
    "/exchange-rates/{rate_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=WRITE,
    summary="Delete a recorded exchange rate (admins)",
)
async def delete_exchange_rate(
    rate_id: uuid.UUID, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> None:
    await finance.delete_rate(session, org=org, rate_id=rate_id, ctx=ctx)


@router.get("/receivables", response_model=Receivables, responses=READ)
async def read_receivables(_org: OrgContextDep, session: OrgDbDep) -> Receivables:
    return await finance.receivables(session)


# --- budgets --------------------------------------------------------------------


@router.get("/budgets", response_model=BudgetStatus, responses=READ)
async def read_budgets(
    _org: OrgContextDep, session: OrgDbDep, month: date | None = None
) -> BudgetStatus:
    return await finance.budget_status(session, month=month or finance.utc_today())


@router.put("/budgets", response_model=BudgetLine, responses=WRITE, summary="Set a monthly budget")
async def set_budget(
    body: BudgetSet, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> BudgetLine:
    return await finance.set_budget(session, org=org, data=body, ctx=ctx)


@router.delete("/budgets/{budget_id}", status_code=status.HTTP_204_NO_CONTENT, responses=WRITE)
async def delete_budget(
    budget_id: uuid.UUID, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> Response:
    await finance.delete_budget(session, org=org, budget_id=budget_id, ctx=ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- invoices -------------------------------------------------------------------


@router.get("/invoices", response_model=list[InvoiceOut], responses=READ)
async def list_invoices(
    _org: OrgContextDep,
    session: OrgDbDep,
    status_filter: Annotated[InvoiceStatus | None, Query(alias="status")] = None,
) -> list[InvoiceOut]:
    return await finance.list_invoices(session, status=status_filter)


@router.post(
    "/invoices", response_model=InvoiceOut, status_code=status.HTTP_201_CREATED, responses=WRITE
)
async def create_invoice(
    body: InvoiceCreate, org: MemberDep, session: OrgDbDep, ctx: RequestContextDep
) -> InvoiceOut:
    return await finance.create_invoice(session, org=org, data=body, ctx=ctx)


@router.get("/invoices/{invoice_id}", response_model=InvoiceOut, responses=READ)
async def read_invoice(invoice_id: uuid.UUID, _org: OrgContextDep, session: OrgDbDep) -> InvoiceOut:
    return await finance.get_invoice(session, invoice_id)


@router.patch("/invoices/{invoice_id}", response_model=InvoiceOut, responses=WRITE)
async def update_invoice(
    invoice_id: uuid.UUID,
    body: InvoiceUpdate,
    org: MemberDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> InvoiceOut:
    return await finance.update_invoice(session, org=org, invoice_id=invoice_id, data=body, ctx=ctx)


@router.post(
    "/invoices/{invoice_id}/sent",
    response_model=InvoiceOut,
    responses=WRITE,
    summary="Record that you sent the invoice (NEXUS does not send it)",
)
async def mark_invoice_sent(
    invoice_id: uuid.UUID, org: MemberDep, session: OrgDbDep, ctx: RequestContextDep
) -> InvoiceOut:
    return await finance.mark_sent(session, org=org, invoice_id=invoice_id, ctx=ctx)


@router.post(
    "/invoices/{invoice_id}/payment",
    response_model=InvoiceOut,
    responses=WRITE,
    summary="Record full payment; adds an income transaction for the exact total",
)
async def record_invoice_payment(
    invoice_id: uuid.UUID,
    body: InvoicePayment,
    org: MemberDep,
    session: OrgDbDep,
    ctx: RequestContextDep,
) -> InvoiceOut:
    return await finance.mark_paid(session, org=org, invoice_id=invoice_id, data=body, ctx=ctx)


@router.post("/invoices/{invoice_id}/void", response_model=InvoiceOut, responses=WRITE)
async def void_invoice(
    invoice_id: uuid.UUID, org: MemberDep, session: OrgDbDep, ctx: RequestContextDep
) -> InvoiceOut:
    return await finance.void_invoice(session, org=org, invoice_id=invoice_id, ctx=ctx)


@router.delete("/invoices/{invoice_id}", status_code=status.HTTP_204_NO_CONTENT, responses=WRITE)
async def delete_invoice(
    invoice_id: uuid.UUID, org: AdminDep, session: OrgDbDep, ctx: RequestContextDep
) -> Response:
    await finance.delete_invoice(session, org=org, invoice_id=invoice_id, ctx=ctx)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
