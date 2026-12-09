from app.services.dux_boletas import cruzar, mismo_proveedor

PEDIDO = {"id": 1, "sucursal": "san-jorge", "proveedor": "LOW CARB", "creado": "2026-12-03 09:00:00", "mandado": "2026-12-03 10:00:00", "items": [
    {"id": 11, "sku": "100", "cantidad": 4}, {"id": 12, "sku": "200", "cantidad": 2},
    {"id": 13, "sku": "300", "cantidad": 10}, {"id": 14, "sku": "", "cantidad": 1}]}


def compra(suc=1, fecha="2026-12-04", prov="LOW CARB PANIFICACIONES", items=(("100", 4),), anulada=False):
    return {"id_sucursal": suc, "fecha": fecha, "anulada": anulada, "proveedor": {"razon_social": prov},
            "nro_comprobante": "X", "montos": {"total": 1}, "items": [{"cod_item": c, "ctd": q} for c, q in items]}


def test_nombres():
    assert mismo_proveedor("LOW CARB", "LOW CARB PANIFICACIONES")
    assert mismo_proveedor("Scortechini Liliana", "SCORTECHINI, LILIANA")
    assert not mismo_proveedor("REAL", "ZUCCHI")
    assert not mismo_proveedor("REAL", "JUAN CRAVERO GRANOLA CEREAL CRACK")
    assert not mismo_proveedor("RAIZ", "MANDALA RAIZ")
    assert mismo_proveedor("PISTACHO", "PISTACHO DANIELA NOVERO")


def test_dos_boletas_se_suman_y_marca_faltantes():
    r = cruzar(PEDIDO, [compra(items=(("100", 4), ("300", 5))), compra(suc=4, fecha="2026-12-05", items=(("300", 3),))])
    assert len(r["boletas"]) == 2
    assert r["faltan"] == [12]
    assert r["menos"] == [{"id": 13, "vino": 8.0}]
    assert r["sin_codigo"] == [14]


def test_ignora_otra_sucursal_anuladas_viejas_y_otro_proveedor():
    r = cruzar(PEDIDO, [compra(suc=2), compra(anulada=True), compra(fecha="2026-12-02"), compra(fecha="2026-12-20"), compra(prov="PEPINO")])
    assert r["boletas"] == [] and r["faltan"] == []


def test_tolerancia_kilos():
    r = cruzar(PEDIDO, [compra(items=(("100", 3.7), ("200", 2), ("300", 10)))])
    assert r["faltan"] == [] and r["menos"] == []


def test_cache_borra_lo_vencido_y_corta_si_hay_demasiadas(monkeypatch):
    import time as _t
    from app.services import dux_boletas as db
    monkeypatch.setattr(db.get_settings(), "dux_token", "x")
    monkeypatch.setattr(db.time, "sleep", lambda s: None)
    db._cache.clear()
    db._cache["viejo"] = (_t.time() - db.CACHE_SEG - 1, [{}])

    class Resp:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return {"datos": [{"fecha": "2026-12-01"}], "paginacion": {"hay_mas": hay_mas}}

    class Cli:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def get(self, *a, **k): return Resp()

    monkeypatch.setattr(db.httpx, "Client", Cli)
    hay_mas = False
    assert len(db.bajar_compras("2026-12-01", "2026-12-07")) == 1
    assert "viejo" not in db._cache
    hay_mas = True
    import pytest
    with pytest.raises(RuntimeError):
        db.bajar_compras("2026-11-01", "2026-12-07")


def test_pedidos_viejos_no_se_cruzan(monkeypatch):
    from datetime import datetime, timedelta
    from app.services import dux_boletas as db
    monkeypatch.setattr(db.get_settings(), "dux_token", "x")
    pedidos_llamados = []
    monkeypatch.setattr(db, "bajar_compras", lambda d, h: pedidos_llamados.append(d) or [])
    viejo = (datetime.now() - timedelta(days=40)).strftime("%Y-%m-%d %H:%M:%S")
    assert db.boletas_de([{"id": 1, "creado": viejo, "mandado": viejo}]) == {"disponible": False, "pedidos": {}}
    assert pedidos_llamados == []


def test_dux_que_siempre_pide_esperar_corta_rapido(monkeypatch):
    import pytest
    from app.services import dux_boletas as db
    monkeypatch.setattr(db.get_settings(), "dux_token", "x")
    monkeypatch.setattr(db.time, "sleep", lambda s: None)
    db._cache.clear()
    pedidos = []

    class Resp:
        status_code = 429

    class Cli:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def get(self, *a, **k):
            pedidos.append(1)
            return Resp()

    monkeypatch.setattr(db.httpx, "Client", Cli)
    with pytest.raises(RuntimeError):
        db.bajar_compras("2026-12-01", "2026-12-07")
    assert len(pedidos) == db.MAX_429 + 1


def test_dos_a_la_vez_bajan_una_sola_vez(monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from app.services import dux_boletas as db
    monkeypatch.setattr(db.get_settings(), "dux_token", "x")
    db._cache.clear()
    pedidos = []

    class Resp:
        status_code = 200
        def raise_for_status(self): pass
        def json(self): return {"datos": [{"fecha": "2026-12-01"}], "paginacion": {"hay_mas": False}}

    class Cli:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): pass
        def get(self, *a, **k):
            pedidos.append(1)
            db.time.sleep(0.2)
            return Resp()

    monkeypatch.setattr(db.httpx, "Client", Cli)
    with ThreadPoolExecutor(2) as ex:
        list(ex.map(lambda _: db.bajar_compras("2026-12-01", "2026-12-07"), range(2)))
    assert len(pedidos) == 1
