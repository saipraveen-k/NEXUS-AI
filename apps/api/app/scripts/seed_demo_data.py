"""Seed the Nexus Demo Enterprises organization with interconnected fictional data.

Run from apps/api:

    python -m app.scripts.seed_demo_data                   # create or top up the demo org
    python -m app.scripts.seed_demo_data --dry-run         # show what would be created
    python -m app.scripts.seed_demo_data --reset-demo --confirm nexus-demo-enterprises

Safety rules this script keeps:

* Every write goes through the application's own services, in a tenant session confined by
  row-level security to the demo owner and the demo organization. RLS is never disabled.
* It only ever writes to, or resets, an organization that carries the seed marker in its
  settings. An organization with the same slug but no marker is refused.
* It is idempotent: each record is looked up by a stable key first and skipped if present.
* Nothing leaves the machine: emails use the reserved ``.example`` domain, workflows are manual,
  and no agent is run. Team members are pending invitations; no accounts or passwords are made.
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
import uuid
from collections import Counter
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.agents import service as agent_service
from app.agents.templates import TEMPLATES, AgentType
from app.api.deps import OrgContext, Principal, RequestContext
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging, get_logger
from app.db.session import create_engine, create_session_factory, system_session, tenant_session
from app.models.agent import Agent, AgentVersion
from app.models.crm import (
    Contact,
    ContactStage,
    Deal,
    DealStage,
    Interaction,
    InteractionKind,
    Referral,
    ReferralDirection,
    ReferralStatus,
)
from app.models.finance import Budget, EntryKind, Invoice, Transaction
from app.models.invitation import Invitation
from app.models.knowledge import KnowledgeDocument
from app.models.marketing import Campaign, CampaignStatus, Channel, Content, ContentStatus
from app.models.organization import MembershipRole, Organization
from app.models.user import User
from app.models.workflow import Workflow
from app.schemas.agents import AgentConfig, AgentLimits
from app.schemas.crm import ContactCreate, DealCreate, DealUpdate, InteractionCreate, ReferralCreate
from app.schemas.finance import (
    BudgetSet,
    InvoiceCreate,
    InvoiceLineIn,
    InvoicePayment,
    TransactionCreate,
)
from app.schemas.marketing import (
    CampaignCreate,
    ContentCreate,
    PublishRecord,
    ResultCreate,
    ReviewDecision,
)
from app.schemas.organizations import OrganizationCreate
from app.schemas.workflows import WorkflowCreate, WorkflowStep
from app.scripts import demo_data as data
from app.scripts.demo_documents import DOCUMENTS
from app.services import crm, finance, knowledge, marketing, organizations, team, workflows

logger = get_logger("nexus.seed_demo")

SUPERVISOR_TIMEOUT_SECONDS = 600

CTX = RequestContext(ip_address=None, user_agent="nexus-demo-seeder", request_id="seed-demo-data")


class SeedRefusedError(Exception):
    """The target is not a seeded demo organization, or a safety check failed."""


def _need[T](value: T | None, what: str) -> T:
    if value is None:
        raise SeedRefusedError(f"Missing {what}; rerun without --dry-run to create it first.")
    return value


@dataclass
class Report:
    dry_run: bool
    created: Counter[str] = field(default_factory=Counter)
    existing: Counter[str] = field(default_factory=Counter)
    notes: list[str] = field(default_factory=list)

    def add(self, kind: str, *, created: bool) -> None:
        (self.created if created else self.existing)[kind] += 1


def _months_ago(today: date, months: int, day: int) -> date:
    """The given day of the month ``months`` before today, never after today."""
    year, month = today.year, today.month - months
    while month <= 0:
        month += 12
        year -= 1
    first = date(year, month, 1)
    last = (first.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    return min(first.replace(day=min(day, last.day)), today)


class Seeder:
    def __init__(
        self,
        factory: async_sessionmaker[AsyncSession],
        settings: Settings,
        *,
        owner: User,
        organization_id: uuid.UUID | None,
        dry_run: bool,
    ) -> None:
        self.factory = factory
        self.settings = settings
        self.owner = owner
        self.org_id = organization_id
        self.report = Report(dry_run=dry_run)
        self.today = finance.latest_calendar_date()
        self.now = datetime.now(UTC)
        self.contact_ids: dict[str, uuid.UUID] = {}

    # --- plumbing ----------------------------------------------------------------------------

    @property
    def org(self) -> OrgContext:
        principal = Principal(
            user_id=self.owner.id,
            session_id=uuid.UUID(int=0),
            email=self.owner.email,
            email_verified=True,
        )
        return OrgContext(
            principal=principal,
            organization_id=_need(self.org_id, "organization"),
            role=MembershipRole.OWNER,
        )

    def session(self) -> Any:
        return tenant_session(self.factory, user_id=self.owner.id, organization_id=self.org_id)

    async def _ensure(
        self,
        kind: str,
        session: AsyncSession,
        exists: Any,
        create: Callable[[], Awaitable[Any]],
    ) -> tuple[Any, bool]:
        """(id, created): the existing row's id, or a new row (none on a dry run)."""
        found = await session.scalar(exists)
        if found is not None:
            self.report.add(kind, created=False)
            return found, False
        self.report.add(kind, created=True)
        if self.report.dry_run:
            return None, True
        return await create(), True

    def _at(self, days_ago: int, hour: int = 10) -> datetime:
        moment = datetime.combine(self.today - timedelta(days=days_ago), time(hour, 0), UTC)
        return min(moment, self.now - timedelta(minutes=1))

    # --- organization ------------------------------------------------------------------------

    async def ensure_organization(self) -> None:
        if self.org_id is None:
            async with tenant_session(self.factory, user_id=self.owner.id) as session:
                if self.report.dry_run:
                    self.report.add("organization", created=True)
                    self.report.notes.append(
                        "The demo organization doesn't exist yet; a real run creates it first. "
                        "Counts below assume an empty organization."
                    )
                    return
                created = await organizations.create_organization(
                    session,
                    user_id=self.owner.id,
                    data=OrganizationCreate(name=data.ORG_NAME, slug=data.ORG_SLUG),
                    ctx=CTX,
                )
                self.org_id = created.id
            self.report.add("organization", created=True)
        else:
            self.report.add("organization", created=False)
        async with self.session() as session:
            org = await session.get(Organization, self.org_id)
            if org is None:
                raise SeedRefusedError("The demo owner can't see the demo organization.")
            seed = dict(org.settings.get("demo_seed") or {})
            if not seed:
                if self.report.dry_run:
                    return
                seed = {"marker": data.SEED_MARKER, **data.PROFILE}
                org.settings = {**org.settings, "demo_seed": seed}
                await session.commit()
            elif seed.get("marker") != data.SEED_MARKER:
                raise SeedRefusedError("The organization's seed marker doesn't match; refusing.")

    # --- CRM ---------------------------------------------------------------------------------

    async def seed_crm(self) -> None:
        async with self.session() as session:
            for c in data.CONTACTS:
                follow_up = (
                    self.today + timedelta(days=c.follow_up_in_days)
                    if c.follow_up_in_days is not None
                    else None
                )

                async def create(
                    c: data.DemoContact = c, follow_up: date | None = follow_up
                ) -> Any:
                    out = await crm.create_contact(
                        session,
                        org=self.org,
                        data=ContactCreate(
                            full_name=c.full_name,
                            email=c.email,
                            company=c.company,
                            job_title=c.job_title,
                            stage=ContactStage(c.stage),
                            source=c.source,
                            notes=c.notes,
                            next_follow_up_on=follow_up,
                            owner_id=self.owner.id,
                        ),
                        ctx=CTX,
                    )
                    # Stable marker so the record is recognisable as demo data.
                    row = await session.get(Contact, out.id)
                    row = _need(row, "contact row")
                    row.external_source, row.external_id = data.EXTERNAL_SOURCE, c.key
                    await session.commit()
                    return out.id

                contact_id, created = await self._ensure(
                    "contacts",
                    session,
                    select(Contact.id).where(Contact.email == c.email),
                    create,
                )
                if contact_id is not None:
                    self.contact_ids[c.key] = contact_id
                if c.follow_up_in_days is not None:
                    self.report.add("follow-ups (on contacts)", created=created)

            for d in data.DEALS:
                cid = self.contact_ids.get(d.contact)

                async def create_deal(d: data.DemoDeal = d, cid: uuid.UUID | None = cid) -> Any:
                    cid = _need(cid, "contact")
                    stage = DealStage(d.stage)
                    out = await crm.create_deal(
                        session,
                        org=self.org,
                        data=DealCreate(
                            contact_id=cid,
                            title=d.title,
                            stage=stage,
                            amount_minor=data.rupees(d.amount),
                            currency="INR",
                            expected_close_on=(
                                self.today + timedelta(days=d.close_in_days)
                                if d.close_in_days
                                else None
                            ),
                            owner_id=self.owner.id,
                        ),
                        ctx=CTX,
                    )
                    if stage == DealStage.LOST:
                        await crm.update_deal(
                            session,
                            org=self.org,
                            deal_id=out.id,
                            data=DealUpdate(lost_reason="Chose another provider on price."),
                            ctx=CTX,
                        )
                    return out.id

                await self._ensure(
                    "deals", session, select(Deal.id).where(Deal.title == d.title), create_deal
                )

            for key, kind, days_ago, summary in data.INTERACTIONS:
                cid = self.contact_ids.get(key)

                async def create_interaction(
                    cid: uuid.UUID | None = cid,
                    kind: str = kind,
                    days: int = days_ago,
                    summary: str = summary,
                ) -> Any:
                    cid = _need(cid, "contact")
                    out = await crm.log_interaction(
                        session,
                        org=self.org,
                        contact_id=cid,
                        data=InteractionCreate(
                            kind=InteractionKind(kind), occurred_at=self._at(days), summary=summary
                        ),
                        ctx=CTX,
                    )
                    return out.id

                await self._ensure(
                    "interactions",
                    session,
                    select(Interaction.id).where(
                        Interaction.contact_id == cid, Interaction.summary == summary
                    ),
                    create_interaction,
                )

            for (
                direction,
                partner,
                referred,
                status,
                amount,
                days_ago,
                chapter,
                notes,
            ) in data.REFERRALS:
                pid, rid = self.contact_ids.get(partner), self.contact_ids.get(referred)
                referred_on = self.today - timedelta(days=days_ago)

                async def create_referral(
                    direction: str = direction,
                    pid: uuid.UUID | None = pid,
                    rid: uuid.UUID | None = rid,
                    status: str = status,
                    amount: float | None = amount,
                    referred_on: date = referred_on,
                    chapter: str | None = chapter,
                    notes: str = notes,
                ) -> Any:
                    pid, rid = _need(pid, "partner"), _need(rid, "referred contact")
                    out = await crm.create_referral(
                        session,
                        org=self.org,
                        data=ReferralCreate(
                            direction=ReferralDirection(direction),
                            partner_contact_id=pid,
                            referred_contact_id=rid,
                            chapter=chapter,
                            status=ReferralStatus(status),
                            amount_minor=data.rupees(amount) if amount else None,
                            referred_on=referred_on,
                            notes=notes,
                        ),
                        ctx=CTX,
                    )
                    return out.id

                await self._ensure(
                    "referrals",
                    session,
                    select(Referral.id).where(
                        Referral.partner_contact_id == pid,
                        Referral.referred_contact_id == rid,
                        Referral.referred_on == referred_on,
                    ),
                    create_referral,
                )

    # --- finance -----------------------------------------------------------------------------

    async def seed_finance(self) -> None:
        async with self.session() as session:
            for t in data.TRANSACTIONS:
                occurred_on = _months_ago(self.today, t.months_ago, t.day)

                async def create_tx(
                    t: data.DemoTransaction = t, occurred_on: date = occurred_on
                ) -> Any:
                    out = await finance.create_transaction(
                        session,
                        org=self.org,
                        data=TransactionCreate(
                            kind=EntryKind(t.kind),
                            occurred_on=occurred_on,
                            description=t.description,
                            category=t.category,
                            counterparty=t.counterparty,
                            amount_minor=data.rupees(t.amount),
                            currency="INR",
                        ),
                        ctx=CTX,
                    )
                    return out.id

                await self._ensure(
                    "transactions",
                    session,
                    select(Transaction.id).where(
                        Transaction.occurred_on == occurred_on,
                        Transaction.description == t.description,
                        Transaction.invoice_id.is_(None),
                    ),
                    create_tx,
                )

            for months in range(6):
                month = _months_ago(self.today, months, 1)
                for category, amount in data.BUDGET_CATEGORIES.items():

                    async def create_budget(
                        category: str = category, amount: float = amount, month: date = month
                    ) -> Any:
                        out = await finance.set_budget(
                            session,
                            org=self.org,
                            data=BudgetSet(
                                category=category,
                                month=month,
                                amount_minor=data.rupees(amount),
                                currency="INR",
                            ),
                            ctx=CTX,
                        )
                        return out

                    await self._ensure(
                        "budgets",
                        session,
                        select(Budget.id).where(Budget.category == category, Budget.month == month),
                        create_budget,
                    )

            for inv in data.INVOICES:
                cid = self.contact_ids.get(inv.contact)
                issue = self.today - timedelta(days=inv.issued_days_ago)

                async def create_invoice(
                    inv: data.DemoInvoice = inv, cid: uuid.UUID | None = cid, issue: date = issue
                ) -> Any:
                    cid = _need(cid, "contact")
                    out = await finance.create_invoice(
                        session,
                        org=self.org,
                        data=InvoiceCreate(
                            number=inv.number,
                            contact_id=cid,
                            issue_date=issue,
                            due_date=issue + timedelta(days=inv.due_in_days_after_issue),
                            currency="INR",
                            lines=[
                                InvoiceLineIn(
                                    description=text,
                                    quantity=qty,
                                    unit_amount_minor=data.rupees(unit),
                                )
                                for text, qty, unit in inv.lines
                            ],
                            tax_rate_bps=inv.tax_rate_bps,
                            notes=inv.notes,
                        ),
                        ctx=CTX,
                    )
                    if inv.status in ("sent", "paid"):
                        await finance.mark_sent(session, org=self.org, invoice_id=out.id, ctx=CTX)
                    if inv.status == "paid":
                        paid_days_ago = _need(inv.paid_days_ago, "payment date")
                        # Recording the payment creates the matching income transaction, so
                        # revenue always agrees with the ledger.
                        await finance.mark_paid(
                            session,
                            org=self.org,
                            invoice_id=out.id,
                            data=InvoicePayment(
                                paid_on=self.today - timedelta(days=paid_days_ago),
                                category="Consulting",
                            ),
                            ctx=CTX,
                        )
                    return out.id

                await self._ensure(
                    "invoices",
                    session,
                    select(Invoice.id).where(Invoice.number == inv.number),
                    create_invoice,
                )

    # --- marketing ---------------------------------------------------------------------------

    async def seed_marketing(self) -> None:
        campaign_ids: dict[str, uuid.UUID] = {}
        async with self.session() as session:
            for c in data.CAMPAIGNS:
                objective = (
                    f"{c.objective}\n\nCampaign type: {c.kind}.\nTarget audience: {c.audience}."
                )

                async def create_campaign(
                    c: data.DemoCampaign = c, objective: str = objective
                ) -> Any:
                    out = await marketing.create_campaign(
                        session,
                        org=self.org,
                        data=CampaignCreate(
                            name=c.name,
                            objective=objective,
                            status=CampaignStatus(c.status),
                            start_on=self.today - timedelta(days=c.start_days_ago),
                            end_on=self.today + timedelta(days=c.end_in_days),
                            budget_minor=data.rupees(c.budget),
                            currency="INR",
                            owner_id=self.owner.id,
                        ),
                        ctx=CTX,
                    )
                    return out.id

                cid, _ = await self._ensure(
                    "campaigns",
                    session,
                    select(Campaign.id).where(Campaign.name == c.name),
                    create_campaign,
                )
                if cid is not None:
                    campaign_ids[c.key] = cid

            for item in data.CONTENT:
                camp = campaign_ids.get(item.campaign)

                async def create_content(item: data.DemoContent = item, camp: Any = camp) -> Any:
                    return await self._content(session, item, camp)

                _, created = await self._ensure(
                    "content",
                    session,
                    select(Content.id).where(Content.title == item.title),
                    create_content,
                )
                if item.result is not None:
                    self.report.add("performance results", created=created)

    async def _content(
        self, session: AsyncSession, item: data.DemoContent, campaign_id: uuid.UUID | None
    ) -> uuid.UUID:
        initial = ContentStatus.IDEA if item.status == "idea" else ContentStatus.DRAFT
        out = await marketing.create_content(
            session,
            org=self.org,
            data=ContentCreate(
                campaign_id=campaign_id,
                channel=Channel(item.channel),
                title=item.title,
                body=item.body,
                status=initial,
            ),
            ctx=CTX,
        )
        if item.status in ("in_review", "approved", "published"):
            out = await marketing.submit_for_review(
                session, org=self.org, content_id=out.id, ctx=CTX
            )
        if item.status in ("approved", "published"):
            out = await marketing.review(
                session,
                org=self.org,
                content_id=out.id,
                decision=ReviewDecision(approve=True, content_hash=out.content_hash),
                ctx=CTX,
            )
        if item.status == "published":
            days_ago = _need(item.published_days_ago, "publish date")
            result = _need(item.result, "result")
            published_at = self._at(days_ago, hour=9)
            await marketing.record_published(
                session,
                org=self.org,
                content_id=out.id,
                data=PublishRecord(published_at=published_at),
                ctx=CTX,
            )
            impressions, clicks, conversions, spend = result
            start = published_at.date()
            await marketing.add_result(
                session,
                org=self.org,
                content_id=out.id,
                data=ResultCreate(
                    period_start=start,
                    period_end=min(start + timedelta(days=6), self.today),
                    impressions=impressions,
                    clicks=clicks,
                    conversions=conversions,
                    spend_minor=data.rupees(spend),
                    currency="INR",
                    source="Fictional sample figures for the demo",
                ),
                ctx=CTX,
            )
        return out.id

    # --- knowledge ---------------------------------------------------------------------------

    async def seed_knowledge(self) -> None:
        async with self.session() as session:
            for doc in DOCUMENTS:

                async def create_doc(doc: data.DemoDocument = doc) -> Any:
                    raw = doc.text.encode("utf-8")
                    out = await knowledge.ingest(
                        session,
                        org=self.org,
                        title=doc.title,
                        content=doc.text,
                        source_type="text",
                        filename=None,
                        content_type="text/plain",
                        size_bytes=len(raw),
                        ctx=CTX,
                    )
                    return out.id

                await self._ensure(
                    "documents",
                    session,
                    select(KnowledgeDocument.id).where(KnowledgeDocument.title == doc.title),
                    create_doc,
                )

    # --- agents, workflows and team ----------------------------------------------------------

    async def seed_agents(self) -> dict[str, uuid.UUID]:
        agent_ids: dict[str, uuid.UUID] = {}
        async with self.session() as session:
            for template in TEMPLATES:

                async def create_agent(t: AgentType = template.type) -> Any:
                    # The template's own tools and permissions, fitted only to the providers
                    # this deployment has (never widened).
                    out = await agent_service.create_from_template(
                        session,
                        organization_id=self.org.organization_id,
                        user_id=self.owner.id,
                        agent_type=t,
                        name=None,
                        ctx=CTX,
                        settings=self.settings,
                    )
                    return out.id

                agent_id, _ = await self._ensure(
                    "agents",
                    session,
                    select(Agent.id).where(Agent.agent_type == template.type),
                    create_agent,
                )
                if agent_id is not None:
                    agent_ids[template.type.value] = agent_id
            supervisor = agent_ids.get(AgentType.SUPERVISOR.value)
            if supervisor is not None:
                await self._extend_supervisor_timeout(session, supervisor)
        return agent_ids

    async def _extend_supervisor_timeout(self, session: AsyncSession, agent_id: uuid.UUID) -> None:
        """Give the Supervisor time to wait for the specialists it delegates to.

        The default 180 s per-run limit is too short for a report that calls four agents in
        turn. Only the time limit changes (a new agent version, as the Studio would make);
        instructions, model and tools are copied unchanged.
        """
        agent = await session.get(Agent, agent_id)
        version = await session.scalar(
            select(AgentVersion).where(
                AgentVersion.agent_id == agent_id,
                AgentVersion.version == _need(agent, "supervisor").current_version,
            )
        )
        current = _need(version, "supervisor version")
        limits = AgentLimits.model_validate(current.limits or {})
        if limits.timeout_seconds >= SUPERVISOR_TIMEOUT_SECONDS:
            self.report.add("agent settings", created=False)
            return
        self.report.add("agent settings", created=True)
        if self.report.dry_run:
            return
        await agent_service.create_version(
            session,
            agent_id=agent_id,
            user_id=self.owner.id,
            config=AgentConfig(
                instructions=current.instructions,
                model_id=current.model_id,
                effort=current.effort,
                temperature=current.temperature,
                tools=list(current.tools),
                limits=limits.model_copy(update={"timeout_seconds": SUPERVISOR_TIMEOUT_SECONDS}),
                routing_mode=current.routing_mode,
            ),
            change_note="Demo: allow time to wait for delegated specialists.",
            ctx=CTX,
        )

    async def seed_workflows(self, agent_ids: dict[str, uuid.UUID]) -> None:
        async with self.session() as session:
            for name, description, steps in data.WORKFLOWS:

                async def create_workflow(
                    name: str = name, description: str = description, steps: Any = steps
                ) -> Any:
                    out = await workflows.create_workflow(
                        session,
                        org=self.org,
                        data=WorkflowCreate(
                            name=name,
                            description=description,
                            steps=[
                                WorkflowStep(
                                    name=step, agent_id=agent_ids[agent], instruction=instruction
                                )
                                for step, agent, instruction in steps
                            ],
                        ),
                        settings=self.settings,
                        ctx=CTX,
                    )
                    return out.id

                await self._ensure(
                    "workflows",
                    session,
                    select(Workflow.id).where(Workflow.name == name),
                    create_workflow,
                )

    async def seed_team(self) -> None:
        async with self.session() as session:
            for email, role in data.INVITATIONS:

                async def invite(email: str = email, role: str = role) -> Any:
                    out = await team.create_invitation(
                        session,
                        org=self.org,
                        email=email,
                        role=MembershipRole(role),
                        web_url=self.settings.public_web_url,
                        ctx=CTX,
                    )
                    return out

                await self._ensure(
                    "team invitations",
                    session,
                    select(Invitation.id).where(
                        Invitation.email == email, Invitation.revoked_at.is_(None)
                    ),
                    invite,
                )

    # --- run ---------------------------------------------------------------------------------

    async def run(self) -> Report:
        await self.ensure_organization()
        if self.org_id is None:  # dry run against a demo org that doesn't exist yet
            self._plan_empty()
            return self.report
        await self.seed_crm()
        await self.seed_finance()
        await self.seed_marketing()
        await self.seed_knowledge()
        agent_ids = await self.seed_agents()
        await self.seed_workflows(agent_ids)
        await self.seed_team()
        return self.report

    def _plan_empty(self) -> None:
        r = self.report.created
        r["contacts"] = len(data.CONTACTS)
        r["follow-ups (on contacts)"] = sum(c.follow_up_in_days is not None for c in data.CONTACTS)
        r["deals"] = len(data.DEALS)
        r["interactions"] = len(data.INTERACTIONS)
        r["referrals"] = len(data.REFERRALS)
        r["transactions"] = len(data.TRANSACTIONS)
        r["budgets"] = 6 * len(data.BUDGET_CATEGORIES)
        r["invoices"] = len(data.INVOICES)
        r["campaigns"] = len(data.CAMPAIGNS)
        r["content"] = len(data.CONTENT)
        r["performance results"] = sum(c.result is not None for c in data.CONTENT)
        r["documents"] = len(DOCUMENTS)
        r["agents"] = len(TEMPLATES)
        r["workflows"] = len(data.WORKFLOWS)
        r["team invitations"] = len(data.INVITATIONS)
        r["agent settings"] = 1


