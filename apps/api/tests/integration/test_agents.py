"""Agent registry against real PostgreSQL/Redis, with a recording fake model provider."""

from dataclasses import dataclass, field
from typing import Any

import psycopg
import pytest
from psycopg import errors as pg_errors

from app.ai.provider import GenerationRequest, GenerationResult, ProviderStatus, TokenUsage
from tests.conftest import sync_dsn
from tests.integration.helpers import add_member, create_org, pin_models, register

pytestmark = pytest.mark.integration


@dataclass
class FakeProvider:
    """Stands in for Claude. Records every request so tests can assert on it."""

    configured: bool = True
    provider_id: str = "anthropic"
    requests: list[GenerationRequest] = field(default_factory=list)

    async def generate(self, request: GenerationRequest) -> GenerationResult:
        self.requests.append(request)
        return GenerationResult(
            text="Here is a careful answer.",
            stop_reason="end_turn",
            model_id=request.model_id,
            usage=TokenUsage(input_tokens=1200, output_tokens=80),
        )

    async def check(self) -> ProviderStatus:
        return ProviderStatus(self.provider_id, self.configured, True, "Connected.")

    async def aclose(self) -> None:
        return None


@pytest.fixture
def org(make_api: Any) -> dict[str, Any]:
    provider = FakeProvider()
    owner = make_api(model_provider=provider)
    user = register(owner, "owner@example.com", full_name="Olive Owner")
    acme = create_org(owner, "Acme")
    owner.headers["X-Organization-ID"] = acme["id"]
    return {"api": owner, "org": acme, "user": user, "provider": provider}


def _config(**overrides: Any) -> dict[str, Any]:
    config: dict[str, Any] = {
        "instructions": "Answer questions about our consulting services clearly.",
        "model_id": "claude-opus-5-5",
        "effort": "medium",
        "tools": ["workspace.get_organization"],
    }
    config.update(overrides)
    return config


def test_catalog_lists_models_tools_templates(org: dict[str, Any]) -> None:
    catalog = org["api"].get("/api/v1/ai/catalog").json()
    assert len(catalog["templates"]) == 10
    assert catalog["models"][0]["id"] == "claude-opus-5-5"
    assert {t["name"] for t in catalog["tools"]} >= {"web.search", "workspace.list_members"}
    assert catalog["provider"]["configured"] is True


def test_add_template_creates_version_one_and_audits(org: dict[str, Any], db: Any) -> None:
    api = org["api"]
    created = api.post("/api/v1/agents/from-template", json={"agent_type": "research"})
    assert created.status_code == 201, created.text
    agent = created.json()
    assert agent["name"] == "Research Agent"
    assert agent["current_version"] == 1
    assert agent["config"]["tools"] == [
        "crm.get_contact",
        "crm.pipeline_summary",
        "crm.search_contacts",
        "executive.overview",
        "finance.summary",
        "knowledge.search",
        "marketing.campaign_performance",
        "web.fetch",
        "web.search",
    ]
    assert agent["config"]["effort"] == "high"

    duplicate = api.post("/api/v1/agents/from-template", json={"agent_type": "research"})
    assert duplicate.status_code == 409

    listed = api.get("/api/v1/agents").json()
    assert [a["name"] for a in listed] == ["Research Agent"]
    actions = [r[0] for r in db.execute("SELECT action FROM audit_logs ORDER BY created_at")]
    assert "agent.created" in actions


def test_versions_are_append_only(org: dict[str, Any], db: Any) -> None:
    api = org["api"]
    agent = api.post("/api/v1/agents", json={"name": "Helper", "config": _config()}).json()

    updated = api.post(
        f"/api/v1/agents/{agent['id']}/versions",
        json={"config": _config(effort="high", tools=[]), "change_note": "More depth"},
    )
    assert updated.status_code == 201, updated.text
    assert updated.json()["current_version"] == 2

    versions = api.get(f"/api/v1/agents/{agent['id']}/versions").json()
    assert [(v["version"], v["effort"]) for v in versions] == [(2, "high"), (1, "medium")]
    audit = db.execute(
        "SELECT metadata FROM audit_logs WHERE action = 'agent.version_created'"
    ).fetchone()[0]
    assert audit["changed"] == ["effort", "tools"]
    assert audit["change_note"] == "More depth"


def test_invalid_configuration_rejected(org: dict[str, Any]) -> None:
    api = org["api"]
    for bad in (
        _config(temperature=0.4),
        _config(model_id="not-a-model"),
        _config(tools=["email.send"]),
    ):
        response = api.post("/api/v1/agents", json={"name": "Bad", "config": bad})
        assert response.status_code == 422, bad


def test_disable_and_enable_are_audited(org: dict[str, Any], db: Any) -> None:
    api = org["api"]
    agent = api.post("/api/v1/agents/from-template", json={"agent_type": "finance"}).json()
    assert (
        api.patch(f"/api/v1/agents/{agent['id']}", json={"status": "disabled"}).json()["status"]
        == "disabled"
    )
    api.patch(f"/api/v1/agents/{agent['id']}", json={"status": "active"})
    actions = [r[0] for r in db.execute("SELECT action FROM audit_logs ORDER BY created_at")]
    assert actions[-2:] == ["agent.disabled", "agent.enabled"]


