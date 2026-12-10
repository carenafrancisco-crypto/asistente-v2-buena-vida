from datetime import datetime, timedelta

import httpx
import pytest

from app.core.config import get_settings
from app.services import dux_sync_service as sync
from app.services import pedidos_store as store


@pytest.fixture(autouse=True)
def base_temporal(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "data_dir", str(tmp_path))
    monkeypatch.setattr(sync.time, "sleep", lambda s: None)


def _filas():
    with store._db() as c:
        return {(f["fecha"], f["sucursal"], f["sku"]): f["cantidad"] for f in c.execute("SELECT * FROM ventas_diarias")}


def test_guardar_reemplaza_solo_los_dias_bajados():
    store.guardar_ventas_diarias("2026-12-01", "2026-12-02", {("2026-12-01", "san-jorge", "1"): 2, ("2026-12-02", "san-jorge", "1"): 5})
    store.guardar_ventas_diarias("2026-12-02", "2026-12-03", {("2026-12-03", "el-trebol", "9"): 1})
    assert _filas() == {("2026-12-01", "san-jorge", "1"): 2, ("2026-12-03", "el-trebol", "9"): 1}
    assert store.ultima_venta_diaria() == "2026-12-03"


def test_limpiar_borra_ventas_y_stock_viejos():
    viejo = (datetime.now() - timedelta(days=200)).strftime("%Y-%m-%d")
    hoy = datetime.now().strftime("%Y-%m-%d")
    store.guardar_ventas_diarias(viejo, hoy, {(viejo, "san-jorge", "1"): 1, (hoy, "san-jorge", "1"): 3})
    store.guardar_stock_diario([("san-jorge", "1", 4)], fecha=viejo)
    store.guardar_stock_diario([("san-jorge", "1", 7)])
    assert store.limpiar_viejos(180) == 2
    assert _filas() == {(hoy, "san-jorge", "1"): 3}


def _factura(fecha, *renglones, anulada=False):
    return {"fecha": fecha, "anulada": anulada, "detalles": [{"cod_item": c, "ctd": q} for c, q in renglones]}


class _Cliente:
    """Dux falso: 2 paginas para la sucursal 1, un 400 suelto, nada en las otras."""

    def __init__(self, paginas, **kw):
        self.paginas, self.llamadas = paginas, 0

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get(self, url, params):
        self.llamadas += 1
        clave = (params["id_sucursal"], params["offset"])
        if clave == (1, 50) and self.llamadas == 2:
            return httpx.Response(400, request=httpx.Request("GET", url))
        datos, total = self.paginas.get(clave, ([], 0 if params["id_sucursal"] != 1 else 51))
        return httpx.Response(200, json={"paginacion": {"total": total}, "datos": datos}, request=httpx.Request("GET", url))


def test_bajar_ventas_suma_por_dia_y_saltea_anuladas(monkeypatch):
    pase = {**_factura("2026-12-07", ("A", 40)), "apellido_razon_soc": "BUENA VIDA EL TREBOL"}
    tati = {**_factura("2026-12-07", ("B", 1)), "apellido_razon_soc": "TATIANA CANETI"}
    paginas = {(1, 0): ([_factura("2026-12-07", ("A", 1), ("B", 1.5)), _factura("2026-12-07", ("A", 2)),
                         _factura("2026-12-07", ("A", 9), anulada=True), pase, tati], 51),
               (1, 50): ([_factura("2026-12-08", ("A", 1), ("", 4))], 51)}
    monkeypatch.setattr(sync.httpx, "Client", lambda **kw: _Cliente(paginas, **kw))
    ventas = sync._bajar_ventas(get_settings(), "2026-12-07", "2026-12-08", None)
    assert ventas == {("2026-12-07", "san-jorge", "A"): 3, ("2026-12-07", "san-jorge", "B"): 2.5,
                      ("2026-12-08", "san-jorge", "A"): 1}


def test_si_dux_falla_quedan_las_ventas_que_habia(monkeypatch):
    hoy = datetime.now().strftime("%Y-%m-%d")
    store.guardar_ventas_diarias(hoy, hoy, {(hoy, "san-jorge", "1"): 3})

    def roto(*a, **kw):
        raise RuntimeError("Dux no devolvio las ventas")
    monkeypatch.setattr(sync, "_bajar_ventas", roto)
    log = []
    sync._ventas_diarias(get_settings(), log.append, None)
    assert _filas() == {(hoy, "san-jorge", "1"): 3}
    assert "No se pudieron bajar las ventas" in log[-1]
