"""Lista de pendientes (Alexa, bot de Telegram) en SQLite dentro de DATA_DIR."""
import re
import sqlite3
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path

from app.core.config import get_settings

REPETIDO_SEG = 120  # mismo texto/lista/sucursal abierto hace menos de esto = reintento, no se duplica
_FMT = "%Y-%m-%d %H:%M:%S"
_ESQUEMA = """CREATE TABLE IF NOT EXISTS pendientes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    texto TEXT NOT NULL, frase TEXT NOT NULL DEFAULT '', lista TEXT NOT NULL, sucursal TEXT NOT NULL, origen TEXT NOT NULL,
    creado TEXT NOT NULL, estado TEXT NOT NULL DEFAULT 'abierto',
    cerrado_por TEXT, cerrado TEXT)"""
# fecha = dia del hecho si no es hoy; revisar = el bot no encontro el producto exacto en la planilla
# llevo = dueno que se lo llevo (retiros); sku/producto = producto de la planilla (= Dux) elegido a mano
_COLUMNAS_NUEVAS = {"quien": "TEXT NOT NULL DEFAULT ''", "fecha": "TEXT NOT NULL DEFAULT ''",
                    "revisar": "INTEGER NOT NULL DEFAULT 0", "llevo": "TEXT NOT NULL DEFAULT ''",
                    "sku": "TEXT NOT NULL DEFAULT ''", "producto": "TEXT NOT NULL DEFAULT ''"}
_DUENOS = """CREATE TABLE duenos (id INTEGER PRIMARY KEY AUTOINCREMENT, nombre TEXT NOT NULL, sucursal TEXT NOT NULL)"""
_DUENOS_INICIALES = (("Tati", "san-jorge"), ("Fran", "san-jorge"), ("Mela", "el-trebol"))  # Francisco 12/12
# lo que dijeron (normalizado, sin cantidad) -> producto elegido a mano; el buscador lo devuelve primero
_APRENDIDOS = """CREATE TABLE IF NOT EXISTS aprendidos (dicho TEXT PRIMARY KEY, sku TEXT NOT NULL, nombre TEXT NOT NULL,
    creado TEXT NOT NULL)"""
_CANTIDAD = re.compile(r"^\d+(?:[.,]\d+)?\s*(?:g|gr|grs|gramos|kg|kgs|kilo|kilos|k|cc|ml|l|lt|litro|litros|u|unidades)?\s+", re.I)
INTERNAS = ("retiros", "vencidos")  # solo se ven pidiendolas: Alexa y la lista general no las leen


def db_path() -> Path:
    s = get_settings()
    base = Path(s.data_dir) if s.data_dir else Path(__file__).resolve().parents[2]
    return base / "pendientes.sqlite"


def _conectar() -> sqlite3.Connection:
    c = sqlite3.connect(db_path())
    c.row_factory = sqlite3.Row
    if _falta_preparar(c):  # bases viejas del servidor: una sola conexion prepara, las demas esperan y ven lo hecho
        c.execute("BEGIN IMMEDIATE")
        c.execute(_ESQUEMA)
        hay = {f["name"] for f in c.execute("PRAGMA table_info(pendientes)")}
        for col, tipo in _COLUMNAS_NUEVAS.items():
            if col not in hay:
                c.execute(f"ALTER TABLE pendientes ADD COLUMN {col} {tipo}")
        if not c.execute("SELECT 1 FROM sqlite_master WHERE name = 'duenos'").fetchone():  # solo al crearla: borrar todos vale
            c.execute(_DUENOS)
            c.executemany("INSERT INTO duenos (nombre, sucursal) VALUES (?, ?)", _DUENOS_INICIALES)
        c.execute(_APRENDIDOS)
        c.commit()  # que crear() pueda abrir su BEGIN IMMEDIATE
    return c


