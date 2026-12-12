"""Marketing: campaigns, hash-bound content review, calendar, recorded results and agent tools."""

from datetime import UTC, datetime, timedelta
from typing import Any

import psycopg
import pytest
from psycopg import errors as pg_errors

from app.core.config import Settings
from tests.conftest import sync_dsn
from tests.integration.helpers import add_member, create_org, register
from tests.integration.test_runtime import ScriptedProvider, answer, call_tool, run_worker_once

pytestmark = pytest.mark.integration

M = "/api/v1/marketing"


@pytest.fixture
def acme(make_api: Any) -> dict[str, Any]:
    api = make_api(model_provider=ScriptedProvider([]))
    user = register(api, "owner@example.com", full_name="Olive Owner")
    org = create_org(api, "Acme")
    api.headers["X-Organization-ID"] = org["id"]
    return {"api": api, "org": org, "user": user}


def _user(make_api: Any, db: Any, org_id: str, email: str, role: str) -> Any:
    api = make_api(model_provider=ScriptedProvider([]))
    user = register(api, email)
    add_member(db, organization_id=org_id, user_id=user["id"], role=role)
    api.headers["X-Organization-ID"] = org_id
    return api


def _ok(response: Any, code: int = 200) -> dict[str, Any]:
    assert response.status_code == code, response.text
    body: dict[str, Any] = response.json()
    return body


def _campaign(api: Any, name: str = "Spring launch", **extra: Any) -> dict[str, Any]:
    return _ok(api.post(f"{M}/campaigns", json={"name": name, **extra}), 201)


def _content(api: Any, **extra: Any) -> dict[str, Any]:
    body = {"channel": "linkedin", "title": "Launch post", "body": "We are live!", **extra}
    return _ok(api.post(f"{M}/content", json=body), 201)


def _approve(api: Any, content: dict[str, Any]) -> dict[str, Any]:
    _ok(api.post(f"{M}/content/{content['id']}/submit"))
    decision = {"approve": True, "content_hash": content["content_hash"]}
    return _ok(api.post(f"{M}/content/{content['id']}/review", json=decision))


def _future(days: int = 3) -> str:
    return (datetime.now(UTC) + timedelta(days=days)).isoformat()


# --- campaigns ----------------------------------------------------------------------


def test_campaigns_and_permissions(acme: dict[str, Any], make_api: Any, db: Any) -> None:
    api = acme["api"]
    org_id = acme["org"]["id"]
    campaign = _campaign(
        api,
        objective="Announce v2",
        start_on="2026-12-01",
        end_on="2026-12-31",
        budget_minor=250_000,
        owner_id=acme["user"]["id"],
    )
    assert campaign["status"] == "planned"
    assert campaign["owner"]["full_name"] == "Olive Owner"
    assert campaign["results"] == {
        "entries": 0,
        "impressions": None,
        "clicks": None,
        "conversions": None,
        "click_through_bps": None,
        "spend": [],
    }
    assert api.post(f"{M}/campaigns", json={"name": "Spring launch"}).status_code == 409
    bad_dates = {"name": "X", "start_on": "2026-12-10", "end_on": "2026-12-01"}
    assert api.post(f"{M}/campaigns", json=bad_dates).status_code == 422

    outsider = make_api(model_provider=ScriptedProvider([]))
    stranger = register(outsider, "stranger@example.com")
    bad_owner = api.patch(f"{M}/campaigns/{campaign['id']}", json={"owner_id": stranger["id"]})
    assert bad_owner.status_code == 404

    updated = _ok(api.patch(f"{M}/campaigns/{campaign['id']}", json={"status": "active"}))
    assert updated["status"] == "active"

    viewer = _user(make_api, db, org_id, "viewer@example.com", "viewer")
    member = _user(make_api, db, org_id, "member@example.com", "member")
    assert len(viewer.get(f"{M}/campaigns").json()) == 1
    assert viewer.post(f"{M}/campaigns", json={"name": "V"}).status_code == 403
    other = _ok(member.post(f"{M}/campaigns", json={"name": "Member campaign"}), 201)
    assert member.delete(f"{M}/campaigns/{other['id']}").status_code == 403

    _content(api, campaign_id=campaign["id"])
    assert api.delete(f"{M}/campaigns/{campaign['id']}").status_code == 409
    assert api.delete(f"{M}/campaigns/{other['id']}").status_code == 204

    actions = {row[0] for row in db.execute("SELECT action FROM audit_logs").fetchall()}
    assert {
        "marketing.campaign_created",
        "marketing.campaign_updated",
        "marketing.campaign_deleted",
    } <= actions


