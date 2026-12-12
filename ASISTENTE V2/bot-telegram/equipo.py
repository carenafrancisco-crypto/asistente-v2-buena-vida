"""Quien puede usar el bot y con que rol. Vive en BOT_DATOS/equipo.json (Francisco suma gente desde el bot).

Roles: admin (Francisco) y carga (Tati) mandan: aprueban gente, /equipo, Cargado; Los dos reciben el aviso del lunes.
socia (anota y ve todo, no carga en Dux), empleado (anota y ve su sucursal; la sucursal es fija).
"""
import json
from pathlib import Path

NOMBRE_ROL = {"admin": "Administra", "carga": "Carga en Dux", "socia": "Socia", "empleado": "Empleado"}
MANDAN = ("admin", "carga")  # Francisco y Tati: acceso total
DUENOS = ("admin", "carga", "socia")  # lo que se llevan va a su cuenta; los empleados no


def nuevo(admins: set[int], carga: int | None) -> dict:
    miembros = {str(i): {"nombre": "", "rol": "admin", "sucursal": ""} for i in admins}
    if carga:
        miembros[str(carga)] = {"nombre": "Tati", "rol": "carga", "sucursal": ""}
    return {"miembros": miembros, "pedidos": {}, "rechazados": []}


def leer(datos: str, admins: set[int], carga: int | None) -> dict:
    """El archivo manda; la primera vez se arma con los ids de la configuracion."""
    ruta = Path(datos) / "equipo.json"
    if ruta.exists():
        return json.loads(ruta.read_text(encoding="utf-8"))
    equipo = nuevo(admins, carga)
    guardar(datos, equipo)
    return equipo


def guardar(datos: str, equipo: dict) -> None:
    ruta = Path(datos) / "equipo.json"
    temporal = ruta.with_suffix(".tmp")
    temporal.write_text(json.dumps(equipo, ensure_ascii=False, indent=1), encoding="utf-8")
    temporal.replace(ruta)


def miembro(equipo: dict, user_id: int) -> dict | None:
    return equipo["miembros"].get(str(user_id))


def ids_con_rol(equipo: dict, *roles: str) -> list[int]:
    return [int(i) for i, m in equipo["miembros"].items() if m["rol"] in roles]
