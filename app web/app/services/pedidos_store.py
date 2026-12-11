"""Pedidos guardados (generado -> mandado -> llego) y foto diaria del stock, en SQLite dentro de DATA_DIR.

Capa aparte: no cambia la cuenta del pedido ni el Excel. Si esto falla, el pedido se genera igual.
"""
import json
import re
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timedelta
from pathlib import Path

from app.core.config import get_settings
from app.services import pendientes_store

_FMT = "%Y-%m-%d %H:%M:%S"
ABIERTOS = ("borrador", "generado", "mandado")
_ESQUEMA = """
CREATE TABLE IF NOT EXISTS pedidos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    sucursal TEXT NOT NULL, proveedor TEXT NOT NULL, modo TEXT NOT NULL DEFAULT '', semana TEXT NOT NULL DEFAULT '',
    estado TEXT NOT NULL, origen TEXT NOT NULL DEFAULT 'web', stock_fecha TEXT NOT NULL DEFAULT '',
    creado TEXT NOT NULL, creado_por TEXT NOT NULL DEFAULT '',
    mandado TEXT, mandado_por TEXT, llego TEXT, llego_por TEXT, cerrado TEXT, nota TEXT NOT NULL DEFAULT '');
CREATE INDEX IF NOT EXISTS pedidos_estado ON pedidos (estado, sucursal, proveedor);
CREATE TABLE IF NOT EXISTS pedido_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    pedido_id INTEGER NOT NULL REFERENCES pedidos(id),
    sku TEXT NOT NULL DEFAULT '', producto TEXT NOT NULL, cantidad REAL NOT NULL, sugerida REAL,
    es_frac INTEGER NOT NULL DEFAULT 0, proveedor_alt TEXT NOT NULL DEFAULT '',
    stock_real REAL, stock_ideal REAL, motivo TEXT NOT NULL DEFAULT '', falto INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS items_pedido ON pedido_items (pedido_id);
CREATE TABLE IF NOT EXISTS stock_diario (
    fecha TEXT NOT NULL, sucursal TEXT NOT NULL, sku TEXT NOT NULL, stock REAL NOT NULL,
    PRIMARY KEY (fecha, sucursal, sku));
CREATE TABLE IF NOT EXISTS ventas_diarias (  -- unidades de Dux tal cual: los X100G en paquetes de 100 g
    fecha TEXT NOT NULL, sucursal TEXT NOT NULL, sku TEXT NOT NULL, cantidad REAL NOT NULL,
    PRIMARY KEY (fecha, sucursal, sku));
CREATE TABLE IF NOT EXISTS planilla_codigos (
    proveedor TEXT NOT NULL, sku TEXT NOT NULL, codigo TEXT NOT NULL, descripcion TEXT NOT NULL DEFAULT '',
    confirmado_por TEXT NOT NULL DEFAULT '', confirmado TEXT NOT NULL,
    estado TEXT NOT NULL DEFAULT 'confirmado', duda TEXT NOT NULL DEFAULT '',
    factor REAL NOT NULL DEFAULT 1,  -- nuestra cantidad x factor = cantidad en la planilla (kilos -> bolsas)
    PRIMARY KEY (proveedor, sku));
CREATE TABLE IF NOT EXISTS resumen_piloto (
    id INTEGER PRIMARY KEY AUTOINCREMENT, sucursal TEXT NOT NULL, creado TEXT NOT NULL,
    texto TEXT NOT NULL DEFAULT '', salteados TEXT NOT NULL DEFAULT '[]', preguntas TEXT NOT NULL DEFAULT '[]');
CREATE TABLE IF NOT EXISTS notas_tati (
    sucursal TEXT NOT NULL, proveedor TEXT NOT NULL,  -- proveedor '' = para el asistente en general
    texto TEXT NOT NULL, actualizado TEXT NOT NULL, por TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (sucursal, proveedor));
CREATE TABLE IF NOT EXISTS ficha_fresco (  -- proveedores frescos: dias 0 = lunes ... 6 = domingo, '' / NULL = falta saberlo
    proveedor TEXT PRIMARY KEY, dias_pide TEXT NOT NULL DEFAULT '', hora_limite TEXT NOT NULL DEFAULT '',
    dias_llega TEXT NOT NULL DEFAULT '', dura_dias INTEGER, actualizado TEXT NOT NULL, por TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS ficha_historial (
    id INTEGER PRIMARY KEY AUTOINCREMENT, proveedor TEXT NOT NULL, cuando TEXT NOT NULL, por TEXT NOT NULL DEFAULT '',
    antes TEXT, despues TEXT);  -- json de la ficha; NULL = no habia / se saco
"""
# Columnas que se suman despues de publicado: CREATE TABLE IF NOT EXISTS no las agrega a una base que ya existe.
# (tabla, columna, tipo, que poner en las filas que ya estaban)
_COLUMNAS = [("pedidos", "reemplaza", "INTEGER", None),  # id del borrador/generado que este pedido reemplazo
             # id en Pendientes del faltante que se mando al segundo proveedor (0 = no hacia falta o ya estaba hecho).
             # Lo que ya habia llegado se marca 0 para no volver a mandarlo.
             ("pedido_items", "pendiente_id", "INTEGER", "UPDATE pedido_items SET pendiente_id = 0 WHERE falto = 1"),
             ("pedido_items", "duda", "TEXT NOT NULL DEFAULT ''", None)]  # pregunta del piloto para Tati


