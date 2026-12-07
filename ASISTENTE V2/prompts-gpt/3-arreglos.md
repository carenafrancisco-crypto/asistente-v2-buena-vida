# Tarea 3: arreglos de las tareas 1 y 2 (revision del 07/12)

Mismas reglas que en las tareas 1 y 2: commit + push despues de cada arreglo que funcione, nunca a `main`, nunca merge,
solo ASCII, solo los archivos de cada tarea. Los arreglos de planillas van en la rama `gpt/planillas`; los del bot, en
`gpt/bot-telegram` (seguir en las mismas ramas, no crear nuevas).

## A. Planillas (rama gpt/planillas, `app web/app/services/planillas/llenar.py` y su test)
Probado con las planillas REALES (bajadas de las URLs de la tarea 1) y 230 productos nuestros de Tahona + 90 de Vitalia.
Lo que anda bien y NO hay que romper: escribe solo la columna de cantidad (mas C1/E1 en Vitalia), formulas, uniones de
celdas y anchos quedan iguales, los codigos con cero adelante se mantienen.

1. Tahona: los titulos de seccion estan en la columna A, sin descripcion ni precio (ej. fila 24 "GALLETITAS SALADAS",
   fila 29 "PANIFICADOS", fila 38 "LINEA 0% AZUCAR", fila 54 "CALIHEPAT"). Hoy `leer_productos` los devuelve como productos.
   Un renglon es producto solo si tiene codigo Y descripcion Y precio numerico. Lo mismo para Vitalia.
2. `sugerir` propone basura en vez de nada. Ejemplos reales:
   "AMOLA HARINA DE ARVEJA GERMINADA" -> "Harina de Vino - suplementos antioxidantes" (comparten "harina" y "de");
   "ANAHATA TOMATE TRITURADO ORGANICO 500CC" -> "Aceite de Oliva ... 500cc";
   "BROCAL ARANDANOS CON AZUCAR" -> "Patagonia - Copos de maiz con azucar";
   "ALDANA TRIANGULITOS" -> "Aldana - Alfajor santafesino".
   Arreglo: (a) no contar palabras de relleno: de, del, la, el, los, las, con, sin, y, en, x, por, para, a, al, unid, un,
   una, gr, g, kg, cc, ml, lt, l, y numeros sueltos; (b) un candidato necesita al menos 2 palabras en comun que no sean
   relleno, o 1 si el nombre nuestro tiene una sola palabra util; (c) si ningun candidato llega, `candidatos` vacio.
   Mejor nada que una sugerencia equivocada: una persona confirma y puede apurarse.
3. Medidas pegadas a una "x": "ALDANA BIZCOCHITOS X160GR", "X 380GR", "X100" no se reconocen (el `\b` antes del numero falla
   despues de la x). Reconocer "x160gr", "x 160 gr", "160grs", "1kg", "1,5 kg", "500cc", "1 lt".
4. `llenar`: si `cantidad` viene vacia o no es numero, va a `avisos` y no se escribe (hoy rompe con `None % 1`).
5. Tests nuevos con estos mismos ejemplos (armados en el test, sin internet): la fila de seccion no es producto; los 4
   ejemplos de arriba dan candidatos vacios o el correcto; "ALDANA BIZCOCHITOS DULCES X160GR" pone primero un renglon
   "Aldana - Bizcochitos dulces 160 g" antes que "Aldana - Alfajor santafesino 6 x 50 g"; "ALDANA PAN RALLADO X 380GR" sigue
   encontrando "Aldana - Pan rallado 380 g".

## B. Bot (rama gpt/bot-telegram, carpeta `ASISTENTE V2/bot-telegram/`)
1. Corregir lista o sucursal hoy primero marca "hecho" y despues anota de nuevo: si lo segundo falla, el pendiente se
   pierde. Invertir: primero anotar con la lista/sucursal nueva y, solo si salio bien, marcar hecho el viejo.
   Test: si anotar falla, no se llama a hecho.
2. Telegram permite como mucho 100 botones por mensaje. Con 50 pendientes hay 100 botones (Hecho + Corregir) mas
   "Ver pendientes": se pasa. Mostrar como mucho 40 pendientes por mensaje con un boton "Ver mas" que trae los siguientes
   (la API acepta `limite`; si hace falta saltear, pedir `limite` mas grande y cortar en el bot). Test del tope.
3. Si al tocar un boton el mensaje queda igual, Telegram da el error "message is not modified": atraparlo y seguir sin
   mostrar nada (no es una falla).
4. `requirements.txt` fija python-telegram-bot 21.11.1: dejar la version mas nueva de la 21 o de la 22 que pase los tests
   y decir cual.

## Al terminar
Decime, para cada rama, los commits nuevos y el resultado de los tests (`cd "app web" && python -m pytest -q` en
planillas; `cd "ASISTENTE V2/bot-telegram" && python -m pytest -q` en el bot). No hagas merge.