# --- content review -----------------------------------------------------------------


def test_review_is_bound_to_the_approved_content(
    acme: dict[str, Any], make_api: Any, db: Any
) -> None:
    api = acme["api"]
    member = _user(make_api, db, acme["org"]["id"], "member@example.com", "member")
    item = _ok(
        member.post(
            f"{M}/content", json={"channel": "email", "title": "Newsletter", "status": "idea"}
        ),
        201,
    )
    assert item["status"] == "idea"
    started = member.post(
        f"{M}/content", json={"channel": "email", "title": "X", "status": "approved"}
    )
    assert started.status_code == 422  # content can't be created pre-approved

    assert member.post(f"{M}/content/{item['id']}/submit").status_code == 422  # empty body
    item = _ok(member.patch(f"{M}/content/{item['id']}", json={"body": "Hello subscribers"}))
    submitted = _ok(member.post(f"{M}/content/{item['id']}/submit"))
    assert submitted["status"] == "in_review"

    decision = {"approve": True, "content_hash": submitted["content_hash"]}
    assert member.post(f"{M}/content/{item['id']}/review", json=decision).status_code == 403
    # The content changes while the admin is reviewing: the old hash no longer approves.
    edited = _ok(member.patch(f"{M}/content/{item['id']}", json={"body": "Hello, subscribers!"}))
    assert edited["content_hash"] != submitted["content_hash"]
    assert api.post(f"{M}/content/{item['id']}/review", json=decision).status_code == 409
    send_back = {"approve": False, "content_hash": edited["content_hash"]}
    assert api.post(f"{M}/content/{item['id']}/review", json=send_back).status_code == 422
    returned = _ok(
        api.post(f"{M}/content/{item['id']}/review", json={**send_back, "note": "Add the date"})
    )
    assert returned["status"] == "draft"
    assert returned["review_note"] == "Add the date"

    approved = _approve(api, returned)
    assert approved["status"] == "approved"
    assert approved["approved_by"]["full_name"] == "Olive Owner"
    assert approved["approval_outdated"] is False

    # Scheduling is only a calendar entry, and only in the future.
    past = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    sched_url = f"{M}/content/{item['id']}/schedule"
    assert member.post(sched_url, json={"scheduled_for": past}).status_code == 422
    assert member.post(sched_url, json={"scheduled_for": "2027-01-01T10:00:00"}).status_code == 422
    scheduled = _ok(member.post(sched_url, json={"scheduled_for": _future()}))
    assert scheduled["status"] == "scheduled"

    # Editing scheduled content revokes the approval and takes it off the calendar.
    changed = _ok(member.patch(f"{M}/content/{item['id']}", json={"title": "Newsletter v2"}))
    assert changed["status"] == "draft"
    assert changed["scheduled_for"] is None
    assert changed["approval_outdated"] is True
    assert member.post(sched_url, json={"scheduled_for": _future()}).status_code == 409
    publish_url = f"{M}/content/{item['id']}/published"
    assert member.post(publish_url, json={}).status_code == 409

    # Changing only the campaign keeps the approval.
    campaign = _campaign(api)
    reapproved = _approve(api, changed)
    moved = _ok(member.patch(f"{M}/content/{item['id']}", json={"campaign_id": campaign["id"]}))
    assert moved["status"] == "approved"
    assert moved["campaign"]["name"] == "Spring launch"

    future_publish = {"published_at": _future(days=2)}
    assert member.post(publish_url, json=future_publish).status_code == 422
    published = _ok(member.post(publish_url, json={"url": "https://example.com/newsletter/42"}))
    assert published["status"] == "published"
    assert published["published_url"] == "https://example.com/newsletter/42"
    assert published["content_hash"] == reapproved["content_hash"]
    assert member.patch(f"{M}/content/{item['id']}", json={"body": "x"}).status_code == 409
    assert member.post(f"{M}/content/{item['id']}/cancel").status_code == 409
    assert api.delete(f"{M}/content/{item['id']}").status_code == 409

    actions = [row[0] for row in db.execute("SELECT action FROM audit_logs").fetchall()]
    for action in (
        "marketing.content_created",
        "marketing.content_submitted",
        "marketing.content_returned",
        "marketing.content_approved",
        "marketing.content_scheduled",
        "marketing.content_published",
    ):
        assert action in actions
    revoked = db.execute(
        "SELECT metadata FROM audit_logs WHERE action = 'marketing.content_updated' "
        "AND metadata->>'approval_revoked' = 'true'"
    ).fetchall()
    assert len(revoked) == 1


