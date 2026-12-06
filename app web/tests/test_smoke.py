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


def test_sync_off_refuses_to_run(monkeypatch) -> None:
    from app.core.config import get_settings
    from app.services import sync_runtime

    monkeypatch.setattr(get_settings(), "sync_enabled", False)
    started = []
    monkeypatch.setattr(sync_runtime.threading, "Thread", lambda *a, **k: started.append(1))
    response = client.post("/sync/run", follow_redirects=False)
    assert response.status_code == 303
    assert "apagado" in response.headers["location"]
    assert 'action="/sync/run"' not in client.get("/sync").text
    assert started == []
