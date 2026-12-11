"""Agent runtime end to end: API submit → worker → runtime → recorded timeline.

A scripted provider stands in for Claude and returns predetermined turns, so
these tests exercise the real worker, policy engine, delegation, limits and
persistence against PostgreSQL.
"""

import asyncio
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

import pytest

from app.ai.provider import (
    GenerationRequest,
    GenerationResult,
    ProviderError,
    ProviderStatus,
    TokenUsage,
    ToolUse,
)
from app.core.config import Settings
from app.db.session import create_engine, create_session_factory
from app.worker import Worker
from tests.integration.helpers import add_member, create_org, pin_models, register

pytestmark = pytest.mark.integration

Step = GenerationResult | Exception | Callable[[GenerationRequest], GenerationResult]


def answer(text: str, tokens: int = 100) -> GenerationResult:
    return GenerationResult(
        text=text,
        stop_reason="end_turn",
        model_id="claude-opus-5-5",
        usage=TokenUsage(input_tokens=tokens, output_tokens=tokens // 10),
        content=[{"type": "text", "text": text}],
    )


def call_tool(name: str, tool_input: dict[str, Any], call_id: str = "toolu_1") -> GenerationResult:
    return GenerationResult(
        text="",
        stop_reason="tool_use",
        model_id="claude-opus-5-5",
        usage=TokenUsage(input_tokens=50, output_tokens=10),
        tool_uses=[ToolUse(id=call_id, name=name, input=tool_input)],
        content=[{"type": "tool_use", "id": call_id, "name": name, "input": tool_input}],
    )


@dataclass
class ScriptedProvider:
    steps: list[Step]
    configured: bool = True
    provider_id: str = "anthropic"
    requests: list[GenerationRequest] = field(default_factory=list)

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        self.requests.append(request)
        if not self.steps:
            raise AssertionError("Provider called more times than scripted")
        step = self.steps.pop(0)
        if isinstance(step, Exception):
            raise step
        if callable(step):
            return step(request)
        return step

    async def check(self) -> ProviderStatus:
        return ProviderStatus(self.provider_id, True, True, "Connected.")

    async def aclose(self) -> None:
        return None


def run_worker_once(settings: Settings, provider: ScriptedProvider) -> str | None:
    async def go() -> str | None:
        engine = create_engine(settings.database_url)
        try:
            worker = Worker(factory=create_session_factory(engine), provider=provider)
            status = await worker.process_one()
            return status.value if status else None
        finally:
            await engine.dispose()

    return asyncio.run(go(), loop_factory=asyncio.SelectorEventLoop)


@pytest.fixture
def org(make_api: Any, db: Any) -> dict[str, Any]:
    api = make_api(model_provider=ScriptedProvider(steps=[]))
    user = register(api, "runner@example.com", full_name="Rita Runner")
    acme = create_org(api, "Acme")
    api.headers["X-Organization-ID"] = acme["id"]
    supervisor = api.post("/api/v1/agents/from-template", json={"agent_type": "supervisor"}).json()
    research = api.post("/api/v1/agents/from-template", json={"agent_type": "research"}).json()
    pin_models(db)  # adaptive agents are covered by test_naie.py
    return {"api": api, "org": acme, "user": user, "supervisor": supervisor, "research": research}


def submit(api: Any, text: str, **extra: Any) -> dict[str, Any]:
    response = api.post("/api/v1/tasks", json={"input": text, **extra})
    assert response.status_code == 202, response.text
    body: dict[str, Any] = response.json()
    return body


def events(api: Any, task_id: str) -> list[str]:
    return [e["type"] for e in api.get(f"/api/v1/tasks/{task_id}/timeline").json()]


def test_simple_answer_end_to_end(org: dict[str, Any], api_settings: Settings, db: Any) -> None:
    api = org["api"]
    task = submit(api, "What should we focus on this quarter?")
    assert task["status"] == "queued"
    assert task["agent_name"] == "Supervisor"

    provider = ScriptedProvider([answer("Focus on referrals.", tokens=300)])
    assert run_worker_once(api_settings, provider) == "succeeded"

    detail = api.get(f"/api/v1/tasks/{task['id']}").json()
    assert detail["status"] == "succeeded"
    assert detail["result"] == "Focus on referrals."
    assert detail["input_tokens"] == 300
    assert [r["agent_name"] for r in detail["runs"]] == ["Supervisor"]
    assert events(api, task["id"]) == [
        "task.started",
        "run.started",
        "model.turn",
        "run.finished",
        "task.succeeded",
    ]
    sent = provider.requests[0]
    assert "untrusted data" in sent.system
    assert sent.messages[-1] == {"role": "user", "content": "What should we focus on this quarter?"}
    assert db.execute("SELECT source FROM usage_records").fetchall() == [("agent_run",)]


def test_allowlisted_tool_runs_and_result_returns_to_model(
    org: dict[str, Any], api_settings: Settings, db: Any
) -> None:
    api = org["api"]
    task = submit(api, "What is our organization called?")
    provider = ScriptedProvider(
        [call_tool("workspace__get_organization", {}), answer("You are Acme.")]
    )
    assert run_worker_once(api_settings, provider) == "succeeded"

    status, output = db.execute("SELECT status, output FROM tool_calls").fetchone()
    assert status == "completed"
    assert output["name"] == "Acme"
    tool_result = provider.requests[1].messages[-1]["content"][0]
    assert tool_result["type"] == "tool_result"
    assert '"name": "Acme"' in tool_result["content"]
    assert tool_result["is_error"] is False
    assert "tool.call" in events(api, task["id"])


def test_tool_outside_allowlist_is_denied(
    org: dict[str, Any], api_settings: Settings, db: Any
) -> None:
    api = org["api"]
    # Research Agent's allowlist has read-only research tools, not workspace.list_members.
    task = submit(api, "Who works here?", agent_id=org["research"]["id"])
    provider = ScriptedProvider(
        [call_tool("workspace__list_members", {}), answer("I can't see that.")]
    )
    assert run_worker_once(api_settings, provider) == "succeeded"

    assert db.execute("SELECT decision, status FROM tool_calls").fetchone() == ("deny", "denied")
    tool_result = provider.requests[1].messages[-1]["content"][0]
    assert tool_result["is_error"] is True
    assert "allowlist" in tool_result["content"]
    assert "tool.denied" in events(api, task["id"])
    # The research agent was never offered the delegate tool.
    assert all(t["name"] != "delegate_to_agent" for t in provider.requests[0].tools)


def test_supervisor_delegates_to_specialist(
    org: dict[str, Any], api_settings: Settings, db: Any
) -> None:
    api = org["api"]
    task = submit(api, "Research our top three competitors.")
    provider = ScriptedProvider(
        [
            call_tool(
                "delegate_to_agent", {"agent": "Research Agent", "task": "Find competitors."}
            ),
            answer("Competitors: A, B, C (sources attached)."),
            answer("Summary: A, B and C are the main competitors."),
        ]
    )
    assert run_worker_once(api_settings, provider) == "succeeded"

    supervisor_tools = {t["name"] for t in provider.requests[0].tools}
    assert "delegate_to_agent" in supervisor_tools
    delegate = next(t for t in provider.requests[0].tools if t["name"] == "delegate_to_agent")
    assert delegate["input_schema"]["properties"]["agent"]["enum"] == ["Research Agent"]

    child_request = provider.requests[1]
    assert child_request.messages == [{"role": "user", "content": "Find competitors."}]
    assert all(t["name"] != "delegate_to_agent" for t in child_request.tools)  # no nesting

    returned = provider.requests[2].messages[-1]["content"][0]
    assert returned["content"] == "Competitors: A, B, C (sources attached)."

    runs = api.get(f"/api/v1/tasks/{task['id']}").json()["runs"]
    parent, child = runs
    assert (parent["agent_name"], parent["depth"]) == ("Supervisor", 0)
    assert (child["agent_name"], child["depth"], child["parent_run_id"]) == (
        "Research Agent",
        1,
        parent["id"],
    )
    assert {"delegation.started", "delegation.finished"} <= set(events(api, task["id"]))


def test_step_limit_stops_runaway_agents(org: dict[str, Any], api_settings: Settings) -> None:
    api = org["api"]
    agent = api.post(
        "/api/v1/agents",
        json={
            "name": "Looper",
            "config": {
                "instructions": "Look up the organization repeatedly for testing.",
                "model_id": "claude-opus-5-5",
                "effort": "low",
                "tools": ["workspace.get_organization"],
                "limits": {"max_steps": 2},
            },
        },
    ).json()
    task = submit(api, "Loop", agent_id=agent["id"])
    provider = ScriptedProvider(
        [call_tool("workspace__get_organization", {}, f"toolu_{i}") for i in range(2)]
    )
    assert run_worker_once(api_settings, provider) == "failed"
    detail = api.get(f"/api/v1/tasks/{task['id']}").json()
    assert detail["error_code"] == "max_steps_exceeded"
    assert detail["runs"][0]["status"] == "failed"


def test_token_budget_is_enforced(org: dict[str, Any], api_settings: Settings) -> None:
    api = org["api"]
    agent = api.post(
        "/api/v1/agents",
        json={
            "name": "Budgeted",
            "config": {
                "instructions": "Answer briefly. This agent has a tiny token budget.",
                "model_id": "claude-opus-5-5",
                "effort": "low",
                "limits": {"token_budget": 1000},
            },
        },
    ).json()
    task = submit(api, "Go", agent_id=agent["id"])
    assert run_worker_once(api_settings, ScriptedProvider([answer("x", tokens=5000)])) == "failed"
    assert api.get(f"/api/v1/tasks/{task['id']}").json()["error_code"] == "token_budget_exceeded"


def test_cancelling_a_running_task_stops_before_next_step(
    org: dict[str, Any], api_settings: Settings, db: Any
) -> None:
    api = org["api"]
    task = submit(api, "Long job")

    def cancel_then_call_tool(_request: GenerationRequest) -> GenerationResult:
        db.execute("UPDATE tasks SET cancel_requested_at = now() WHERE id = %s", (task["id"],))
        return call_tool("workspace__get_organization", {})

    provider = ScriptedProvider([cancel_then_call_tool])
    assert run_worker_once(api_settings, provider) == "cancelled"
    assert len(provider.requests) == 1
    detail = api.get(f"/api/v1/tasks/{task['id']}").json()
    assert detail["status"] == "cancelled"
    assert detail["runs"][0]["status"] == "cancelled"


def test_cancelling_a_queued_task_means_it_never_runs(
    org: dict[str, Any], api_settings: Settings
) -> None:
    api = org["api"]
    task = submit(api, "Never mind")
    cancelled = api.post(f"/api/v1/tasks/{task['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert run_worker_once(api_settings, ScriptedProvider([])) is None
    assert api.post(f"/api/v1/tasks/{task['id']}/cancel").status_code == 409


def test_follow_up_carries_conversation_history(
    org: dict[str, Any], api_settings: Settings
) -> None:
    api = org["api"]
    first = submit(api, "Name one competitor.")
    run_worker_once(api_settings, ScriptedProvider([answer("Globex.")]))
    follow = submit(api, "Tell me more about them.", follow_up_of=first["id"])
    assert follow["conversation_id"] == first["conversation_id"]

    provider = ScriptedProvider([answer("Globex is a logistics firm.")])
    run_worker_once(api_settings, provider)
    assert provider.requests[0].messages == [
        {"role": "user", "content": "Name one competitor."},
        {"role": "assistant", "content": "Globex."},
        {"role": "user", "content": "Tell me more about them."},
    ]
    conversations = api.get("/api/v1/tasks/conversations").json()
    assert conversations[0]["task_count"] == 2
    assert conversations[0]["title"] == "Name one competitor."


def test_provider_failure_fails_task_and_retry_requeues(
    org: dict[str, Any], api_settings: Settings
) -> None:
    api = org["api"]
    task = submit(api, "Try this")
    failing = ScriptedProvider(
        [ProviderError("Could not reach Claude.", code="provider_unreachable")]
    )
    assert run_worker_once(api_settings, failing) == "failed"
    detail = api.get(f"/api/v1/tasks/{task['id']}").json()
    assert (detail["error_code"], detail["error_message"]) == (
        "provider_unreachable",
        "Could not reach Claude.",
    )

    retried = api.post(f"/api/v1/tasks/{task['id']}/retry")
    assert retried.status_code == 202
    assert retried.json()["status"] == "queued"
    assert retried.json()["input"] == "Try this"
    assert run_worker_once(api_settings, ScriptedProvider([answer("Done.")])) == "succeeded"


def test_expired_leases_are_reaped(org: dict[str, Any], api_settings: Settings, db: Any) -> None:
    api = org["api"]
    task = submit(api, "Orphaned")
    db.execute(
        "UPDATE tasks SET status='running', lease_expires_at = now() - interval '1 minute' "
        "WHERE id = %s",
        (task["id"],),
    )

    async def reap() -> int:
        engine = create_engine(api_settings.database_url)
        try:
            worker = Worker(factory=create_session_factory(engine), provider=ScriptedProvider([]))
            return await worker.reap_expired_leases()
        finally:
            await engine.dispose()

    assert asyncio.run(reap(), loop_factory=asyncio.SelectorEventLoop) == 1
    assert api.get(f"/api/v1/tasks/{task['id']}").json()["error_code"] == "worker_lost"


def test_submission_rules(org: dict[str, Any], make_api: Any, db: Any) -> None:
    api = org["api"]
    # A viewer can read but not submit.
    viewer = make_api(model_provider=ScriptedProvider([]))
    viewer_user = register(viewer, "viewer@example.com")
    add_member(db, organization_id=org["org"]["id"], user_id=viewer_user["id"], role="viewer")
    viewer.headers["X-Organization-ID"] = org["org"]["id"]
    assert viewer.post("/api/v1/tasks", json={"input": "hi"}).status_code == 403
    assert viewer.get("/api/v1/tasks").status_code == 200

    # Without an active Supervisor, a default task has nowhere to go.
    api.patch(f"/api/v1/agents/{org['supervisor']['id']}", json={"status": "disabled"})
    response = api.post("/api/v1/tasks", json={"input": "hi"})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "no_agent"

    # Without a Claude key nothing is queued.
    no_key = make_api(model_provider=ScriptedProvider([], configured=False))
    register(no_key, "nokey2@example.com")
    other = create_org(no_key, "NoKey")
    no_key.headers["X-Organization-ID"] = other["id"]
    blocked = no_key.post("/api/v1/tasks", json={"input": "hi"})
    assert blocked.status_code == 503


def test_tasks_and_runs_are_isolated(
    org: dict[str, Any], api_settings: Settings, make_api: Any
) -> None:
    api = org["api"]
    task = submit(api, "Confidential plan")
    run_worker_once(api_settings, ScriptedProvider([answer("Secret answer.")]))
    run_id = api.get(f"/api/v1/tasks/{task['id']}").json()["runs"][0]["id"]

    rival = make_api(model_provider=ScriptedProvider([]))
    register(rival, "rival2@example.org")
    rival_org = create_org(rival, "Rival")
    rival.headers["X-Organization-ID"] = rival_org["id"]
    assert rival.get("/api/v1/tasks").json()["items"] == []
    assert rival.get("/api/v1/runs").json() == []
    for path in (
        f"/api/v1/tasks/{task['id']}",
        f"/api/v1/tasks/{task['id']}/timeline",
        f"/api/v1/runs/{run_id}",
        f"/api/v1/runs/{run_id}/events",
    ):
        assert rival.get(path).status_code == 404, path
    assert rival.post(f"/api/v1/tasks/{task['id']}/cancel").status_code == 404
    assert rival.post(f"/api/v1/tasks/{task['id']}/retry").status_code == 404


def test_other_members_cannot_write_execution_records(
    org: dict[str, Any], api_settings: Settings, make_api: Any, db: Any, migrated_database: str
) -> None:
    import psycopg
    from psycopg import errors as pg_errors

    from tests.conftest import sync_dsn

    task = submit(org["api"], "Mine")
    colleague = make_api(model_provider=ScriptedProvider([]))
    colleague_user = register(colleague, "colleague@example.com")
    add_member(db, organization_id=org["org"]["id"], user_id=colleague_user["id"], role="member")

    with psycopg.connect(sync_dsn(migrated_database), autocommit=True) as conn:
        conn.execute("SET ROLE nexus_app")
        conn.execute("SELECT set_config('app.user_id', %s, false)", (colleague_user["id"],))
        conn.execute("SELECT set_config('app.org_id', %s, false)", (org["org"]["id"],))
        # The colleague can see the task (same organization)…
        assert conn.execute("SELECT count(*) FROM tasks").fetchone() == (1,)
        # …but cannot forge its execution history or edit it.
        with pytest.raises(pg_errors.InsufficientPrivilege):
            conn.execute(
                "INSERT INTO run_events (organization_id, task_id, seq, type, message) "
                "VALUES (%s, %s, 99, 'forged', 'forged')",
                (org["org"]["id"], task["id"]),
            )
        updated = conn.execute("UPDATE tasks SET result = 'tampered' WHERE id = %s", (task["id"],))
        assert updated.rowcount == 0
        with pytest.raises(pg_errors.InsufficientPrivilege):
            conn.execute("DELETE FROM run_events")