def test_database_refuses_approval_for_changed_content(
    acme: dict[str, Any], migrated_database: str
) -> None:
    api = acme["api"]
    item = _approve(api, _content(api))
    draft = _content(api, title="Unreviewed")
    with psycopg.connect(sync_dsn(migrated_database), autocommit=True) as conn:
        conn.execute("SET ROLE nexus_app")
        conn.execute("SELECT set_config('app.user_id', %s, false)", (acme["user"]["id"],))
        conn.execute("SELECT set_config('app.org_id', %s, false)", (acme["org"]["id"],))
        with pytest.raises(pg_errors.CheckViolation):
            conn.execute(
                "UPDATE marketing_content SET body = 'sneaky', content_hash = %s WHERE id = %s",
                ("0" * 64, item["id"]),
            )
        with pytest.raises(pg_errors.CheckViolation):
            conn.execute(
                "UPDATE marketing_content SET status = 'approved' WHERE id = %s", (draft["id"],)
            )


def test_cancel_and_delete(acme: dict[str, Any], make_api: Any, db: Any) -> None:
    api = acme["api"]
    item = _content(api)
    member = _user(make_api, db, acme["org"]["id"], "member@example.com", "member")
    cancelled = _ok(member.post(f"{M}/content/{item['id']}/cancel"))
    assert cancelled["status"] == "cancelled"
    assert member.post(f"{M}/content/{item['id']}/cancel").status_code == 409
    assert member.patch(f"{M}/content/{item['id']}", json={"body": "x"}).status_code == 409
    assert member.delete(f"{M}/content/{item['id']}").status_code == 403
    assert api.delete(f"{M}/content/{item['id']}").status_code == 204
    assert api.get(f"{M}/content/{item['id']}").status_code == 404


# --- calendar and results -----------------------------------------------------------


