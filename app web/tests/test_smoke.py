from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert "data_backend" in response.json()


def test_dashboard_page() -> None:
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert "Buena Vida V5" in response.text
