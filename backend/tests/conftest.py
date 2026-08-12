from __future__ import annotations

import pytest
from app.config import Settings
from app.main import create_app
from app.security import create_admin
from fastapi.testclient import TestClient

ADMIN_PASSWORD = "Strong-Monitor-2026!"


@pytest.fixture
def settings(tmp_path):
    return Settings(
        database_url=f"sqlite:///{(tmp_path / 'test.db').as_posix()}",
        collector_enabled=False,
        sample_interval_seconds=0.5,
        persist_interval_seconds=1.0,
        cleanup_interval_seconds=60,
        cors_origins="http://testserver",
        session_ttl_seconds=3600,
    )


@pytest.fixture
def app(settings):
    return create_app(settings)


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        with app.state.database.session_factory() as session:
            create_admin(session, "admin", ADMIN_PASSWORD)
        yield test_client


@pytest.fixture
def authenticated_client(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "admin", "password": ADMIN_PASSWORD},
    )
    assert response.status_code == 200
    return client, response.json()["csrf_token"]