def test_calendar_results_and_overview(acme: dict[str, Any], make_api: Any, db: Any) -> None:
    api = acme["api"]
    campaign = _campaign(api, budget_minor=100_000)
    first = _approve(api, _content(api, campaign_id=campaign["id"], title="Post A"))
    second = _approve(api, _content(api, campaign_id=campaign["id"], title="Post B"))
    later = _approve(api, _content(api, title="Next week"))
    _ok(api.post(f"{M}/content/{later['id']}/schedule", json={"scheduled_for": _future(5)}))
    _content(api, title="Waiting", body="Text")
    waiting = api.get(f"{M}/content", params={"q": "waiting"}).json()[0]
    _ok(api.post(f"{M}/content/{waiting['id']}/submit"))

    result = {
        "period_start": "2026-12-01",
        "period_end": "2026-12-02",
        "impressions": 1_000,
        "clicks": 37,
        "source": "LinkedIn analytics export",
    }
    unpublished = api.post(f"{M}/content/{first['id']}/results", json=result)
    assert unpublished.status_code == 409

    published_at = (datetime.now(UTC) - timedelta(days=3)).isoformat()
    for item in (first, second):
        _ok(api.post(f"{M}/content/{item['id']}/published", json={"published_at": published_at}))
    today = datetime.now(UTC).date()
    period = {
        "period_start": (today - timedelta(days=2)).isoformat(),
        "period_end": today.isoformat(),
    }
    result = {**result, **period}
    url = f"{M}/content/{first['id']}/results"
    assert api.post(url, json={**result, "clicks": 1_001}).status_code == 422
    nothing = {"source": "x", **period}
    assert api.post(url, json=nothing).status_code == 422
    future = {**result, "period_end": (today + timedelta(days=10)).isoformat()}
    assert api.post(url, json=future).status_code == 422

    detail = _ok(api.post(url, json={**result, "spend_minor": 12_345}), 201)
    assert detail["totals"]["click_through_bps"] == 370  # 37 / 1000
    assert detail["results"][0]["created_by"]["full_name"] == "Olive Owner"
    # Conversions only, no impressions: counted, but not in the click-through rate.
    detail = _ok(
        api.post(
            f"{M}/content/{second['id']}/results",
            json={**period, "conversions": 4, "clicks": 9, "source": "CRM report"},
        ),
        201,
    )
    assert detail["totals"]["click_through_bps"] is None

    [summary] = api.get(f"{M}/campaigns").json()
    assert summary["content_counts"] == {"published": 2}
    assert summary["results"] == {
        "entries": 2,
        "impressions": 1_000,
        "clicks": 46,
        "conversions": 4,
        "click_through_bps": 370,
        "spend": [{"currency": "INR", "amount_minor": 12_345}],
    }

    start = datetime.now(UTC) - timedelta(days=7)
    end = datetime.now(UTC) + timedelta(days=7)
    calendar = api.get(
        f"{M}/content", params={"start": start.isoformat(), "end": end.isoformat()}
    ).json()
    assert {c["title"] for c in calendar} == {"Post A", "Post B", "Next week"}

    overview = api.get(f"{M}/overview").json()
    assert overview["awaiting_review"] == 1
    assert overview["scheduled_next_7_days"] == 1
    assert overview["published_last_30_days"] == 2
    assert overview["results"]["entries"] == 2

    member = _user(make_api, db, acme["org"]["id"], "member@example.com", "member")
    result_id = api.get(f"{M}/content/{first['id']}").json()["results"][0]["id"]
    assert member.delete(f"{M}/results/{result_id}").status_code == 403
    assert api.delete(f"{M}/results/{result_id}").status_code == 204
    assert api.get(f"{M}/content/{first['id']}").json()["totals"]["entries"] == 0


def test_marketing_is_isolated_per_organization(acme: dict[str, Any], make_api: Any) -> None:
    api = acme["api"]
    campaign = _campaign(api)
    item = _content(api, campaign_id=campaign["id"])

    other = make_api(model_provider=ScriptedProvider([]))
    register(other, "rival@example.com")
    rival = create_org(other, "Rival")
    other.headers["X-Organization-ID"] = rival["id"]
    assert other.get(f"{M}/campaigns").json() == []
    assert other.get(f"{M}/content").json() == []
    assert other.get(f"{M}/content/{item['id']}").status_code == 404
    assert other.patch(f"{M}/content/{item['id']}", json={"body": "x"}).status_code == 404
    stolen = other.post(
        f"{M}/content", json={"channel": "blog", "title": "x", "campaign_id": campaign["id"]}
    )
    assert stolen.status_code == 404
    assert other.get(f"{M}/overview").json()["content_by_status"] == {}
    _campaign(other)  # the same name is fine in another organization

    other.headers["X-Organization-ID"] = acme["org"]["id"]
    assert other.get(f"{M}/content").status_code in (403, 404)


