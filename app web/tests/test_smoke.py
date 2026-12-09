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
    assert "apagada" in response.headers["location"]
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
    # el piloto solo escribe en lo suyo: cancelar la sincronizacion o editar productos no
    h = {"x-bv-token": "token-piloto"}
    assert otro.post("/sync/cancel", headers=h, follow_redirects=False).status_code == 401
    assert otro.post("/products/1/edit", headers=h, follow_redirects=False).status_code == 401
    assert otro.post("/api/pendientes", headers=h, json={}).status_code == 401
    assert otro.post("/api/planillas/TAHONA/confirmar", headers=h, json={}).status_code == 401
    from app.main import PILOTO_ESCRIBE  # lo que si necesita: cron de las 5, Excel de la pantalla, proponer uniones
    assert all(PILOTO_ESCRIBE.match(x) for x in ("/api/sync/run", "/orders/export", "/api/planillas/TAHONA/propuestas"))
    assert not any(PILOTO_ESCRIBE.match(x) for x in ("/sync/run", "/api/sync/run/x", "/api/planillas/TAHONA/confirmar"))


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


def test_login_with_enie_does_not_crash(monkeypatch) -> None:
    from app.core import auth
    from app.core.config import get_settings

    s = get_settings()
    monkeypatch.setattr(s, "auth_enabled", True)
    monkeypatch.setattr(s, "auth_session_secret", "x" * 32)
    monkeypatch.setattr(s, "auth_shared_user", "buenavida")
    monkeypatch.setattr(s, "auth_shared_password", "contraseña")
    monkeypatch.setattr(auth, "_fallas", {})
    c = TestClient(app)
    r = c.post("/login", data={"user": "buña", "password": "ñandú"}, follow_redirects=False)
    assert r.status_code == 401
    r = c.post("/login", data={"user": "buenavida", "password": "contraseña"}, follow_redirects=False)
    assert r.status_code in (302, 303)


def test_stock_banner_asks_to_update_when_old(monkeypatch, tmp_path) -> None:
    import json
    from datetime import datetime, timedelta

    from app.core.config import get_settings

    s = get_settings()
    monkeypatch.setattr(s, "sync_enabled", True)
    monkeypatch.setattr(s, "data_dir", str(tmp_path))

    t = client.get("/orders?mode=weekly").text
    assert 'id="stock-update"' in t and "No se sabe de cuando es el stock" in t

    viejo = (datetime.now() - timedelta(days=2)).strftime("%Y-%m-%d %H:%M")
    (tmp_path / "ultima_sync.json").write_text(json.dumps({"fin": viejo, "resumen": "x"}))
    assert 'id="stock-update"' in client.get("/orders?mode=weekly").text

    nuevo = datetime.now().strftime("%Y-%m-%d %H:%M")
    (tmp_path / "ultima_sync.json").write_text(json.dumps({"fin": nuevo, "resumen": "x"}))
    t = client.get("/orders?mode=weekly").text
    assert 'id="stock-update"' not in t and "actualizado hoy a las" in t


def test_sync_job_records_last_time(monkeypatch, tmp_path) -> None:
    from app.core.config import get_settings
    from app.services import sync_runtime

    monkeypatch.setattr(get_settings(), "data_dir", str(tmp_path))
    monkeypatch.setattr(sync_runtime, "run_dux_sync",
                        lambda **k: {"productos": 10, "nuevos": 1, "eliminados": 0})
    sync_runtime._run_sync_job()
    assert sync_runtime.get_last_sync()["resumen"].startswith("10 productos")
    assert sync_runtime.stock_freshness()["old"] is False


def test_api_sync_run_refused_when_off(monkeypatch) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "sync_enabled", False)
    assert client.post("/api/sync/run").status_code == 409
    assert 'id="stock-banner"' not in client.get("/orders?mode=weekly").text


def test_login_refused_without_session_secret(monkeypatch) -> None:
    from app.core import auth
    from app.core.config import get_settings

    s = get_settings()
    monkeypatch.setattr(s, "auth_enabled", True)
    monkeypatch.setattr(s, "auth_session_secret", "")
    monkeypatch.setattr(s, "auth_shared_user", "buenavida")
    monkeypatch.setattr(s, "auth_shared_password", "clave-de-prueba")
    monkeypatch.setattr(auth, "_fallas", {})
    c = TestClient(app)
    r = c.post("/login", data={"user": "buenavida", "password": "clave-de-prueba"}, follow_redirects=False)
    assert r.status_code == 401
    forjada = auth.URLSafeTimedSerializer("", salt="bv-login").dumps({"u": "buenavida"})
    assert c.get("/sync", cookies={auth.COOKIE: forjada}, follow_redirects=False).status_code == 303


def test_week_starts_on_today() -> None:
    from datetime import datetime

    from app.services.order_math import sem_actual

    assert [sem_actual(d) for d in (1, 7, 8, 14, 15, 22, 28, 29, 31)] == [1, 1, 2, 2, 3, 4, 4, 4, 4]
    w = sem_actual(datetime.now().day)
    t = client.get("/orders?mode=weekly").text
    assert f'<button data-val="{w}" class="on">' in t
    assert f"hoy es la {w}" in t


def test_x100g_packages_go_by_unit() -> None:
    from app.services.order_math import es_frac

    for n in ("LENNYS CRACKERS MULTICEREAL X100G", "ALMADRE CRACKERS GIRASOL X100GR",
              "RISKY DIT GALLETAS DE ARROZ REDONDAS X100G", "SHIVA CRACKERS MEDITERRANEAS SIN GLUTEN X100G",
              "MADOVIC GALLETAS DIANITAS SALADAS X100GR", "KONY STEVIA EN POLVO X100GR"):
        assert not es_frac(n), n
    assert es_frac("MURKE GALLETAS COCO X100G")
    assert es_frac("MIJO PELADO X100G")