def db_path() -> Path:
    s = get_settings()
    base = Path(s.data_dir) if s.data_dir else Path(__file__).resolve().parents[2]
    return base / "pedidos.sqlite"


@contextmanager
def _db():
    ruta = db_path()
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(ruta, timeout=10)) as c:
        c.row_factory = sqlite3.Row
        c.execute("PRAGMA journal_mode=WAL")
        c.execute("PRAGMA busy_timeout=10000")
        c.executescript(_ESQUEMA)
        for tabla, col, tipo, relleno in _COLUMNAS:
            if col not in {f[1] for f in c.execute(f"PRAGMA table_info({tabla})")}:
                with c:
                    c.execute(f"ALTER TABLE {tabla} ADD COLUMN {col} {tipo}")
                    if relleno:
                        c.execute(relleno)
        if not c.execute("SELECT 1 FROM ficha_historial LIMIT 1").fetchone():
            _cargar_fichas_iniciales(c)
        with c:  # commit al salir, rollback si hay error
            yield c


def _cargar_fichas_iniciales(c: sqlite3.Connection) -> None:
    """Una sola vez (con historial ya no se repite, aunque se saquen todas): solo lo que dijo Tati en /asistente
    el 09/12. Buvas: pide lun y mie, llega mar y jue. Naturalmente: se pide todos los dias (lun a sab)."""
    cuando, por = "2026-12-09 00:00:00", "notas de Tati"
    with c:
        for prov, pide, llega in (("BUVAS", "0,2", "1,3"), ("NATURALMENTE", "0,1,2,3,4,5", "")):
            c.execute("INSERT OR IGNORE INTO ficha_fresco (proveedor, dias_pide, dias_llega, actualizado, por) VALUES (?, ?, ?, ?, ?)",
                      (prov, pide, llega, cuando, por))
            c.execute("INSERT INTO ficha_historial (proveedor, cuando, por, despues) VALUES (?, ?, ?, ?)",
                      (prov, cuando, por, json.dumps({"dias_pide": pide, "hora_limite": "", "dias_llega": llega, "dura_dias": None})))

def _ahora() -> str:
    return datetime.now().strftime(_FMT)


def _num(v) -> float | None:
    try:
        return None if v is None or v == "" else float(v)
    except (TypeError, ValueError):
        return None


def _con_items(c: sqlite3.Connection, filas) -> list[dict]:
    pedidos = [dict(f) for f in filas]
    for p in pedidos:
        p["items"] = [dict(i) for i in c.execute(
            "SELECT * FROM pedido_items WHERE pedido_id = ? ORDER BY producto", (p["id"],))]
    return pedidos


