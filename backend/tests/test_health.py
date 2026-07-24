"""Health endpoint contract tests."""

from fastapi.testclient import TestClient


def test_health_endpoint_returns_service_status(client: TestClient) -> None:
    """The versioned health endpoint reports the service as healthy."""
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "VizMind",
        "version": "1.0.0",
    }
