"""Lista de pendientes (Alexa, bot de Telegram) en SQLite dentro de DATA_DIR."""
import sqlite3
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
_COLUMNAS_NUEVAS = {"quien": "TEXT NOT NULL DEFAULT ''", "fecha": "TEXT NOT NULL DEFAULT ''",
                    "revisar": "INTEGER NOT NULL DEFAULT 0"}
INTERNAS = ("retiros", "vencidos")  # solo se ven pidiendolas: Alexa y la lista general no las leen


def db_path() -> Path:
    s = get_settings()
    base = Path(s.data_dir) if s.data_dir else Path(__file__).resolve().parents[2]
    return base / "pendientes.sqlite"


def _conectar() -> sqlite3.Connection:
    c = sqlite3.connect(db_path())
    c.row_factory = sqlite3.Row
    c.execute(_ESQUEMA)
    hay = {f["name"] for f in c.execute("PRAGMA table_info(pendientes)")}
    for col, tipo in _COLUMNAS_NUEVAS.items():  # bases viejas del servidor
        if col not in hay:
            c.execute(f"ALTER TABLE pendientes ADD COLUMN {col} {tipo}")
    return c


def _uno(c: sqlite3.Connection, item_id: int) -> dict | None:
    fila = c.execute("SELECT * FROM pendientes WHERE id = ?", (item_id,)).fetchone()
    return dict(fila) if fila else None


def crear(texto: str, lista: str, sucursal: str, origen: str, frase: str = "", quien: str = "",
          fecha: str = "", revisar: bool = False) -> tuple[dict, bool]:
    """frase = lo que dijeron tal cual (texto es la version limpia). Dos personas distintas no se pisan."""
    ahora = datetime.now()
    desde = (ahora - timedelta(seconds=REPETIDO_SEG)).strftime(_FMT)
    with _conectar() as c:
        c.execute("BEGIN IMMEDIATE")  # Alexa y el bot a la vez: el segundo espera y ve el primero, no lo duplica
        fila = c.execute(
            "SELECT id FROM pendientes WHERE texto = ? AND lista = ? AND sucursal = ? AND quien = ? AND estado = 'abierto'"
            " AND creado >= ? ORDER BY id DESC LIMIT 1", (texto, lista, sucursal, quien, desde)).fetchone()
        if fila:
            return _uno(c, fila["id"]), False
        cur = c.execute("INSERT INTO pendientes (texto, frase, lista, sucursal, origen, creado, quien, fecha, revisar)"
                        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                        (texto, frase, lista, sucursal, origen, ahora.strftime(_FMT), quien, fecha, int(revisar)))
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
    """Corrige en el lugar (texto, lista, sucursal, fecha, revisar). None si no existe."""
    cambios = {k: v for k, v in cambios.items() if k in ("texto", "lista", "sucursal", "fecha", "revisar") and v is not None}
    with _conectar() as c:
        if cambios:
            c.execute(f"UPDATE pendientes SET {', '.join(f'{k} = ?' for k in cambios)} WHERE id = ?",
                      [*cambios.values(), item_id])
        return _uno(c, item_id)


def anular(item_id: int) -> dict | None:
    """Deshacer del bot: queda 'anulado', distinto de hecho/cargado (el piloto no lo cuenta)."""
    with _conectar() as c:
        cur = c.execute("UPDATE pendientes SET estado = 'anulado' WHERE id = ?", (item_id,))
        return _uno(c, item_id) if cur.rowcount else None
