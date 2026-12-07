LISTAS = {
    "faltantes": "Faltantes",
    "compras": "Compras",
    "pagos": "Pagos",
    "tareas": "Tareas",
}
SUCURSALES = {"san-jorge": "San Jorge", "el-trebol": "El Tr\u00e9bol"}
ERROR_API = "No pude conectarme con la app. Proba de nuevo en un rato."
PRIVADO = "Este bot es privado."
AYUDA = (
    "Mandame un mensaje y lo anoto.\n"
    "Toc\u00e1 Ver pendientes para mirar las listas.\n"
    "Toc\u00e1 Hecho cuando hayas resuelto algo."
)


def inicio() -> tuple[str, list[list[tuple[str, str]]]]:
    return AYUDA, [[("Ver pendientes", "lista")]]


def confirmado(resultado: dict) -> tuple[str, list[list[tuple[str, str]]]]:
    item = resultado["item"]
    if resultado["nuevo"]:
        texto = f'Anotado en {LISTAS[item["lista"]]} - {SUCURSALES[item["sucursal"]]}: {item["texto"]}'
    else:
        texto = "Eso ya estaba anotado."
    botones = [
        [("Cambiar lista", f'cl:{item["id"]}'), ("Cambiar sucursal", f'cs:{item["id"]}')],
        [("Ver pendientes", "lista")],
    ]
    return texto, botones


def elegir_sucursal() -> tuple[str, list[list[tuple[str, str]]]]:
    return "De qu\u00e9 sucursal quer\u00e9s ver los pendientes?", [
        [("San Jorge", "ver:san-jorge"), ("El Tr\u00e9bol", "ver:el-trebol")],
        [("Las dos", "ver:ambas")],
    ]


def elegir_correccion(item_id: int, tipo: str) -> tuple[str, list[list[tuple[str, str]]]]:
    if tipo == "lista":
        return "En qu\u00e9 lista va?", [[(nombre, f"l:{item_id}:{clave}")] for clave, nombre in LISTAS.items()]
    return "En qu\u00e9 sucursal va?", [
        [(nombre, f"s:{item_id}:{clave}")] for clave, nombre in SUCURSALES.items()
    ]


def pendientes(datos: dict, sucursal: str) -> tuple[str, list[list[tuple[str, str]]]]:
    items = datos["items"]
    filtro = "" if sucursal == "ambas" else sucursal
    nombre = SUCURSALES.get(filtro, "las dos sucursales")
    if not items:
        return f"No hay pendientes en {nombre}.", [[("Ver pendientes", "lista")]]

    lineas = [f"Pendientes de {nombre}:"]
    botones = []
    for clave, titulo in LISTAS.items():
        grupo = [item for item in items if item["lista"] == clave]
        if not grupo:
            continue
        lineas.extend(("", f"{titulo}:"))
        for item in grupo:
            texto = item["texto"][:60]
            suc = f' ({SUCURSALES[item["sucursal"]]})' if not filtro else ""
            lineas.append(f"- {texto}{suc}")
            botones.append([
                (f"Hecho: {texto[:30]}", f'h:{item["id"]}:{sucursal}'),
                ("Corregir", f'c:{item["id"]}'),
            ])
    if datos["total"] > len(items):
        lineas.extend(("", f'Mostrando {len(items)} de {datos["total"]}.'))
    if len(items) < 50:
        botones.append([("Ver pendientes", "lista")])
    return "\n".join(lineas), botones