# --- agent tools --------------------------------------------------------------------


def _tool_results(provider: ScriptedProvider) -> list[dict[str, Any]]:
    return [
        block
        for message in provider.requests[-1].messages
        if message["role"] == "user" and isinstance(message["content"], list)
        for block in message["content"]
        if block.get("type") == "tool_result"
    ]


def test_marketing_agent_reads_and_drafts_with_approval(
    acme: dict[str, Any], api_settings: Settings
) -> None:
    api = acme["api"]
    campaign = _campaign(api, objective="Grow newsletter signups")
    item = _approve(api, _content(api, campaign_id=campaign["id"], title="Kickoff"))
    _ok(api.post(f"{M}/content/{item['id']}/published", json={}))
    today = datetime.now(UTC).date().isoformat()
    _ok(
        api.post(
            f"{M}/content/{item['id']}/results",
            json={
                "period_start": today,
                "period_end": today,
                "impressions": 500,
                "clicks": 25,
                "source": "Manual count",
            },
        ),
        201,
    )
    agent = _ok(
        api.post(
            "/api/v1/agents",
            json={
                "name": "Marketer",
                "config": {
                    "instructions": "Plan campaigns and draft content for review.",
                    "model_id": "claude-opus-5-5",
                    "effort": "low",
                    "tools": [
                        "marketing.list_campaigns",
                        "marketing.list_content",
                        "marketing.campaign_performance",
                        "marketing.draft_content",
                    ],
                },
            },
        ),
        201,
    )
    api.post("/api/v1/tasks", json={"input": "How is it going?", "agent_id": agent["id"]})
    provider = ScriptedProvider(
        [
            call_tool("marketing__list_campaigns", {}, "t1"),
            call_tool("marketing__campaign_performance", {"campaign_id": campaign["id"]}, "t2"),
            call_tool("marketing__list_content", {"status": "published"}, "t3"),
            call_tool(
                "marketing__draft_content",
                {
                    "channel": "linkedin",
                    "title": "Follow-up post",
                    "body": "Thanks for joining!",
                    "campaign_id": campaign["id"],
                },
                "t4",
            ),
            answer("Drafted a follow-up for review."),
        ]
    )
    assert run_worker_once(api_settings, provider) == "succeeded"
    results = _tool_results(provider)
    assert [r["is_error"] for r in results] == [False, False, False, False]
    campaigns, performance, content, draft = (r["content"] for r in results)
    assert "Grow newsletter signups" in campaigns
    assert "5.00%" in performance
    assert "Manual count" in performance
    assert "nobody recorded it" in performance
    assert "Kickoff" in content
    assert "approval" in draft.lower()

    # The draft waits for a person to approve the agent's action.
    titles = {c["title"] for c in api.get(f"{M}/content").json()}
    assert "Follow-up post" not in titles
    [pending] = api.get("/api/v1/approvals").json()
    assert pending["tool_name"] == "marketing.draft_content"
    executed = _ok(
        api.post(
            f"/api/v1/approvals/{pending['id']}/approve",
            json={"payload_hash": pending["payload_hash"]},
        )
    )
    assert executed["status"] == "executed", executed
    drafted = next(c for c in api.get(f"{M}/content").json() if c["title"] == "Follow-up post")
    assert drafted["status"] == "draft"
    assert drafted["agent_name"] == "Marketer"
    assert drafted["campaign"]["name"] == "Spring launch"

    catalog = api.get("/api/v1/ai/catalog").json()
    levels = {t["name"]: t["level"] for t in catalog["tools"] if t["name"].startswith("marketing.")}
    assert levels == {
        "marketing.list_campaigns": 0,
        "marketing.list_content": 0,
        "marketing.campaign_performance": 0,
        "marketing.draft_content": 1,
    }