# --- entry points ----------------------------------------------------------------------------


async def _find_owner(factory: async_sessionmaker[AsyncSession], email: str) -> User:
    # Operator CLI: a system session is used only to look up the owner and the demo org.
    async with system_session(factory) as session:
        user = await session.scalar(select(User).where(func.lower(User.email) == email.lower()))
    if user is None or not user.is_active:
        raise SeedRefusedError(f"No active user with the email {email}. Sign up first, then rerun.")
    return user


async def _find_demo_org(
    factory: async_sessionmaker[AsyncSession], organization_id: uuid.UUID | None
) -> uuid.UUID | None:
    async with system_session(factory) as session:
        query = select(Organization)
        query = (
            query.where(Organization.id == organization_id)
            if organization_id
            else query.where(Organization.slug == data.ORG_SLUG)
        )
        org = await session.scalar(query)
    if org is None:
        if organization_id:
            raise SeedRefusedError("No organization with that id.")
        return None
    seed = (org.settings or {}).get("demo_seed") or {}
    if seed.get("marker") != data.SEED_MARKER:
        raise SeedRefusedError(
            f"Organization {org.slug} is not a seeded demo organization (no seed marker). "
            "Refusing to modify it."
        )
    return org.id


async def reset_demo(
    factory: async_sessionmaker[AsyncSession], owner: User, organization_id: uuid.UUID
) -> None:
    """Delete the demo organization and everything in it (cascades). Owner-only under RLS."""
    async with tenant_session(factory, user_id=owner.id, organization_id=organization_id) as s:
        org = await s.get(Organization, organization_id)
        if org is None or (org.settings.get("demo_seed") or {}).get("marker") != data.SEED_MARKER:
            raise SeedRefusedError("Not a seeded demo organization; nothing was deleted.")
        await s.delete(org)
        await s.commit()


