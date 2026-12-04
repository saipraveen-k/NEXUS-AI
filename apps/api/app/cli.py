"""Operator commands. Run from apps/api: ``python -m app.cli <command>``.

Commands:
  rotate-credentials   Re-encrypt every stored credential (integration tokens, webhook signing
                       secrets) with the current CREDENTIALS_ENCRYPTION_KEY. Run it after moving
                       the old key to CREDENTIALS_ENCRYPTION_KEYS_OLD; once it reports no
                       failures, the old key can be removed.
"""

import argparse
import asyncio
import sys
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core import crypto
from app.core.config import get_settings
from app.core.logging import configure_logging, get_logger
from app.db.session import create_engine, create_session_factory, system_session
from app.models.governance import WebhookEndpoint
from app.models.integration import IntegrationConnection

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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli", description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("rotate-credentials", help="Re-encrypt stored credentials with the current key")
    args = parser.parse_args(argv)
    configure_logging(get_settings().log_level, json_output=get_settings().log_json)
    if args.command == "rotate-credentials":
        # Selector loop: psycopg async cannot run on Windows' Proactor loop.
        return asyncio.run(_run_rotation(), loop_factory=asyncio.SelectorEventLoop)
    return 2  # pragma: no cover - argparse rejects unknown commands


if __name__ == "__main__":
    sys.exit(main())
