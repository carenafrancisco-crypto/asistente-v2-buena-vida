from equipo import NOMBRE_ROL

LISTAS = {
    "faltantes": "Faltantes",
    "compras": "Compras",
    "pagos": "Pagos",
    "tareas": "Tareas",
}
SUCURSALES = {"san-jorge": "San Jorge", "el-trebol": "El Tr\u00e9bol"}
ERROR_API = "No pude conectarme con la app. Proba de nuevo en un rato."
PRIVADO = "Este bot es privado."
NOMBRE_LISTA = {"retiros": "Llevado por due\u00f1os", "vencidos": "Venci\u00f3", "faltantes": "Falta", "compras": "Comprar",
                "pagos": "Pagar", "tareas": "Tarea"}
AYUDA = (
    "Escribime o mandame un audio como le hablarias a alguien, y lo anoto.\n"
    "Ej: me lleve 2 yogures y falta avena en el Tr\u00e9bol."
)
FOTOS = "Por ahora entiendo texto y audios. Escribime o mandame un audio con lo que es."
NO_OI = "No te pude escuchar bien. Mandalo de nuevo o escribilo."
PREGUNTA = {"retiro": "Qu\u00e9 te llevaste? Ej: 2 yogures griegos, 1 pan integral",
            "vencido": "Qu\u00e9 se venci\u00f3? Ej: 3 yogures, 1 bud\u00edn de banana",
            "faltante": "Qu\u00e9 falta? Ej: avena, miel en el Tr\u00e9bol"}
Filas = list[list[tuple[str, str]]]


def inicio() -> tuple[str, Filas]:
    return AYUDA, [[("Me llev\u00e9 algo", "m:retiro"), ("Se venci\u00f3 algo", "m:vencido")],
                   [("Falta algo", "m:faltante"), ("Ver pendientes", "lista")]]


def renglones_texto(items: list[dict]) -> list[str]:
    lineas = []
    for i in items:
        dia = f' (del {i["fecha"][8:10]}/{i["fecha"][5:7]})' if i.get("fecha") else ""
        lineas.append(f'- {NOMBRE_LISTA[i["lista"]]} ({SUCURSALES[i["sucursal"]]}): {i["texto"]}{dia}')
    return lineas


def anotado(clave: str, items: list[dict], escuche: str = "", titulo: str = "Anot\u00e9:") -> tuple[str, Filas]:
    cabeza = [f'Escuch\u00e9: "{escuche}"', ""] if escuche else []
    pie = []
    if any(i["lista"] in ("retiros", "vencidos") for i in items):
        pie = ["", "Tati lo carga en Dux."]
    return "\n".join([*cabeza, titulo, *renglones_texto(items), *pie]), [
        [("Deshacer", f"d:{clave}"), ("Corregir", f"k:{clave}"), ("Cambiar sucursal", f"z:{clave}")]]


def en_cola(renglones: list[dict], escuche: str = "") -> tuple[str, Filas]:
    cabeza = [f'Escuch\u00e9: "{escuche}"', ""] if escuche else []
    lineas = [f'- {NOMBRE_LISTA[r["lista"]]} ({SUCURSALES[r["sucursal"]]}): {r["texto"]}' for r in renglones]
    return "\n".join([*cabeza, "La app no responde. Lo guard\u00e9 y lo subo apenas vuelva:", *lineas]), []


def pedir_sucursal(escuche: str = "") -> tuple[str, Filas]:
    cabeza = f'Escuch\u00e9: "{escuche}"\n\n' if escuche else ""
    return cabeza + "De qu\u00e9 sucursal?", [[(nombre, f"su:{clave}") for clave, nombre in SUCURSALES.items()]]


def cambiar_sucursal(clave: str) -> tuple[str, Filas]:
    return "A qu\u00e9 sucursal lo paso?", [[(nombre, f"zs:{clave}:{suc}") for suc, nombre in SUCURSALES.items()]]


def que_es(escuche: str = "") -> tuple[str, Filas]:
    cabeza = f'Escuch\u00e9: "{escuche}"\n\n' if escuche else ""
    return cabeza + "No entend\u00ed bien. Qu\u00e9 es esto?", [
        [("Me lo llev\u00e9", "q:retiro"), ("Se venci\u00f3", "q:vencido")],
        [("Falta", "q:faltante"), ("Otra cosa", "q:otro")]]


def _cuantas(n: int, una: str, varias: str) -> str:
    return f"{n} {una if n == 1 else varias}"


MAX_PARA_CARGAR = 25


