"""Smoke tests for Synergy — exercised in CI."""
from fastapi.testclient import TestClient
from unittest.mock import patch, MagicMock
import os

os.environ.setdefault("GCP_PROJECT", "antigravity-495105")


def _client():
    """Return a TestClient with mocked GCP clients."""
    with patch("google.cloud.firestore.Client"), \
         patch("google.cloud.logging.Client"), \
         patch("vertexai.init"), \
         patch("vertexai.generative_models.GenerativeModel"):
        from main import app
        return TestClient(app)


def test_healthz_returns_ok():
    """Liveness endpoint must always return 200."""
    response = _client().get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_index_returns_html():
    """Root serves the main HTML page."""
    response = _client().get("/")
    assert response.status_code == 200
    assert "Synergy" in response.text


def test_security_headers_present():
    """OWASP headers applied on every response."""
    response = _client().get("/healthz")
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"


def test_message_validation_rejects_empty_body():
    """Pydantic validation rejects empty message body."""
    response = _client().post(
        "/api/messages",
        json={"body": "", "channel": "general", "author": "test"}
    )
    assert response.status_code == 422


def test_message_validation_rejects_oversized_body():
    """Pydantic validation rejects oversized message body."""
    response = _client().post(
        "/api/messages",
        json={"body": "x" * 3000, "channel": "general", "author": "test"}
    )
    assert response.status_code == 422


def test_task_status_must_be_valid_literal():
    """Task status is constrained to known values."""
    response = _client().post(
        "/api/tasks",
        json={"title": "Test", "owner": "a", "status": "invalid_status"}
    )
    assert response.status_code == 422