def test_test_run_calls_provider_with_platform_rules_and_records_usage(
    org: dict[str, Any], db: Any
) -> None:
    api, provider = org["api"], org["provider"]
    agent = api.post("/api/v1/agents/from-template", json={"agent_type": "executive"}).json()
    pin_models(db)

    response = api.post(
        f"/api/v1/agents/{agent['id']}/test", json={"input": "Summarise our position."}
    )
    assert response.status_code == 200, response.text
    result = response.json()
    assert result["output"] == "Here is a careful answer."
    assert result["usage"]["input_tokens"] == 1200
    assert result["estimated_cost_usd"] > 0
    assert result["agent_version"] == 1

    sent = provider.requests[-1]
    assert sent.model_id == "claude-opus-5-5"
    assert sent.effort == "high"
    assert "untrusted data" in sent.system  # platform rules always first
    assert 'for the organization "Acme"' in sent.system
    assert sent.messages[0]["content"] == "Summarise our position."

    usage = db.execute("SELECT source, input_tokens, output_tokens FROM usage_records").fetchall()
    assert usage == [("agent_test_run", 1200, 80)]
    audit = db.execute("SELECT metadata FROM audit_logs WHERE action='agent.test_run'").fetchone()
    assert "Summarise" not in str(audit[0])  # prompt text is not copied into the audit log


def test_test_run_without_claude_key_is_honest(make_api: Any) -> None:
    api = make_api(model_provider=FakeProvider(configured=False))
    register(api, "nokey@example.com")
    acme = create_org(api, "NoKey Co")
    api.headers["X-Organization-ID"] = acme["id"]
    agent = api.post("/api/v1/agents/from-template", json={"agent_type": "research"}).json()

    response = api.post(f"/api/v1/agents/{agent['id']}/test", json={"input": "Hi"})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "provider_not_configured"
    assert api.get("/api/v1/ai/catalog").json()["provider"]["configured"] is False


def test_test_runs_are_rate_limited_per_org(make_api: Any) -> None:
    api = make_api(model_provider=FakeProvider(), agent_test_runs_per_hour=1)
    register(api, "limit@example.com")
    org = create_org(api, "Limited")
    api.headers["X-Organization-ID"] = org["id"]
    agent = api.post("/api/v1/agents/from-template", json={"agent_type": "sales"}).json()
    path = f"/api/v1/agents/{agent['id']}/test"
    assert api.post(path, json={"input": "one"}).status_code == 200
    blocked = api.post(path, json={"input": "two"})
    assert blocked.status_code == 429
    assert "retry-after" in blocked.headers


def test_members_can_view_but_not_configure_or_run(
    org: dict[str, Any], make_api: Any, db: Any
) -> None:
    agent = org["api"].post("/api/v1/agents/from-template", json={"agent_type": "sales"}).json()
    member = make_api(model_provider=FakeProvider())
    member_user = register(member, "member@example.com")
    add_member(db, organization_id=org["org"]["id"], user_id=member_user["id"], role="member")
    member.headers["X-Organization-ID"] = org["org"]["id"]

    assert member.get(f"/api/v1/agents/{agent['id']}").status_code == 200
    assert member.post("/api/v1/agents", json={"name": "X", "config": _config()}).status_code == 403
    assert (
        member.patch(f"/api/v1/agents/{agent['id']}", json={"status": "disabled"}).status_code
        == 403
    )
    assert member.post(f"/api/v1/agents/{agent['id']}/test", json={"input": "x"}).status_code == 403


def test_agents_are_isolated_between_organizations(org: dict[str, Any], make_api: Any) -> None:
    agent = org["api"].post("/api/v1/agents/from-template", json={"agent_type": "sales"}).json()
    other = make_api(model_provider=FakeProvider())
    register(other, "rival@example.org")
    rival_org = create_org(other, "Rival")

    # Using the rival's own organization context: Acme's agent is invisible.
    other.headers["X-Organization-ID"] = rival_org["id"]
    assert other.get("/api/v1/agents").json() == []
    for method, path, body in (
        ("GET", f"/api/v1/agents/{agent['id']}", None),
        ("GET", f"/api/v1/agents/{agent['id']}/versions", None),
        ("PATCH", f"/api/v1/agents/{agent['id']}", {"status": "disabled"}),
        ("POST", f"/api/v1/agents/{agent['id']}/versions", {"config": _config()}),
        ("POST", f"/api/v1/agents/{agent['id']}/test", {"input": "leak?"}),
    ):
        assert other.request(method, path, json=body).status_code == 404, (method, path)

    # Claiming Acme's organization header is rejected before any query runs.
    other.headers["X-Organization-ID"] = org["org"]["id"]
    assert other.get("/api/v1/agents").status_code == 404


def test_rls_makes_versions_immutable_and_scoped(
    org: dict[str, Any], migrated_database: str
) -> None:
    agent = org["api"].post("/api/v1/agents/from-template", json={"agent_type": "sales"}).json()
    with psycopg.connect(sync_dsn(migrated_database), autocommit=True) as conn:
        conn.execute("SET ROLE nexus_app")
        conn.execute("SELECT set_config('app.user_id', %s, false)", (org["user"]["id"],))
        # Without an organization selected, tenant tables are invisible even to the owner.
        assert conn.execute("SELECT count(*) FROM agents").fetchone() == (0,)
        conn.execute("SELECT set_config('app.org_id', %s, false)", (org["org"]["id"],))
        assert conn.execute("SELECT count(*) FROM agents").fetchone() == (1,)
        with pytest.raises(pg_errors.InsufficientPrivilege):
            conn.execute("UPDATE agent_versions SET instructions = 'tampered'")
        with pytest.raises(pg_errors.InsufficientPrivilege):
            conn.execute("DELETE FROM agents WHERE id = %s", (agent["id"],))
        with pytest.raises(pg_errors.InsufficientPrivilege):
            conn.execute("DELETE FROM usage_records")