def uno(pedido_id: int) -> dict | None:
    with _db() as c:
        fila = c.execute("SELECT * FROM pedidos WHERE id = ?", (pedido_id,)).fetchone()
        return _con_items(c, [fila])[0] if fila else None


def guardar_generado(sucursal: str, modo: str, semana: str, items: list[dict],
                     quien: str = "", stock_fecha: str = "") -> list[dict]:
    """Un pedido por proveedor. Si ya habia uno generado sin mandar de esa sucursal y proveedor, lo reemplaza."""
    por_prov: dict[str, list[dict]] = {}
    for it in items:
        cant = _num(it.get("qty"))
        if not it.get("product") or not it.get("supplier") or not cant or cant <= 0:
            continue
        por_prov.setdefault(str(it["supplier"]).strip(), []).append(it)
    ahora, ids = _ahora(), []
    with _db() as c:
        for prov, lista in por_prov.items():
            previo = c.execute("SELECT id FROM pedidos WHERE sucursal = ? AND proveedor = ? AND estado IN ('generado', 'borrador')"
                               " ORDER BY estado = 'borrador' DESC, id DESC LIMIT 1", (sucursal, prov)).fetchone()
            c.execute("UPDATE pedidos SET estado = 'reemplazado', cerrado = ? WHERE sucursal = ? AND proveedor = ?"
                      " AND estado IN ('generado', 'borrador')", (ahora, sucursal, prov))
            cur = c.execute(
                "INSERT INTO pedidos (sucursal, proveedor, modo, semana, estado, origen, stock_fecha, creado, creado_por,"
                " reemplaza) VALUES (?, ?, ?, ?, 'generado', 'web', ?, ?, ?, ?)",
                (sucursal, prov, modo, str(semana or ""), stock_fecha, ahora, quien, previo["id"] if previo else None))
            pid = cur.lastrowid
            c.executemany(
                "INSERT INTO pedido_items (pedido_id, sku, producto, cantidad, sugerida, es_frac, proveedor_alt,"
                " stock_real, stock_ideal) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(pid, str(it.get("sku") or "").strip(), str(it["product"]).strip(), _num(it["qty"]),
                  _num(it.get("original_qty")), 1 if it.get("es_frac") else 0,
                  str(it.get("alt_supplier") or "").strip(), _num(it.get("stock_real")), _num(it.get("stock_ideal")))
                 for it in lista])
            ids.append(pid)
        filas = c.execute(f"SELECT * FROM pedidos WHERE id IN ({','.join('?' * len(ids))})", ids) if ids else []
        return _con_items(c, filas)


def guardar_borrador(sucursal: str, semana: str, items: list[dict], stock_fecha: str = "",
                     notas: dict[str, str] | None = None, quien: str = "piloto") -> dict:
    """El piloto deja el pedido preparado, uno por proveedor. Solo reemplaza borradores anteriores:
    si Tati ya genero o mando a ese proveedor en esa sucursal, no se toca y vuelve en 'salteados'.
    Cantidad 0 se guarda: es "no lo pediria", con el porque."""
    notas = {str(k).strip().upper(): str(v).strip() for k, v in (notas or {}).items()}
    por_prov: dict[str, list[dict]] = {}
    for it in items:
        cant = _num(it.get("qty"))
        if not it.get("product") or not it.get("supplier") or cant is None or cant < 0:
            continue
        por_prov.setdefault(str(it["supplier"]).strip(), []).append(it)
    ahora, ids, salteados = _ahora(), [], []
    with _db() as c:
        for prov, lista in por_prov.items():
            abierto = c.execute("SELECT estado FROM pedidos WHERE sucursal = ? AND proveedor = ? AND estado IN ('generado', 'mandado')"
                                " ORDER BY id DESC LIMIT 1", (sucursal, prov)).fetchone()
            if abierto:
                salteados.append({"proveedor": prov, "estado": abierto["estado"]})
                continue
            c.execute("UPDATE pedidos SET estado = 'reemplazado', cerrado = ? WHERE sucursal = ? AND proveedor = ?"
                      " AND estado = 'borrador'", (ahora, sucursal, prov))
            cur = c.execute(
                "INSERT INTO pedidos (sucursal, proveedor, modo, semana, estado, origen, stock_fecha, creado, creado_por, nota)"
                " VALUES (?, ?, 'weekly', ?, 'borrador', 'piloto', ?, ?, ?, ?)",
                (sucursal, prov, str(semana or ""), stock_fecha, ahora, quien, notas.get(prov.upper(), "")))
            pid = cur.lastrowid
            c.executemany(
                "INSERT INTO pedido_items (pedido_id, sku, producto, cantidad, sugerida, es_frac, stock_real, stock_ideal,"
                " motivo, duda) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [(pid, str(it.get("sku") or "").strip(), str(it["product"]).strip(), _num(it["qty"]),
                  _num(it.get("original_qty")), 1 if it.get("es_frac") else 0, _num(it.get("stock_real")),
                  _num(it.get("stock_ideal")), str(it.get("motivo") or "").strip(), str(it.get("duda") or "").strip())
                 for it in lista])
            ids.append(pid)
        filas = c.execute(f"SELECT * FROM pedidos WHERE id IN ({','.join('?' * len(ids))})", ids) if ids else []
        return {"pedidos": _con_items(c, filas), "salteados": salteados}


