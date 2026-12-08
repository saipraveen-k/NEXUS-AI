"""Operator commands. Run from apps/api: ``python -m app.cli <command>``.

Commands:
  rotate-credentials   Re-encrypt every stored credential (integration tokens, webhook signing
                       secrets) with the current CREDENTIALS_ENCRYPTION_KEY. Run it after moving
                       the old key to CREDENTIALS_ENCRYPTION_KEYS_OLD; once it reports no
                       failures, the old key can be removed.
  set-plan SLUG PLAN   Move an organization to the free, team or business plan (online billing
                       isn't connected, so plan changes are an operator action). Audited.
"""

import argparse
import asyncio
import sys
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.api.deps import RequestContext
from app.core import crypto
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.core.plans import PLAN_LABELS, Plan
from app.db.session import create_engine, create_session_factory, system_session
from app.models.governance import WebhookEndpoint
from app.models.integration import IntegrationConnection
from app.models.organization import Organization
from app.services import audit

logger = get_logger("nexus.cli")


@dataclass(slots=True)
class RotationReport:
    rotated: int = 0
    failed: int = 0


def _rotate(value: str, report: RotationReport) -> str:
    try:
        new = crypto.rotate(value)
    except Exception:  # undecryptable with any configured key: leave the row as it is
        report.failed += 1
        return value
    report.rotated += 1
    return new


async def rotate_credentials(factory: async_sessionmaker[AsyncSession]) -> RotationReport:
    """Re-encrypt all stored credentials with the current key, in one transaction."""
    crypto._get_cipher()  # fail fast if no key is configured
    report = RotationReport()
    async with system_session(factory) as session:
        connections = (await session.scalars(select(IntegrationConnection).with_for_update())).all()
        for connection in connections:
            connection.access_token_encrypted = _rotate(connection.access_token_encrypted, report)
            if connection.refresh_token_encrypted is not None:
                connection.refresh_token_encrypted = _rotate(
                    connection.refresh_token_encrypted, report
                )
        endpoints = (await session.scalars(select(WebhookEndpoint).with_for_update())).all()
        for endpoint in endpoints:
            endpoint.secret_encrypted = _rotate(endpoint.secret_encrypted, report)
        await session.commit()
    logger.info("cli.credentials_rotated", rotated=report.rotated, failed=report.failed)
    return report


async def _run_rotation() -> int:
    settings = get_settings()
    engine = create_engine(settings.database_url)
    try:
        report = await rotate_credentials(create_session_factory(engine))
    finally:
        await engine.dispose()
    print(f"Re-encrypted {report.rotated} credential(s); {report.failed} could not be decrypted.")
    if report.failed:
        print("Keep the old key until the failed ones are reconnected or removed.")
    return 1 if report.failed else 0


CLI_CONTEXT = RequestContext(ip_address=None, user_agent="nexus-cli", request_id=None)


async def set_plan(factory: async_sessionmaker[AsyncSession], slug: str, plan: Plan) -> str | None:
    """Change an organization's plan. Returns the previous plan, or None if no such slug."""
    async with system_session(factory) as session:
        org = await session.scalar(
            select(Organization).where(Organization.slug == slug).with_for_update()
        )
        if org is None:
            return None
        previous = org.plan
        if previous != plan.value:
            org.plan = plan.value
            audit.record(
                session,
                action="organization.plan_changed",
                ctx=CLI_CONTEXT,
                actor_user_id=None,
                organization_id=org.id,
                resource_type="organization",
                resource_id=org.id,
                details={"from": previous, "to": plan.value, "by": "operator"},
            )
            await session.commit()
    logger.info("cli.plan_changed", slug=slug, previous=previous, plan=plan.value)
    return previous


async def _run_set_plan(slug: str, plan: Plan) -> int:
    settings = get_settings()
    engine = create_engine(settings.database_url)
    try:
        previous = await set_plan(create_session_factory(engine), slug, plan)
    finally:
        await engine.dispose()
    if previous is None:
        print(f"No organization with slug {slug!r}.")
        return 1
    print(f"{slug}: {PLAN_LABELS[Plan(previous)]} -> {PLAN_LABELS[plan]}.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("rotate-credentials", help="Re-encrypt stored credentials with the current key")
    plan_parser = sub.add_parser("set-plan", help="Change an organization's plan")
    plan_parser.add_argument("slug")
    plan_parser.add_argument("plan", choices=[p.value for p in Plan])
    args = parser.parse_args(argv)
    configure_logging(get_settings().log_level, json_output=get_settings().log_json)
    if args.command == "rotate-credentials":
        # Selector loop: psycopg async cannot run on Windows' Proactor loop.
        return asyncio.run(_run_rotation(), loop_factory=asyncio.SelectorEventLoop)
    if args.command == "set-plan":
        return asyncio.run(
            _run_set_plan(args.slug, Plan(args.plan)), loop_factory=asyncio.SelectorEventLoop
        )
    return 2  # pragma: no cover - argparse rejects unknown commands


if __name__ == "__main__":
    sys.exit(main())