def para_cargar(retiros: list[dict], vencidos: list[dict]) -> tuple[str, Filas]:
    """Aviso del lunes a Tati: lo que hay que cargar en Dux, con un boton Cargado por renglon."""
    if not retiros and not vencidos:
        return "No queda nada para cargar en Dux. Gracias!", []
    lineas = [f'Hay {_cuantas(len(retiros), "cosa que se llevaron", "cosas que se llevaron")} y '
              f'{_cuantas(len(vencidos), "vencida", "vencidas")} para cargar en Dux.']
    botones = []
    lugar = MAX_PARA_CARGAR  # Telegram: hasta 4096 letras y unos 100 botones por mensaje
    for titulo, items in (("Llevado por due\u00f1os (consumo propio):", retiros), ("Productos que vencieron:", vencidos)):
        if not items:
            continue
        lineas.extend(("", titulo))
        for i in items[:lugar]:
            dia = i.get("fecha") or i["creado"][:10]
            quien = f' - {i["quien"]}' if i.get("quien") else ""
            revisar = " - revisar producto" if i.get("revisar") else ""
            lineas.append(f'- {i["texto"][:80]} ({SUCURSALES[i["sucursal"]]}, {dia[8:10]}/{dia[5:7]}{quien}){revisar}')
            botones.append([(f'Cargado: {i["texto"][:40]}', f'cg:{i["id"]}')])
        if len(items) > lugar:
            lineas.append(f"- y {len(items) - lugar} m\u00e1s en la app, en Pendientes")
        lugar = max(0, lugar - len(items))
    lineas.extend(("", "Toc\u00e1 Cargado en cada uno cuando lo pases a Dux (o en la app, en Pendientes)."))
    return "\n".join(lineas), botones


CORREGIR = ("Escribime qu\u00e9 cambio. Ej: eran 3 / era del Tr\u00e9bol / no era yogur, era kefir.")
BORRADO = "Listo, lo borr\u00e9."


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


def pendientes(datos: dict, sucursal: str, pagina: int = 0) -> tuple[str, list[list[tuple[str, str]]]]:
    inicio = pagina * 40
    items = datos["items"][inicio:inicio + 40]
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
            texto = item["texto"][:60].rstrip()
            suc = f' ({SUCURSALES[item["sucursal"]]})' if not filtro else ""
            lineas.append(f"- {texto}{suc}")
            botones.append([
                (f"Hecho: {texto[:30].rstrip()}", f'h:{item["id"]}:{sucursal}:{pagina}'),
                ("Corregir", f'c:{item["id"]}'),
            ])
    if datos["total"] > 40 or pagina:
        lineas.extend(("", f'Mostrando {inicio + 1}-{inicio + len(items)} de {datos["total"]}.'))
    if datos["total"] > inicio + len(items) and inicio + len(items) < 200:
        botones.append([("Ver mas", f"ver:{sucursal}:{pagina + 1}")])
    botones.append([("Ver pendientes", "lista")])
    return "\n".join(lineas), botones


ESPERANDO = "Hola! Le avis\u00e9 a Francisco y a Tati para que te dejen usar el bot. Te escribo cuando est\u00e9."
YA_AVISE = "Ya les avis\u00e9 a Francisco y a Tati. Te escribo apenas te dejen entrar."
SOLO_JEFES = "Eso lo hacen Francisco y Tati."


def rol_texto(m: dict) -> str:
    suc = f' {SUCURSALES[m["sucursal"]]}' if m.get("sucursal") else ""
    return NOMBRE_ROL[m["rol"]] + suc


def pedido_entrada(user_id: int, nombre: str) -> tuple[str, Filas]:
    return f"{nombre} quiere usar el bot. Lo dejo entrar?", [
        [(f"Empleado {SUCURSALES['san-jorge']}", f"eq:{user_id}:empleado:san-jorge"),
         (f"Empleado {SUCURSALES['el-trebol']}", f"eq:{user_id}:empleado:el-trebol")],
        [("Socia", f"eq:{user_id}:socia:"), ("No", f"eq:{user_id}:no:")]]


def bienvenida(m: dict) -> str:
    if m["rol"] == "empleado":
        extra = f'Todo lo que anotes va a {SUCURSALES[m["sucursal"]]}, salvo que digas otra sucursal.'
    else:
        extra = "La primera vez te pregunto la sucursal; despu\u00e9s me acuerdo."
    return f"Listo, ya pod\u00e9s usar el bot.\n{extra}\n\n{AYUDA}"


def lista_equipo(miembros: dict) -> tuple[str, Filas]:
    lineas, botones = ["Qui\u00e9nes usan el bot:"], []
    for uid, m in miembros.items():
        nombre = m["nombre"] or uid
        lineas.append(f"- {nombre}: {rol_texto(m)}")
        if m["rol"] not in ("admin", "carga"):
            botones.append([(f"Sacar: {nombre[:40]}", f"eqx:{uid}")])
    lineas.extend(("", "Para sumar a alguien: pasale el link del bot y que toque Iniciar. Te llega el aviso ac\u00e1."))
    return "\n".join(lineas), botones