def borradores(sucursal: str, dias: int = 7) -> list[dict]:
    """Lo que preparo el piloto y Tati todavia no genero (los de mas de una semana ya no sirven)."""
    desde = (datetime.now() - timedelta(days=dias)).strftime(_FMT)
    with _db() as c:
        filas = c.execute("SELECT * FROM pedidos WHERE estado = 'borrador' AND sucursal = ? AND creado >= ? ORDER BY proveedor",
                          (sucursal, desde))
        return _con_items(c, filas)


def guardar_resumen(sucursal: str, texto: str, salteados: list[dict], preguntas: list[str]) -> None:
    """Lo que el piloto le cuenta a Tati de su repaso: que preparo, que salteo y por que, que le pregunta."""
    sal = [{"proveedor": str(s.get("proveedor") or "").strip(), "porque": str(s.get("porque") or "").strip()}
           for s in salteados if str(s.get("proveedor") or "").strip()]
    pre = [str(p).strip() for p in preguntas if str(p).strip()]
    with _db() as c:
        c.execute("INSERT INTO resumen_piloto (sucursal, creado, texto, salteados, preguntas) VALUES (?, ?, ?, ?, ?)",
                  (sucursal, _ahora(), texto.strip(), json.dumps(sal, ensure_ascii=False), json.dumps(pre, ensure_ascii=False)))


def asistente(sucursal: str, dias: int = 7) -> dict:
    """La pagina 'Lo que preparo el asistente': ultimo resumen, lo que preparo (y si Tati ya lo genero) y sus notas."""
    desde = (datetime.now() - timedelta(days=dias)).strftime(_FMT)
    with _db() as c:
        r = c.execute("SELECT * FROM resumen_piloto WHERE sucursal = ? AND creado >= ? ORDER BY id DESC LIMIT 1",
                      (sucursal, desde)).fetchone()
        resumen = None
        if r:
            resumen = dict(r)
            resumen["salteados"] = json.loads(r["salteados"])
            resumen["preguntas"] = json.loads(r["preguntas"])
        # Borradores sin tocar y los que Tati ya genero (quedan 'reemplazado' y el generado apunta con reemplaza).
        # Si hay varios del mismo proveedor (el piloto subio dos veces), queda el ultimo.
        filas = c.execute(
            "SELECT p.*, (SELECT g.estado FROM pedidos g WHERE g.reemplaza = p.id AND g.origen = 'web' ORDER BY g.id DESC LIMIT 1)"
            " AS generado_estado FROM pedidos p WHERE p.origen = 'piloto' AND p.sucursal = ? AND p.creado >= ?"
            " AND (p.estado = 'borrador' OR (p.estado = 'reemplazado' AND EXISTS"
            " (SELECT 1 FROM pedidos g WHERE g.reemplaza = p.id AND g.origen = 'web'))) ORDER BY p.proveedor, p.id DESC",
            (sucursal, desde))
        preparados, vistos = [], set()
        for p in _con_items(c, filas):
            if p["proveedor"].upper() not in vistos:
                vistos.add(p["proveedor"].upper())
                preparados.append(p)
        notas = [dict(n) for n in c.execute("SELECT * FROM notas_tati WHERE sucursal = ? ORDER BY proveedor", (sucursal,))]
    return {"resumen": resumen, "preparados": preparados, "notas": notas}


