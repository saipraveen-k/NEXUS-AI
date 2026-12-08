"""Scheduled HubSpot and QuickBooks imports: run by the worker as the admin who set them."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

from app.core.config import Settings
from app.db.session import create_engine, create_session_factory
from app.services.sync_schedules import run_due_syncs
from tests.integration.helpers import add_member, register
from tests.integration.test_imports import (  # noqa: F401 - fixtures
    CREDS,
    INTEGRATIONS,
    QB_API,
    FakeCrmBooks,
    _connect,
    acme,
    fake,
)

pytestmark = pytest.mark.integration


def _run_worker(settings: Settings) -> dict[str, int]:
    async def go() -> dict[str, int]:
        engine = create_engine(settings.database_url)
        try:
            return await run_due_syncs(
                create_session_factory(engine), settings.model_copy(update=CREDS)
            )
        finally:
            await engine.dispose()

    return asyncio.run(go(), loop_factory=asyncio.SelectorEventLoop)


def _make_due(db: Any) -> None:
    db.execute("UPDATE integration_sync_schedules SET next_run_at = now() - interval '1 minute'")


def test_scheduled_hubspot_import_runs_once_when_due(
    acme: dict[str, Any],  # noqa: F811
    fake: FakeCrmBooks,  # noqa: F811
    db: Any,
    api_settings: Settings,
) -> None:
    api = acme["api"]
    _connect(api, "hubspot")
    assert api.get(f"{INTEGRATIONS}/hubspot/schedule").json() is None

    saved = api.put(f"{INTEGRATIONS}/hubspot/schedule", json={"interval_hours": 24})
    assert saved.status_code == 200, saved.text
    body = saved.json()
    assert body["run_as"] == "Ada Admin"
    next_run = datetime.fromisoformat(body["next_run_at"])
    assert timedelta(hours=23) < next_run - datetime.now(UTC) <= timedelta(hours=24)

    assert _run_worker(api_settings) == {}  # not due yet
    _make_due(db)
    assert _run_worker(api_settings) == {"succeeded": 1}
    assert _run_worker(api_settings) == {}  # the next run moved a day ahead

    runs = api.get(f"{INTEGRATIONS}/hubspot/syncs").json()
    assert len(runs) == 1
    assert runs[0]["params"] == {"scheduled": True}
    assert runs[0]["started_by"] == "Ada Admin"
    assert db.execute("SELECT count(*) FROM contacts").fetchone()[0] > 0
    schedule = api.get(f"{INTEGRATIONS}/hubspot/schedule").json()
    assert schedule["last_run_at"] is not None
    assert schedule["last_error"] is None
    actions = {r[0] for r in db.execute("SELECT action FROM audit_logs")}
    assert {"integration.sync_scheduled", "integration.imported"} <= actions


def test_scheduled_quickbooks_import_uses_the_lookback(
    acme: dict[str, Any],  # noqa: F811
    fake: FakeCrmBooks,  # noqa: F811
    db: Any,
    api_settings: Settings,
) -> None:
    api = acme["api"]
    _connect(api, "quickbooks", realmId="9130")
    api.put(f"{INTEGRATIONS}/quickbooks/schedule", json={"interval_hours": 12, "lookback_days": 30})
    _make_due(db)
    assert _run_worker(api_settings) == {"succeeded": 1}
    query = parse_qs(urlsplit(str(fake.sent(f"{QB_API}/query")[0].url)).query)["query"][0]
    today = datetime.now(UTC).date()
    assert f"TxnDate >= '{today - timedelta(days=30)}' and TxnDate <= '{today}'" in query
    run = api.get(f"{INTEGRATIONS}/quickbooks/syncs").json()[0]
    assert run["params"]["scheduled"] is True


def test_failures_are_shown_and_a_demoted_admin_stops_the_schedule(
    acme: dict[str, Any],  # noqa: F811
    fake: FakeCrmBooks,  # noqa: F811
    db: Any,
    make_api: Any,
    api_settings: Settings,
) -> None:
    api, org_id = acme["api"], acme["org"]["id"]
    # Not connected: the run is recorded as failed and the reason shown on the schedule.
    api.put(f"{INTEGRATIONS}/hubspot/schedule", json={"interval_hours": 6})
    _make_due(db)
    assert _run_worker(api_settings) == {"failed": 1}
    assert api.get(f"{INTEGRATIONS}/hubspot/schedule").json()["last_error"]

    # The admin is made a member: the schedule switches itself off instead of running.
    owner = make_api()
    owner_user = register(owner, "olive@example.com")
    add_member(db, organization_id=org_id, user_id=owner_user["id"], role="owner")
    db.execute("UPDATE memberships SET role = 'member' WHERE user_id = %s", (acme["user"]["id"],))
    _make_due(db)
    assert _run_worker(api_settings) == {"disabled": 1}
    owner.headers["X-Organization-ID"] = org_id
    schedule = owner.get(f"{INTEGRATIONS}/hubspot/schedule").json()
    assert schedule["enabled"] is False
    assert "no longer an admin" in schedule["last_error"]

    # Members can read but not change schedules; inputs are checked.
    assert api.put(f"{INTEGRATIONS}/hubspot/schedule", json={}).status_code == 403
    assert owner.put(f"{INTEGRATIONS}/slack/schedule", json={}).status_code == 404
    bad = owner.put(f"{INTEGRATIONS}/hubspot/schedule", json={"interval_hours": 1})
    assert bad.status_code == 422
    assert owner.delete(f"{INTEGRATIONS}/hubspot/schedule").status_code == 204
    assert owner.get(f"{INTEGRATIONS}/hubspot/schedule").json() is None