def _falta_preparar(c: sqlite3.Connection) -> bool:
    tablas = {f["name"] for f in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if not {"pendientes", "duenos", "aprendidos"} <= tablas:
        return True
    hay = {f["name"] for f in c.execute("PRAGMA table_info(pendientes)")}
    return not set(_COLUMNAS_NUEVAS) <= hay


def normalizar(frase: str) -> str:
    s = unicodedata.normalize("NFKD", frase or "")
    s = "".join(ch for ch in s if not unicodedata.combining(ch)).lower()
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", s).split())


def dicho(texto: str) -> str:
    """'2 Pan murke con lino' -> 'pan murke con lino' (lo que se aprende y se busca)."""
    return normalizar(_CANTIDAD.sub("", " ".join((texto or "").split()), count=1))


def _dueno_de(c: sqlite3.Connection, quien: str, sucursal: str) -> str:
    """Si quien anoto es dueno de esa sucursal ('Francisco Carena' ~ 'Fran'), su nombre de dueno."""
    primero = (normalizar(quien).split() or [""])[0]
    if not primero:
        return ""
    for d in c.execute("SELECT nombre FROM duenos WHERE sucursal = ? ORDER BY id", (sucursal,)):
        n = normalizar(d["nombre"])
        if n and primero.startswith(n):  # "francisco" ~ "fran"; un nombre corto ("t") no alcanza
            return d["nombre"]
    return ""


def _uno(c: sqlite3.Connection, item_id: int) -> dict | None:
    fila = c.execute("SELECT * FROM pendientes WHERE id = ?", (item_id,)).fetchone()
    return dict(fila) if fila else None


def crear(texto: str, lista: str, sucursal: str, origen: str, frase: str = "", quien: str = "",
          fecha: str = "", revisar: bool = False, sku: str = "", producto: str = "",
          llevo: str | None = None) -> tuple[dict, bool]:
    """frase = lo que dijeron tal cual (texto es la version limpia). Dos personas distintas no se pisan.
    sku/producto = lo que el bot encontro en la planilla. llevo None = se deduce del nombre de quien anoto;
    "" = no es dueno (el bot sabe el rol: un empleado "Franco" no es "Fran")."""
    ahora = datetime.now()
    desde = (ahora - timedelta(seconds=REPETIDO_SEG)).strftime(_FMT)
    with _conectar() as c:
        c.execute("BEGIN IMMEDIATE")  # Alexa y el bot a la vez: el segundo espera y ve el primero, no lo duplica
        fila = c.execute(
            "SELECT id FROM pendientes WHERE texto = ? AND lista = ? AND sucursal = ? AND quien = ? AND estado = 'abierto'"
            " AND creado >= ? ORDER BY id DESC LIMIT 1", (texto, lista, sucursal, quien, desde)).fetchone()
        if fila:
            return _uno(c, fila["id"]), False
        if lista != "retiros":
            llevo = ""
        elif llevo is None:
            llevo = _dueno_de(c, quien, sucursal)
        if lista not in INTERNAS or not (sku and producto):
            sku = producto = ""
        if lista in INTERNAS:  # elegido antes por una persona (lo dicho o el nombre de la planilla): manda eso
            fila = c.execute("SELECT sku, nombre FROM aprendidos WHERE dicho = ?", (dicho(texto),)).fetchone()
            if fila:
                sku, producto = fila["sku"], fila["nombre"]
        if sku:
            revisar = False
        cur = c.execute("INSERT INTO pendientes (texto, frase, lista, sucursal, origen, creado, quien, fecha, revisar, llevo,"
                        " sku, producto) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (texto, frase, lista, sucursal, origen, ahora.strftime(_FMT), quien, fecha, int(revisar), llevo,
                         sku, producto))
        return _uno(c, cur.lastrowid), True


def listar(lista: str | None = None, sucursal: str | None = None, estado: str = "abierto",
           limite: int = 50) -> tuple[list[dict], int]:
    donde, args = ["estado = ?"], [estado]
    if lista:
        donde.append("lista = ?"); args.append(lista)
    else:
        donde.append(f"lista NOT IN ({','.join('?' * len(INTERNAS))})"); args.extend(INTERNAS)
    if sucursal:
        donde.append("sucursal = ?"); args.append(sucursal)
    filtro = " AND ".join(donde)
    with _conectar() as c:
        total = c.execute(f"SELECT COUNT(*) FROM pendientes WHERE {filtro}", args).fetchone()[0]
        filas = c.execute(f"SELECT * FROM pendientes WHERE {filtro} ORDER BY id DESC LIMIT ?",
                          [*args, limite]).fetchall()
    return [dict(f) for f in filas], total