def guardar_nota(sucursal: str, proveedor: str, texto: str, quien: str) -> dict:
    """Lo que Tati le dice al asistente de un proveedor. Queda la ultima; vacia = la borra. El piloto la lee el lunes."""
    proveedor, texto = proveedor.strip().upper(), texto.strip()
    with _db() as c:
        if not texto:
            c.execute("DELETE FROM notas_tati WHERE sucursal = ? AND proveedor = ?", (sucursal, proveedor))
            return {"sucursal": sucursal, "proveedor": proveedor, "texto": "", "actualizado": _ahora(), "por": quien}
        c.execute("INSERT OR REPLACE INTO notas_tati (sucursal, proveedor, texto, actualizado, por) VALUES (?, ?, ?, ?, ?)",
                  (sucursal, proveedor, texto, _ahora(), quien))
        return dict(c.execute("SELECT * FROM notas_tati WHERE sucursal = ? AND proveedor = ?", (sucursal, proveedor)).fetchone())


def notas(sucursal: str | None = None) -> list[dict]:
    filtro, args = ("WHERE sucursal = ?", (sucursal,)) if sucursal else ("", ())
    with _db() as c:
        return [dict(n) for n in c.execute(f"SELECT * FROM notas_tati {filtro} ORDER BY sucursal, proveedor", args)]


def listar(sucursal: str | None = None, dias_cerrados: int = 14) -> dict:
    """Abiertos (generado, mandado) y los que llegaron en los ultimos dias."""
    desde = (datetime.now() - timedelta(days=dias_cerrados)).strftime(_FMT)
    filtro, args = ("AND sucursal = ?", [sucursal]) if sucursal else ("", [])
    with _db() as c:
        abiertos = c.execute(f"SELECT * FROM pedidos WHERE estado IN ('generado', 'mandado') {filtro}"
                             " ORDER BY creado DESC", args)
        abiertos = _con_items(c, abiertos)
        llegados = c.execute(f"SELECT * FROM pedidos WHERE estado = 'llego' AND llego >= ? {filtro}"
                             " ORDER BY llego DESC LIMIT 50", [desde, *args])
        llegados = _con_items(c, llegados)
    return {"generados": [p for p in abiertos if p["estado"] == "generado"],
            "mandados": [p for p in abiertos if p["estado"] == "mandado"],
            "llegados": llegados}


class YaCambio(Exception):
    """Otra persona ya lo marco (otra pestana u otro celular): no se pisa lo que eligio."""


def _cambiar(c: sqlite3.Connection, sql: str, args: tuple, pedido_id: int) -> bool:
    """False si el pedido no existe; YaCambio si existe pero ya no estaba en el estado esperado."""
    if c.execute(sql, args).rowcount:
        return True
    if c.execute("SELECT 1 FROM pedidos WHERE id = ?", (pedido_id,)).fetchone():
        raise YaCambio
    return False


def marcar_mandado(pedido_id: int, quien: str) -> dict | None:
    with _db() as c:
        _cambiar(c, "UPDATE pedidos SET estado = 'mandado', mandado = ?, mandado_por = ? WHERE id = ? AND estado = 'generado'",
                 (_ahora(), quien, pedido_id), pedido_id)
    return uno(pedido_id)


def descartar(pedido_id: int, quien: str) -> dict | None:
    """'No lo mande': sale de la lista sin contar faltantes."""
    with _db() as c:
        _cambiar(c, "UPDATE pedidos SET estado = 'descartado', cerrado = ?, nota = ? WHERE id = ? AND estado IN ('generado', 'mandado')",
                 (_ahora(), f"descartado por {quien}", pedido_id), pedido_id)
    return uno(pedido_id)


