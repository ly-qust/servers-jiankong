from datetime import datetime, timedelta, timezone

from app.models import AuthSession
from sqlalchemy import select

from .conftest import ADMIN_PASSWORD


def test_health_is_public_and_metrics_require_login(client):
    assert client.get("/api/v1/health").status_code == 200
    response = client.get("/api/v1/metrics/current")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "UNAUTHORIZED"


def test_login_current_metrics_me_and_logout(client):
    invalid = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": "not-the-password"},
    )
    assert invalid.status_code == 401

    login = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": ADMIN_PASSWORD},
    )
    assert login.status_code == 200
    body = login.json()
    assert body["user"]["username"] == "admin"
    assert client.cookies.get("monitor_session")

    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    current = client.get("/api/v1/metrics/current")
    assert current.status_code == 200
    assert current.json()["system"]["hostname"]
    assert current.json()["processes"]["total"] >= 1
    assert current.json()["collector"]["status"] in {"disabled", "degraded"}

    missing_csrf = client.post("/api/v1/auth/logout")
    assert missing_csrf.status_code == 403
    logout = client.post(
        "/api/v1/auth/logout", headers={"X-CSRF-Token": body["csrf_token"]}
    )
    assert logout.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_alert_rule_update_requires_csrf(authenticated_client):
    client, csrf_token = authenticated_client
    rules = client.get("/api/v1/alerts/rules").json()["rules"]
    payload = {
        "rules": [
            {
                "id": rules[0]["id"],
                "enabled": True,
                "threshold": 75,
                "severity": "warning",
            }
        ]
    }
    assert client.put("/api/v1/alerts/rules", json=payload).status_code == 403
    updated = client.put(
        "/api/v1/alerts/rules",
        json=payload,
        headers={"X-CSRF-Token": csrf_token},
    )
    assert updated.status_code == 200
    assert updated.json()["rules"][0]["threshold"] == 75


def test_authenticated_read_endpoints(authenticated_client):
    client, _ = authenticated_client
    endpoints = (
        "/api/v1/system/summary",
        "/api/v1/metrics/history?range=1h",
        "/api/v1/network/interfaces",
        "/api/v1/processes?page=1&page_size=5&sort_by=memory_percent",
        "/api/v1/alerts/events",
        "/api/v1/settings",
    )
    for endpoint in endpoints:
        response = client.get(endpoint)
        assert response.status_code == 200, (endpoint, response.text)


def test_expired_session_returns_explicit_code(authenticated_client, app):
    client, _ = authenticated_client
    with app.state.database.session_factory.begin() as session:
        auth_session = session.scalar(select(AuthSession))
        auth_session.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.json()["detail"]["code"] == "SESSION_EXPIRED"


def test_authenticated_websocket_receives_real_snapshot(authenticated_client):
    client, _ = authenticated_client
    with client.websocket_connect("/api/v1/ws/metrics") as websocket:
        payload = websocket.receive_json()
        assert payload["collector"]["sequence"] >= 1
        assert payload["system"]["hostname"]
