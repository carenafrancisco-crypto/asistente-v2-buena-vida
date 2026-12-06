from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_endpoint() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert "data_backend" in response.json()


def test_dashboard_redirects_to_weekly_order() -> None:
    response = client.get("/dashboard")
    assert response.status_code == 200
    assert "Pedido semanal" in response.text


def test_supplier_order_page() -> None:
    response = client.get("/orders?mode=supplier")
    assert response.status_code == 200
    assert 'id="supplier-select"' in response.text