def marcar_llego(pedido_id: int, quien: str, faltaron: list[int]) -> tuple[dict | None, list[dict]]:
    """Lo que no vino queda marcado. Si tiene segundo proveedor, va a Pendientes para pedirselo a ese."""
    with _db() as c:
        existe = _cambiar(c, "UPDATE pedidos SET estado = 'llego', llego = ?, llego_por = ? WHERE id = ? AND estado = 'mandado'",
                          (_ahora(), quien, pedido_id), pedido_id)
        ids = [int(i) for i in faltaron]
        if existe and ids:
            c.execute(f"UPDATE pedido_items SET falto = 1 WHERE pedido_id = ? AND id IN ({','.join('?' * len(ids))})",
                      [pedido_id, *ids])
    return uno(pedido_id), (mandar_faltantes(pedido_id) if existe else [])


def mandar_faltantes(pedido_id: int | None = None) -> list[dict]:
    """Pasa a Pendientes los faltantes que todavia no se pasaron. Se puede repetir: si la app se corto a mitad
    (Pendientes es otra base), la proxima vez termina lo que falto sin duplicar."""
    filtro, args = ("AND p.id = ?", [pedido_id]) if pedido_id else ("", [])
    with _db() as c:
        faltan = [dict(r) for r in c.execute(
            "SELECT i.id, i.producto, i.proveedor_alt, p.proveedor, p.sucursal FROM pedido_items i"
            f" JOIN pedidos p ON p.id = i.pedido_id WHERE p.estado = 'llego' AND i.falto = 1 AND i.pendiente_id IS NULL {filtro}",
            args)]
    nuevos = []
    for it in faltan:
        alt = it["proveedor_alt"]
        pid = 0
        if alt and alt.upper() != it["proveedor"].upper():
            item, _ = pendientes_store.crear(f"{it['producto']}: no vino de {it['proveedor']}, pedirselo a {alt}",
                                             "faltantes", it["sucursal"], "pedidos")
            nuevos.append(item)
            pid = item["id"]
        with _db() as c:
            c.execute("UPDATE pedido_items SET pendiente_id = ? WHERE id = ?", (pid, it["id"]))
    return nuevos


def faltaron_hace_poco(sucursal: str, dias: int = 21) -> list[dict]:
    """Para el cartel 'falto la vez pasada': solo aviso, no suma cantidades."""
    desde = (datetime.now() - timedelta(days=dias)).strftime(_FMT)
    with _db() as c:
        filas = c.execute(
            "SELECT i.producto, i.sku, p.proveedor, p.llego FROM pedido_items i JOIN pedidos p ON p.id = i.pedido_id"
            " WHERE p.sucursal = ? AND p.estado = 'llego' AND p.llego >= ? AND i.falto = 1 ORDER BY p.llego DESC",
            (sucursal, desde)).fetchall()
    vistos, out = set(), []
    for f in filas:
        if f["producto"] not in vistos:
            vistos.add(f["producto"])
            out.append(dict(f))
    return out


def guardar_stock_diario(filas: list[tuple[str, str, float]], fecha: str | None = None) -> int:
    """filas = (sucursal, sku, stock). Una foto por dia: si se actualiza dos veces, queda la ultima."""
    fecha = fecha or datetime.now().strftime("%Y-%m-%d")
    with _db() as c:
        c.executemany("INSERT OR REPLACE INTO stock_diario (fecha, sucursal, sku, stock) VALUES (?, ?, ?, ?)",
                      [(fecha, suc, str(sku).strip(), float(st)) for suc, sku, st in filas if str(sku).strip()])
    return len(filas)


def ultima_venta_diaria() -> str:
    """Ultimo dia con ventas guardadas (AAAA-MM-DD) o '' si todavia no hay."""
    with _db() as c:
        return c.execute("SELECT MAX(fecha) FROM ventas_diarias").fetchone()[0] or ""


