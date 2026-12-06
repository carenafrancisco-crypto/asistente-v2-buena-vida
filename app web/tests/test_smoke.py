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


def test_login_required_when_enabled(monkeypatch) -> None:
    from app.core import auth
    from app.core.config import get_settings

    s = get_settings()
    monkeypatch.setattr(s, "auth_enabled", True)
    monkeypatch.setattr(s, "auth_session_secret", "x" * 32)
    monkeypatch.setattr(s, "auth_shared_user", "buenavida")
    monkeypatch.setattr(s, "auth_shared_password", "clave-de-prueba")
    monkeypatch.setattr(s, "auth_pilot_token", "token-piloto")
    monkeypatch.setattr(s, "auth_admin_emails", "")
    monkeypatch.setattr(auth, "_fallas", {})
    c = TestClient(app)

    r = c.get("/orders?mode=weekly", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"].startswith("/login")
    assert c.get("/api/orders/suppliers").status_code == 401
    assert c.get("/health").status_code == 200

    r = c.post("/login", data={"user": "buenavida", "password": "mala", "next": "/control"}, follow_redirects=False)
    assert r.status_code == 401
    r = c.post("/login", data={"user": "BuenaVida", "password": "clave-de-prueba", "next": "//afuera.com"}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/orders?mode=weekly"
    assert c.get("/sync", follow_redirects=False).status_code == 200

    otro = TestClient(app)
    assert otro.get("/sync", headers={"x-bv-token": "token-piloto"}, follow_redirects=False).status_code == 200
    assert otro.get("/sync", headers={"x-bv-token": "otro"}, follow_redirects=False).status_code == 303


def test_login_blocks_after_many_failures(monkeypatch) -> None:
    from app.core import auth
    from app.core.config import get_settings

    s = get_settings()
    monkeypatch.setattr(s, "auth_enabled", True)
    monkeypatch.setattr(s, "auth_session_secret", "x" * 32)
    monkeypatch.setattr(s, "auth_shared_user", "buenavida")
    monkeypatch.setattr(s, "auth_shared_password", "clave-de-prueba")
    monkeypatch.setattr(auth, "_fallas", {})
    c = TestClient(app)
    for _ in range(10):
        c.post("/login", data={"user": "buenavida", "password": "mala"})
    r = c.post("/login", data={"user": "buenavida", "password": "clave-de-prueba"}, follow_redirects=False)
    assert r.status_code == 401 and "Demasiados" in r.text
