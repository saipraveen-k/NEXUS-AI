from typing import Any

from fastapi.testclient import TestClient

DEFAULT_PASSWORD = "correct horse battery staple"


def register(
    client: TestClient,
    email: str,
    *,
    password: str = DEFAULT_PASSWORD,
    full_name: str | None = None,
) -> dict[str, Any]:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name or email.split("@")[0]},
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()["user"]
    return body


def create_org(client: TestClient, name: str, **extra: Any) -> dict[str, Any]:
    response = client.post("/api/v1/organizations", json={"name": name, **extra})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def pin_models(db: Any) -> None:
    """Make every agent use its own model, as agents did before adaptive routing."""
    db.execute("UPDATE agent_versions SET routing_mode = 'fixed'")


def add_member(db: Any, *, organization_id: str, user_id: str, role: str) -> None:
    """Arrange a membership directly (invitations are a later task)."""
    db.execute(
        "INSERT INTO memberships (organization_id, user_id, role) VALUES (%s, %s, %s)",
        (organization_id, user_id, role),
    )