def guardar_ventas_diarias(desde: str, hasta: str, ventas: dict[tuple[str, str, str], float]) -> int:
    """ventas = {(fecha, sucursal, sku): cantidad} de una descarga COMPLETA entre desde y hasta.
    Se borran esos dias y se ponen los nuevos: Dux a veces carga una venta con fecha de dias anteriores."""
    with _db() as c:
        c.execute("DELETE FROM ventas_diarias WHERE fecha BETWEEN ? AND ?", (desde, hasta))
        c.executemany("INSERT INTO ventas_diarias (fecha, sucursal, sku, cantidad) VALUES (?, ?, ?, ?)",
                      [(f, suc, sku, ctd) for (f, suc, sku), ctd in ventas.items()])
    return len(ventas)


def limpiar_viejos(dias: int) -> int:
    """Borra ventas y fotos de stock de mas de `dias` dias, para que la base no crezca sin fin."""
    tope = (datetime.now() - timedelta(days=dias)).strftime("%Y-%m-%d")
    with _db() as c:
        return (c.execute("DELETE FROM ventas_diarias WHERE fecha < ?", (tope,)).rowcount
                + c.execute("DELETE FROM stock_diario WHERE fecha < ?", (tope,)).rowcount)


def codigos_planilla(proveedor: str, solo_confirmados: bool = False) -> dict[str, dict]:
    """{sku: {codigo, descripcion, estado, duda, ...}}. codigo '' = el distribuidor no lo tiene.
    estado 'propuesto' = lo unio la IA y falta el OK de una persona; 'confirmado' = una persona dijo que si."""
    filtro = " AND estado = 'confirmado'" if solo_confirmados else ""
    with _db() as c:
        return {f["sku"]: dict(f) for f in c.execute(f"SELECT * FROM planilla_codigos WHERE proveedor = ?{filtro}", (proveedor,))}


def unir_planilla(proveedor: str, sku: str, codigo: str, descripcion: str, quien: str) -> None:
    """Una persona eligio. Si eligio lo mismo que propuso la IA, queda la cuenta de bolsas que habia puesto."""
    with _db() as c:
        antes = c.execute("SELECT codigo, factor FROM planilla_codigos WHERE proveedor = ? AND sku = ?",
                          (proveedor, sku.strip())).fetchone()
        factor = antes["factor"] if antes and antes["codigo"] == codigo.strip() else 1
        c.execute("INSERT OR REPLACE INTO planilla_codigos (proveedor, sku, codigo, descripcion, confirmado_por, confirmado,"
                  " estado, duda, factor) VALUES (?, ?, ?, ?, ?, ?, 'confirmado', '', ?)",
                  (proveedor, sku.strip(), codigo.strip(), descripcion, quien, _ahora(), factor))


def proponer_planilla(proveedor: str, propuestas: list[dict], quien: str) -> int:
    """La IA propone; nunca pisa lo que ya confirmo una persona."""
    with _db() as c:
        antes = c.total_changes
        c.executemany(
            "INSERT INTO planilla_codigos (proveedor, sku, codigo, descripcion, confirmado_por, confirmado, estado, duda, factor)"
            " VALUES (?, ?, ?, ?, ?, ?, 'propuesto', ?, ?) ON CONFLICT (proveedor, sku) DO UPDATE SET codigo = excluded.codigo,"
            " descripcion = excluded.descripcion, confirmado_por = excluded.confirmado_por, confirmado = excluded.confirmado,"
            " duda = excluded.duda, factor = excluded.factor WHERE planilla_codigos.estado = 'propuesto'",
            [(proveedor, str(p["sku"]).strip(), str(p.get("codigo") or "").strip(), p.get("descripcion", ""), quien, _ahora(),
              str(p.get("duda") or "").strip(), float(p.get("factor") or 1)) for p in propuestas])
        return c.total_changes - antes


def confirmar_seguros_planilla(proveedor: str, quien: str) -> int:
    """El boton 'Estan bien': confirma lo propuesto sin duda. Las dudas se eligen una por una."""
    with _db() as c:
        return c.execute("UPDATE planilla_codigos SET estado = 'confirmado', confirmado_por = ?, confirmado = ?"
                         " WHERE proveedor = ? AND estado = 'propuesto' AND duda = ''", (quien, _ahora(), proveedor)).rowcount


