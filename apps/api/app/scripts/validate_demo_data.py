"""Check the seeded demo organization through the agents' own read-only tools.

    python -m app.scripts.validate_demo_data

Every check runs in a tenant session (RLS on) as the demo owner, calls only tools whose action
level is read-only, and prints a pass/fail line. No model is called and nothing is written.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from typing import Any

from sqlalchemy import func, select

from app.agents.templates import TEMPLATES
from app.core.config import get_settings
from app.db.session import create_engine, create_session_factory, system_session, tenant_session
from app.models.agent import Agent, AgentVersion
from app.models.finance import Invoice, InvoiceStatus, Transaction
from app.models.marketing import Campaign
from app.models.organization import Organization
from app.models.user import User
from app.scripts import demo_data as data
from app.tools.builtin import TOOLS
from app.tools.registry import ActionLevel, ToolContext

# (tool, input, check on the output) - each check returns a short finding or raises.
CHECKS: list[tuple[str, dict[str, Any]]] = [
    ("workspace.get_organization", {}),
    ("workspace.list_members", {}),
    ("crm.search_contacts", {"query": "Kaveri"}),
    ("crm.pipeline_summary", {}),
    ("crm.referral_summary", {}),
    ("crm.follow_ups", {}),
    ("finance.summary", {}),
    ("finance.budget_status", {}),
    ("finance.list_transactions", {}),
    ("finance.receivables", {}),
    ("marketing.list_campaigns", {}),
    ("marketing.list_content", {}),
    ("marketing.campaign_performance", {"campaign_id": "<social>"}),
    ("knowledge.search", {"query": "refund policy"}),
    ("knowledge.search", {"query": "pricing packages retainer"}),
    ("operations.overview", {}),
    ("operations.recent_failures", {}),
    ("executive.overview", {}),
]


def _brief(out: dict[str, Any]) -> str:
    text = json.dumps(out, default=str)
    return text[:160] + ("..." if len(text) > 160 else "")


async def main_async() -> int:
    settings = get_settings()
    engine = create_engine(settings.database_url)
    factory = create_session_factory(engine)
    failures = 0
    try:
        async with system_session(factory) as s:
            org = await s.scalar(select(Organization).where(Organization.slug == data.ORG_SLUG))
            email = os.environ.get("DEV_DEMO_EMAIL", "")
            owner = await s.scalar(select(User).where(func.lower(User.email) == email.lower()))
        if org is None or owner is None:
            print("Demo organization or owner not found; run seed_demo_data first.")
            return 2
        print(f"Organization {org.name} ({org.id})\n")

        async with tenant_session(factory, user_id=owner.id, organization_id=org.id) as session:
            ctx = ToolContext(
                session=session, organization_id=org.id, user_id=owner.id, settings=settings
            )
            for name, payload in CHECKS:
                spec = TOOLS.get(name)
                if spec is None or spec.handler is None or spec.input_model is None:
                    print(f"FAIL {name}: not a client tool")
                    failures += 1
                    continue
                if spec.level != ActionLevel.READ:
                    print(f"SKIP {name}: not read-only (level {spec.level})")
                    continue
                if payload.get("campaign_id") == "<social>":
                    social = await session.scalar(
                        select(Campaign.id).where(Campaign.name == data.CAMPAIGNS[2].name)
                    )
                    payload = {"campaign_id": str(social)}
                try:
                    out = await spec.handler(ctx, spec.input_model(**payload))
                    if os.environ.get("SHOW") and name in os.environ["SHOW"].split(","):
                        print(json.dumps(out, default=str, indent=1)[:2500])
                    empty = not out or all(v in (None, [], {}, 0, "") for v in out.values())
                    status = "WARN" if empty else "PASS"
                    print(
                        f"{status} {name} {json.dumps(payload) if payload else ''}: {_brief(out)}"
                    )
                except Exception as exc:
                    failures += 1
                    print(f"FAIL {name}: {type(exc).__name__}: {exc}")

            # Finance consistency: every paid invoice has exactly one matching income entry.
            paid = (
                await session.scalars(select(Invoice).where(Invoice.status == InvoiceStatus.PAID))
            ).all()
            for inv in paid:
                linked = await session.scalar(
                    select(func.coalesce(func.sum(Transaction.amount_minor), 0)).where(
                        Transaction.invoice_id == inv.id, Transaction.voided_at.is_(None)
                    )
                )
                ok = linked == inv.total_minor
                failures += 0 if ok else 1
                print(
                    f"{'PASS' if ok else 'FAIL'} invoice {inv.number}: total {inv.total_minor} "
                    f"= ledger {linked}"
                )

            # Agents keep exactly their template's tools (never widened).
            templates = {t.type: set(t.tools) for t in TEMPLATES}
            for agent in (await session.scalars(select(Agent))).all():
                version = await session.scalar(
                    select(AgentVersion).where(
                        AgentVersion.agent_id == agent.id,
                        AgentVersion.version == agent.current_version,
                    )
                )
                tools = set(version.tools or []) if version else set()
                extra = tools - templates.get(agent.agent_type, set())
                ok = not extra
                failures += 0 if ok else 1
                print(
                    f"{'PASS' if ok else 'FAIL'} agent {agent.name}: {len(tools)} tools"
                    + (f", extra {sorted(extra)}" if extra else ", none beyond its template")
                )
    finally:
        await engine.dispose()
    print(f"\n{failures} failure(s)")
    return 1 if failures else 0


def main() -> int:
    return asyncio.run(main_async(), loop_factory=asyncio.SelectorEventLoop)


if __name__ == "__main__":
    sys.exit(main())