def _print(report: Report, org_id: uuid.UUID | None) -> None:
    verb = "Would create" if report.dry_run else "Created"
    print(f"\nNexus Demo Enterprises ({org_id or 'not created yet'})")
    print(f"{'Record':<22}{verb:>14}{'Already there':>16}")
    for kind in sorted(set(report.created) | set(report.existing)):
        print(f"{kind:<22}{report.created[kind]:>14}{report.existing[kind]:>16}")
    for note in report.notes:
        print(f"\nNote: {note}")


async def main_async(args: argparse.Namespace) -> int:
    settings = get_settings()
    engine = create_engine(settings.database_url)
    factory = create_session_factory(engine)
    try:
        owner_email = args.owner_email or os.environ.get("DEV_DEMO_EMAIL") or ""
        if not owner_email:
            raise SeedRefusedError("Pass --owner-email or set DEV_DEMO_EMAIL.")
        owner = await _find_owner(factory, owner_email)
        org_id = await _find_demo_org(
            factory, uuid.UUID(args.organization_id) if args.organization_id else None
        )
        if args.reset_demo:
            if org_id is None:
                print("There is no demo organization to reset.")
                return 0
            if args.confirm != data.ORG_SLUG:
                raise SeedRefusedError(
                    f"Reset deletes the whole demo organization. Add --confirm {data.ORG_SLUG}."
                )
            if args.dry_run:
                print(f"Dry run: would delete demo organization {org_id} and all its records.")
                return 0
            await reset_demo(factory, owner, org_id)
            logger.info("seed_demo.reset", organization_id=str(org_id))
            print(f"Deleted demo organization {org_id} and all its records.")
            return 0
        seeder = Seeder(
            factory, settings, owner=owner, organization_id=org_id, dry_run=args.dry_run
        )
        report = await seeder.run()
        logger.info(
            "seed_demo.finished",
            organization_id=str(seeder.org_id),
            dry_run=args.dry_run,
            created=dict(report.created),
        )
        _print(report, seeder.org_id)
        return 0
    except SeedRefusedError as exc:
        print(f"Refused: {exc}", file=sys.stderr)
        return 2
    finally:
        await engine.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.scripts.seed_demo_data")
    parser.add_argument(
        "--dry-run", action="store_true", help="Show what would change; write nothing."
    )
    parser.add_argument(
        "--owner-email", help="Existing user who owns the demo org (default: DEV_DEMO_EMAIL)."
    )
    parser.add_argument("--organization-id", help="Target a specific seeded demo organization.")
    parser.add_argument("--reset-demo", action="store_true", help="Delete the demo organization.")
    parser.add_argument("--confirm", help=f"Required with --reset-demo: type {data.ORG_SLUG}.")
    args = parser.parse_args(argv)
    settings = get_settings()
    configure_logging(settings.log_level, json_output=settings.log_json)
    # Selector loop: psycopg async cannot run on Windows' Proactor loop.
    return asyncio.run(main_async(args), loop_factory=asyncio.SelectorEventLoop)


if __name__ == "__main__":
    sys.exit(main())
