"""Imports from HubSpot (CRM) and QuickBooks Online (Finance ledger).

Rules, so imported data is never invented or silently changed:
* Records are matched by the source system's id (``external_source`` / ``external_id``); a
  re-import never creates a duplicate.
* Import adds new records and fills fields that are empty in NEXUS. It never overwrites a
  value already in NEXUS; differences are counted and reported instead.
* Money is parsed exactly into integer minor units of the record's own currency. A deal with
  an amount but no known currency is imported without an amount (and counted).
* The Finance ledger stays append-only: a QuickBooks transaction is imported once; if it later
  changes in QuickBooks, or was voided in NEXUS, it is reported, not re-added.
* Each run is one database transaction: it either imports everything it reports or nothing.
  The finished run is recorded in ``integration_syncs`` and the audit log.
"""

import json
import re
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING, Any

import httpx2
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.core.money import CURRENCY_PATTERN, parse_decimal
from app.integrations import oauth
from app.models.crm import Contact, ContactStage, Deal, DealStage
from app.models.finance import EntryKind, Transaction
from app.models.integration import IntegrationConnection, IntegrationSync
from app.models.user import User
from app.services import audit
from app.services.finance import latest_calendar_date
from app.services.integrations import access_token

if TYPE_CHECKING:
    from app.api.deps import OrgContext, RequestContext

MAX_RECORDS = 2_000  # per object type per run; more is reported as truncated
MAX_QUICKBOOKS_DAYS = 366
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ProviderImportError(AppError):
    status_code = 502
    code = "import_failed"


class InvalidImportError(AppError):
    status_code = 422
    code = "invalid_input"


def _clip(value: Any, limit: int) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    return text[:limit] if text else None


async def _get(
    http: httpx2.AsyncClient, url: str, token: str, what: str, params: dict[str, Any] | None = None
) -> dict[str, Any]:
    try:
        response = await http.get(
            url,
            params=params,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        )
    except httpx2.TimeoutException as exc:
        raise ProviderImportError(f"{what} did not respond in time.") from exc
    except httpx2.HTTPError as exc:
        raise ProviderImportError(f"Could not reach {what}.") from exc
    if response.status_code in (401, 403):
        raise ProviderImportError(
            f"{what} refused the request. An admin may need to reconnect it with every "
            "requested permission."
        )
    if response.status_code != 200:
        raise ProviderImportError(f"{what} answered HTTP {response.status_code}.")
    try:
        # Decimals, not floats: amounts must stay exact.
        body: dict[str, Any] = json.loads(response.text, parse_float=Decimal)
    except ValueError as exc:
        raise ProviderImportError(f"{what} sent an unreadable response.") from exc
    return body


async def _record_run(
    session: AsyncSession,
    *,
    provider: str,
    org: "OrgContext",
    ctx: "RequestContext",
    started_at: datetime,
    params: dict[str, Any],
    stats: dict[str, Any],
    error: str | None,
) -> IntegrationSync:
    run = IntegrationSync(
        organization_id=org.organization_id,
        provider=provider,
        status="failed" if error else "succeeded",
        params=params,
        stats=stats,
        error=error[:500] if error else None,
        started_by_id=org.principal.user_id,
        started_at=started_at,
    )
    session.add(run)
    await session.flush()
    audit.record(
        session,
        action="integration.import_failed" if error else "integration.imported",
        ctx=ctx,
        actor_user_id=org.principal.user_id,
        organization_id=org.organization_id,
        resource_type="integration_sync",
        resource_id=run.id,
        details={"provider": provider, "params": params, "stats": stats, "error": error},
    )
    await session.commit()
    await session.refresh(run)
    return run


async def _run(
    session: AsyncSession,
    *,
    provider: str,
    org: "OrgContext",
    ctx: "RequestContext",
    params: dict[str, Any],
    work: Any,
) -> IntegrationSync:
    started_at = datetime.now(UTC)
    try:
        stats: dict[str, Any] = await work()
    except AppError as exc:
        await session.rollback()
        return await _record_run(
            session,
            provider=provider,
            org=org,
            ctx=ctx,
            started_at=started_at,
            params=params,
            stats={},
            error=exc.message,
        )
    return await _record_run(
        session,
        provider=provider,
        org=org,
        ctx=ctx,
        started_at=started_at,
        params=params,
        stats=stats,
        error=None,
    )