def cerrar(item_id: int, quien: str) -> dict | None:
    with _conectar() as c:
        cur = c.execute("UPDATE pendientes SET estado = 'hecho', cerrado_por = ?, cerrado = ? WHERE id = ?",
                        (quien, datetime.now().strftime(_FMT), item_id))
        return _uno(c, item_id) if cur.rowcount else None


def editar(item_id: int, **cambios: str) -> dict | None:
    """Corrige en el lugar (texto, lista, sucursal, fecha, revisar, llevo, sku, producto). None si no existe."""
    cambios = {k: v for k, v in cambios.items()
               if k in ("texto", "lista", "sucursal", "fecha", "revisar", "llevo", "sku", "producto") and v is not None}
    with _conectar() as c:
        if cambios.get("sku") and cambios.get("texto"):  # el bot corrigio el producto: lo elegido por una persona manda
            fila = c.execute("SELECT sku, nombre FROM aprendidos WHERE dicho = ?", (dicho(cambios["texto"]),)).fetchone()
            if fila:
                cambios.update(sku=fila["sku"], producto=fila["nombre"], revisar=0)
        if cambios:
            c.execute(f"UPDATE pendientes SET {', '.join(f'{k} = ?' for k in cambios)} WHERE id = ?",
                      [*cambios.values(), item_id])
        return _uno(c, item_id)


def anular(item_id: int) -> dict | None:
    """Deshacer del bot: queda 'anulado', distinto de hecho/cargado (el piloto no lo cuenta)."""
    with _conectar() as c:
        cur = c.execute("UPDATE pendientes SET estado = 'anulado' WHERE id = ?", (item_id,))
        return _uno(c, item_id) if cur.rowcount else None


def elegir_producto(item_id: int, sku: str, nombre: str) -> dict | None:
    """El usuario dice que producto es: queda en el renglon y se aprende para la proxima."""
    with _conectar() as c:
        item = _uno(c, item_id)
        if not item:
            return None
        c.execute("UPDATE pendientes SET sku = ?, producto = ?, revisar = 0 WHERE id = ?", (sku, nombre, item_id))
        # lo que dijeron y el nombre de la planilla: asi el bot lo reconoce y el renglon nuevo ya trae el codigo.
        # Si el texto ya era un nombre de la planilla (el bot lo reconocio solo), no se pisa ese nombre con otro codigo.
        # Si el texto ya es el nombre de la planilla que habia (lo encontro el bot), ese nombre no se aprende con otro codigo.
        claves = {normalizar(nombre)}
        if (item["revisar"] or item["sku"]) and dicho(item["texto"]) != normalizar(item["producto"]):
            claves.add(dicho(item["texto"]))
        for clave in claves - {""}:
            c.execute("INSERT INTO aprendidos (dicho, sku, nombre, creado) VALUES (?, ?, ?, ?) ON CONFLICT(dicho) DO UPDATE"
                      " SET sku = excluded.sku, nombre = excluded.nombre, creado = excluded.creado",
                      (clave, sku, nombre, datetime.now().strftime(_FMT)))
        return _uno(c, item_id)


def aprendido(q: str) -> dict | None:
    """Producto aprendido para lo que dijeron (con o sin cantidad adelante)."""
    clave = dicho(q)
    if not clave:
        return None
    with _conectar() as c:
        fila = c.execute("SELECT sku, nombre FROM aprendidos WHERE dicho = ?", (clave,)).fetchone()
    return dict(fila) if fila else None


def duenos() -> list[dict]:
    with _conectar() as c:
        return [dict(f) for f in c.execute("SELECT * FROM duenos ORDER BY sucursal DESC, id")]


def agregar_dueno(nombre: str, sucursal: str) -> dict:
    with _conectar() as c:
        cur = c.execute("INSERT INTO duenos (nombre, sucursal) VALUES (?, ?)", (nombre, sucursal))
        return dict(c.execute("SELECT * FROM duenos WHERE id = ?", (cur.lastrowid,)).fetchone())


def sacar_dueno(dueno_id: int) -> bool:
    with _conectar() as c:
        return c.execute("DELETE FROM duenos WHERE id = ?", (dueno_id,)).rowcount > 0