def olvidar_planilla(proveedor: str, sku: str) -> None:
    with _db() as c:
        c.execute("DELETE FROM planilla_codigos WHERE proveedor = ? AND sku = ?", (proveedor, sku.strip()))


# --- Ficha de proveedores frescos (pantalla Calibrar). Solo se guarda: todavia no cambia ningun pedido. ---

_HORA = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")


def _ficha_json(f) -> str | None:
    return json.dumps({k: f[k] for k in ("dias_pide", "hora_limite", "dias_llega", "dura_dias")}, ensure_ascii=False) if f else None


def _dias(dias) -> str:
    return ",".join(str(d) for d in sorted({int(d) for d in dias if 0 <= int(d) <= 6}))


def fichas() -> list[dict]:
    with _db() as c:
        return [dict(f) for f in c.execute("SELECT * FROM ficha_fresco ORDER BY proveedor")]


def guardar_ficha(proveedor: str, dias_pide: list[int], hora_limite: str, dias_llega: list[int],
                  dura_dias: int | None, quien: str) -> dict:
    """Crea o cambia la ficha. Cada cambio queda en el historial (quien, cuando, como estaba y como quedo)."""
    proveedor, hora_limite = proveedor.strip().upper(), hora_limite.strip()
    if not proveedor:
        raise ValueError("Falta el proveedor")
    if hora_limite and not _HORA.match(hora_limite):
        raise ValueError("La hora va como 12:00")
    if dura_dias is not None and not 1 <= dura_dias <= 90:
        raise ValueError("Cuantos dias dura: entre 1 y 90")
    nueva = {"dias_pide": _dias(dias_pide), "hora_limite": hora_limite, "dias_llega": _dias(dias_llega), "dura_dias": dura_dias}
    with _db() as c:
        antes = c.execute("SELECT * FROM ficha_fresco WHERE proveedor = ?", (proveedor,)).fetchone()
        if antes and _ficha_json(antes) == _ficha_json(nueva):
            return dict(antes)  # sin cambios: no se ensucia el historial
        ahora = _ahora()
        c.execute("INSERT OR REPLACE INTO ficha_fresco (proveedor, dias_pide, hora_limite, dias_llega, dura_dias, actualizado, por)"
                  " VALUES (?, ?, ?, ?, ?, ?, ?)", (proveedor, *nueva.values(), ahora, quien))
        c.execute("INSERT INTO ficha_historial (proveedor, cuando, por, antes, despues) VALUES (?, ?, ?, ?, ?)",
                  (proveedor, ahora, quien, _ficha_json(antes), _ficha_json(nueva)))
        return dict(c.execute("SELECT * FROM ficha_fresco WHERE proveedor = ?", (proveedor,)).fetchone())


def sacar_ficha(proveedor: str, quien: str) -> bool:
    """Deja de ser fresco: vuelve a pedirse como siempre. Queda anotado en el historial."""
    proveedor = proveedor.strip().upper()
    with _db() as c:
        antes = c.execute("SELECT * FROM ficha_fresco WHERE proveedor = ?", (proveedor,)).fetchone()
        if not antes:
            return False
        c.execute("DELETE FROM ficha_fresco WHERE proveedor = ?", (proveedor,))
        c.execute("INSERT INTO ficha_historial (proveedor, cuando, por, antes, despues) VALUES (?, ?, ?, ?, NULL)",
                  (proveedor, _ahora(), quien, _ficha_json(antes)))
        return True


def historial_fichas(limite: int = 30) -> list[dict]:
    with _db() as c:
        filas = c.execute("SELECT * FROM ficha_historial ORDER BY id DESC LIMIT ?", (limite,))
        return [{**dict(f), "antes": json.loads(f["antes"]) if f["antes"] else None,
                 "despues": json.loads(f["despues"]) if f["despues"] else None} for f in filas]