# --- HubSpot ------------------------------------------------------------------------

LIFECYCLE_STAGE = {
    "subscriber": ContactStage.LEAD,
    "lead": ContactStage.LEAD,
    "marketingqualifiedlead": ContactStage.PROSPECT,
    "salesqualifiedlead": ContactStage.PROSPECT,
    "opportunity": ContactStage.PROSPECT,
    "customer": ContactStage.CUSTOMER,
    "evangelist": ContactStage.CUSTOMER,
}
DEAL_STAGE = {
    "appointmentscheduled": DealStage.NEW,
    "qualifiedtobuy": DealStage.QUALIFIED,
    "presentationscheduled": DealStage.PROPOSAL,
    "decisionmakerboughtin": DealStage.NEGOTIATION,
    "contractsent": DealStage.NEGOTIATION,
    "closedwon": DealStage.WON,
    "closedlost": DealStage.LOST,
}
CONTACT_PROPS = "firstname,lastname,email,phone,company,jobtitle,lifecyclestage"
DEAL_PROPS = "dealname,amount,deal_currency_code,dealstage,closedate,hs_is_closed,hs_is_closed_won"


async def _hubspot_pages(
    http: httpx2.AsyncClient, token: str, path: str, params: dict[str, Any], stats: dict[str, Any]
) -> AsyncIterator[dict[str, Any]]:
    after: str | None = None
    seen = 0
    while True:
        query = {**params, "limit": 100}
        if after:
            query["after"] = after
        body = await _get(http, f"{oauth.HUBSPOT_API}{path}", token, "HubSpot", query)
        for item in body.get("results", []):
            if seen >= MAX_RECORDS:
                stats["truncated"] = True
                return
            seen += 1
            yield item
        after = ((body.get("paging") or {}).get("next") or {}).get("after")
        if not after:
            return


def _deal_stage(props: dict[str, Any]) -> DealStage:
    stage = DEAL_STAGE.get(str(props.get("dealstage") or ""))
    if stage is not None:
        return stage
    if str(props.get("hs_is_closed_won")) == "true":
        return DealStage.WON
    if str(props.get("hs_is_closed")) == "true":
        return DealStage.LOST
    return DealStage.NEW  # a custom open stage: NEXUS can't know which step it is


def _hubspot_time(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def _amount(raw: Any, currency: str | None) -> int | None:
    if raw in (None, "") or currency is None:
        return None
    try:
        # normalize() drops trailing zeros ("1234.5000" -> "1234.5") so they don't count as
        # extra decimals; format "f" never uses exponent notation.
        text = format(Decimal(str(raw)).normalize(), "f")
    except InvalidOperation:
        return None
    amount = parse_decimal(text, currency)
    return amount if amount is not None and amount >= 0 else None


async def import_hubspot(
    session: AsyncSession,
    *,
    org: "OrgContext",
    settings: Settings,
    ctx: "RequestContext",
    scheduled: bool = False,
) -> IntegrationSync:
    async def work() -> dict[str, Any]:
        token = await access_token(session, settings, provider_key="hubspot")
        stats: dict[str, Any] = {
            "contacts_created": 0,
            "contacts_linked": 0,
            "contacts_filled": 0,
            "contacts_unchanged": 0,
            "contacts_skipped": 0,
            "deals_created": 0,
            "deals_unchanged": 0,
            "deals_differ_in_hubspot": 0,
            "deals_skipped_no_contact": 0,
            "deals_without_currency": 0,
            "truncated": False,
        }
        async with oauth.client(settings) as http:
            company_currency: str | None = None
            try:
                info = await _get(
                    http, f"{oauth.HUBSPOT_API}/account-info/v3/details", token, "HubSpot"
                )
                value = str(info.get("companyCurrency") or "")
                company_currency = value if CURRENCY_PATTERN.match(value) else None
            except ProviderImportError:
                company_currency = None

            hub_to_contact: dict[str, uuid.UUID] = {}
            async for item in _hubspot_pages(
                http, token, "/crm/v3/objects/contacts", {"properties": CONTACT_PROPS}, stats
            ):
                hub_id = str(item.get("id"))
                props = item.get("properties") or {}
                contact_id = await _import_contact(session, org, hub_id, props, stats)
                if contact_id is not None:
                    hub_to_contact[hub_id] = contact_id

            # Contacts imported in earlier runs also count for deal associations.
            rows = (
                await session.execute(
                    select(Contact.external_id, Contact.id).where(
                        Contact.external_source == "hubspot"
                    )
                )
            ).all()
            for external_id, contact_id in rows:
                hub_to_contact.setdefault(str(external_id), contact_id)

            async for item in _hubspot_pages(
                http,
                token,
                "/crm/v3/objects/deals",
                {"properties": DEAL_PROPS, "associations": "contacts"},
                stats,
            ):
                await _import_deal(session, org, item, hub_to_contact, company_currency, stats)
        return stats

    params: dict[str, Any] = {"scheduled": True} if scheduled else {}
    return await _run(session, provider="hubspot", org=org, ctx=ctx, params=params, work=work)


async def _import_contact(
    session: AsyncSession,
    org: "OrgContext",
    hub_id: str,
    props: dict[str, Any],
    stats: dict[str, Any],
) -> uuid.UUID | None:
    email = _clip(props.get("email"), 320)
    email = email.lower() if email and _EMAIL.match(email) else None
    name = " ".join(
        p for p in (_clip(props.get("firstname"), 80), _clip(props.get("lastname"), 80)) if p
    )
    full_name = _clip(name, 160) or email
    if not full_name:
        stats["contacts_skipped"] += 1  # nothing to call the contact by
        return None
    fields = {
        "email": email,
        "phone": _clip(props.get("phone"), 40),
        "company": _clip(props.get("company"), 160),
        "job_title": _clip(props.get("jobtitle"), 120),
    }
    contact = await session.scalar(
        select(Contact).where(Contact.external_source == "hubspot", Contact.external_id == hub_id)
    )
    linked = False
    if contact is None and email:
        contact = await session.scalar(select(Contact).where(Contact.email == email))
        if contact is not None:
            if contact.external_id is not None:
                stats["contacts_skipped"] += 1  # the email already belongs to another record
                return None
            contact.external_source, contact.external_id = "hubspot", hub_id
            linked = True
    if contact is None:
        contact = Contact(
            organization_id=org.organization_id,
            full_name=full_name,
            stage=LIFECYCLE_STAGE.get(str(props.get("lifecyclestage") or ""), ContactStage.LEAD),
            source="hubspot",
            notes="",
            external_source="hubspot",
            external_id=hub_id,
            created_by_id=org.principal.user_id,
            **fields,
        )
        session.add(contact)
        await session.flush()
        stats["contacts_created"] += 1
        return contact.id
    filled = False
    for key, value in fields.items():
        if value is not None and getattr(contact, key) in (None, ""):
            setattr(contact, key, value)
            filled = True
    await session.flush()
    if linked:
        stats["contacts_linked"] += 1
    elif filled:
        stats["contacts_filled"] += 1
    else:
        stats["contacts_unchanged"] += 1
    return contact.id


async def _import_deal(
    session: AsyncSession,
    org: "OrgContext",
    item: dict[str, Any],
    hub_to_contact: dict[str, uuid.UUID],
    company_currency: str | None,
    stats: dict[str, Any],
) -> None:
    hub_id = str(item.get("id"))
    props = item.get("properties") or {}
    stage = _deal_stage(props)
    code = str(props.get("deal_currency_code") or "")
    currency = code if CURRENCY_PATTERN.match(code) else company_currency
    amount = _amount(props.get("amount"), currency)
    if props.get("amount") not in (None, "") and currency is None:
        stats["deals_without_currency"] += 1

    existing = await session.scalar(
        select(Deal).where(Deal.external_source == "hubspot", Deal.external_id == hub_id)
    )
    if existing is not None:
        same = existing.stage == stage and (amount is None or existing.amount_minor == amount)
        stats["deals_unchanged" if same else "deals_differ_in_hubspot"] += 1
        return
    associated = (((item.get("associations") or {}).get("contacts") or {}).get("results")) or []
    contact_id = next(
        (
            hub_to_contact[str(a.get("id"))]
            for a in associated
            if str(a.get("id")) in hub_to_contact
        ),
        None,
    )
    if contact_id is None:
        stats["deals_skipped_no_contact"] += 1  # NEXUS deals always belong to a contact
        return
    close = _hubspot_time(props.get("closedate"))
    session.add(
        Deal(
            organization_id=org.organization_id,
            contact_id=contact_id,
            title=_clip(props.get("dealname"), 160) or f"HubSpot deal {hub_id}",
            stage=stage,
            amount_minor=amount,
            currency=currency or "USD",
            expected_close_on=close.date() if close and not stage.closed else None,
            closed_at=(close or datetime.now(UTC)) if stage.closed else None,
            external_source="hubspot",
            external_id=hub_id,
            created_by_id=org.principal.user_id,
        )
    )
    await session.flush()
    stats["deals_created"] += 1


# --- QuickBooks ---------------------------------------------------------------------

QB_ENTITIES: tuple[tuple[str, EntryKind], ...] = (
    ("Payment", EntryKind.INCOME),
    ("SalesReceipt", EntryKind.INCOME),
    ("Purchase", EntryKind.EXPENSE),
)


def check_quickbooks_period(start: date, end: date) -> None:
    if start > end:
        raise InvalidImportError("The start date must be on or before the end date.")
    if end > latest_calendar_date():
        raise InvalidImportError("The end date cannot be in the future.")
    if (end - start).days >= MAX_QUICKBOOKS_DAYS:
        raise InvalidImportError("Import at most one year at a time.")


def _qb_row(entity: str, txn: dict[str, Any], home: str) -> dict[str, Any] | str:
    """Ledger fields for one QuickBooks transaction, or the reason it is skipped."""
    if entity == "Purchase" and txn.get("Credit") is True:
        return "skipped_refunds"
    currency = str((txn.get("CurrencyRef") or {}).get("value") or home)
    if not CURRENCY_PATTERN.match(currency):
        return "skipped_invalid"
    amount = _amount(txn.get("TotalAmt"), currency)
    if not amount:
        return "skipped_zero"
    try:
        occurred = date.fromisoformat(str(txn.get("TxnDate")))
    except ValueError:
        return "skipped_invalid"
    if entity == "Purchase":
        lines = txn.get("Line") or []
        account = next(
            (
                ((line.get("AccountBasedExpenseLineDetail") or {}).get("AccountRef") or {}).get(
                    "name"
                )
                for line in lines
                if line.get("AccountBasedExpenseLineDetail")
            ),
            None,
        )
        category = _clip(account, 60) or "Uncategorized"
        party = (txn.get("EntityRef") or {}).get("name")
        label = (
            _clip(txn.get("PrivateNote"), 300)
            or f"QuickBooks expense {txn.get('DocNumber') or txn.get('Id')}"
        )
    elif entity == "Payment":
        category = "Customer payments"
        party = (txn.get("CustomerRef") or {}).get("name")
        label = f"QuickBooks payment {txn.get('PaymentRefNum') or txn.get('Id')}"
    else:
        category = "Sales"
        party = (txn.get("CustomerRef") or {}).get("name")
        label = f"QuickBooks sales receipt {txn.get('DocNumber') or txn.get('Id')}"
    return {
        "occurred_on": occurred,
        "amount_minor": amount,
        "currency": currency,
        "category": category,
        "counterparty": _clip(party, 160),
        "description": _clip(label, 300) or "QuickBooks transaction",
    }


def _qb_query(entity: str, start: date, end: date, position: int) -> str:
    """QuickBooks query language, sent to Intuit (not to our database).

    The entity comes from QB_ENTITIES and the other values are typed dates and integers.
    """
    since, until = start.isoformat(), end.isoformat()
    where = f"TxnDate >= '{since}' and TxnDate <= '{until}'"
    return f"select * from {entity} where {where} startposition {position} maxresults 500"  # noqa: S608


async def import_quickbooks(
    session: AsyncSession,
    *,
    org: "OrgContext",
    settings: Settings,
    ctx: "RequestContext",
    start: date,
    end: date,
    scheduled: bool = False,
) -> IntegrationSync:
    check_quickbooks_period(start, end)

    async def work() -> dict[str, Any]:
        realm = await session.scalar(
            select(IntegrationConnection.account_id).where(
                IntegrationConnection.provider == "quickbooks"
            )
        )
        token = await access_token(session, settings, provider_key="quickbooks")
        base = f"{oauth.quickbooks_api(settings)}/v3/company/{realm}"
        stats: dict[str, Any] = {
            "imported": 0,
            "already_imported": 0,
            "changed_in_quickbooks": 0,
            "skipped_refunds": 0,
            "skipped_zero": 0,
            "skipped_invalid": 0,
            "skipped_future": 0,
            "truncated": False,
            "by_type": {},
        }
        today = latest_calendar_date()
        async with oauth.client(settings) as http:
            prefs = await _get(http, f"{base}/preferences", token, "QuickBooks")
            home = str(
                (
                    ((prefs.get("Preferences") or {}).get("CurrencyPrefs") or {}).get(
                        "HomeCurrency"
                    )
                    or {}
                ).get("value")
                or ""
            )
            if not CURRENCY_PATTERN.match(home):
                raise ProviderImportError("QuickBooks did not report the company's home currency.")
            for entity, kind in QB_ENTITIES:
                imported_here = 0
                scanned = 0
                position = 1
                while True:
                    query = _qb_query(entity, start, end, position)
                    body = await _get(
                        http,
                        f"{base}/query",
                        token,
                        "QuickBooks",
                        {"query": query, "minorversion": "75"},
                    )
                    batch = (body.get("QueryResponse") or {}).get(entity) or []
                    for txn in batch:
                        scanned += 1
                        external_id = f"{entity}:{txn.get('Id')}"
                        row = _qb_row(entity, txn, home)
                        if isinstance(row, str):
                            stats[row] += 1
                            continue
                        if row["occurred_on"] > today:
                            stats["skipped_future"] += 1
                            continue
                        existing = await session.scalar(
                            select(Transaction).where(
                                Transaction.source == "quickbooks",
                                Transaction.external_id == external_id,
                            )
                        )
                        if existing is not None:
                            changed = (
                                existing.amount_minor != row["amount_minor"]
                                or existing.occurred_on != row["occurred_on"]
                            )
                            stats["changed_in_quickbooks" if changed else "already_imported"] += 1
                            continue
                        if stats["imported"] >= MAX_RECORDS:
                            stats["truncated"] = True
                            continue
                        session.add(
                            Transaction(
                                organization_id=org.organization_id,
                                kind=kind,
                                source="quickbooks",
                                external_id=external_id,
                                created_by_id=org.principal.user_id,
                                **row,
                            )
                        )
                        stats["imported"] += 1
                        imported_here += 1
                    await session.flush()
                    if len(batch) < 500:
                        break
                    if scanned >= MAX_RECORDS * 5:
                        stats["truncated"] = True
                        break
                    position += 500
                stats["by_type"][entity] = imported_here
        return stats

    params: dict[str, Any] = {"start": start.isoformat(), "end": end.isoformat()}
    if scheduled:
        params["scheduled"] = True
    return await _run(session, provider="quickbooks", org=org, ctx=ctx, params=params, work=work)


# --- history ------------------------------------------------------------------------


async def list_runs(session: AsyncSession, provider: str, limit: int = 20) -> list[dict[str, Any]]:
    rows = (
        await session.execute(
            select(IntegrationSync, User.full_name)
            .outerjoin(User, User.id == IntegrationSync.started_by_id)
            .where(IntegrationSync.provider == provider)
            .order_by(IntegrationSync.finished_at.desc())
            .limit(limit)
        )
    ).all()
    return [run_out(run, name) for run, name in rows]


async def describe(session: AsyncSession, run: IntegrationSync) -> dict[str, Any]:
    name = (
        await session.scalar(select(User.full_name).where(User.id == run.started_by_id))
        if run.started_by_id
        else None
    )
    return run_out(run, name)


def run_out(run: IntegrationSync, started_by: str | None) -> dict[str, Any]:
    return {
        "id": run.id,
        "provider": run.provider,
        "status": run.status,
        "params": run.params,
        "stats": run.stats,
        "error": run.error,
        "started_by": started_by,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "duration_seconds": max(0, int((run.finished_at - run.started_at) / timedelta(seconds=1))),
    }
