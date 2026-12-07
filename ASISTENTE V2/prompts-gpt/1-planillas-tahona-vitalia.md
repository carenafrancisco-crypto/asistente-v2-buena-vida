# Tarea: llenar las planillas de pedido de Tahona y Vitalia

Repo: github.com/carenafrancisco-crypto/asistente-v2-buena-vida. Rama base: `main`. Trabaja en la rama nueva `gpt/planillas`.

## Reglas (leelas primero)
1. Commit + push a `gpt/planillas` despues de cada paso que funciona (no todo al final). Nunca a `main`.
2. Toca SOLO estos archivos (nuevos): `app web/app/services/planillas/__init__.py`, `app web/app/services/planillas/llenar.py`,
   `app web/tests/test_planillas.py`, y si hace falta `app web/tests/fixtures/planillas/*`. Si agregas una dependencia, solo
   `openpyxl` (ya esta) o `httpx` (ya esta). No toques pantallas, rutas, ni otros servicios: eso lo conecta otra persona.
3. Solo ASCII en el codigo y comentarios. Funciones simples, sin clases de mas.
4. Terminado = `cd "app web" && python -m pytest -q` pasa entero (los tests viejos tambien).

## Que existe
App FastAPI que genera pedidos semanales a distribuidoras. Cada renglon del pedido llega como
`{"sku": "<codigo nuestro de Dux>", "producto": "<nombre nuestro>", "cantidad": <numero>}`. Nuestros nombres y codigos NO son los de la distribuidora.

Plantillas (Google Sheets publicas, se bajan como xlsx):
- Tahona: `https://docs.google.com/spreadsheets/d/1iMgie9d-_IhnSMq6pz41KgzA7Udc5Vhl/export?format=xlsx`.
  Una hoja ("Worksheet"). Fila 5 = encabezados: A Codigo, B Descripcion, C Peso, D Precio, E Cantidad, F Total (`=D8*E8`).
  Productos desde fila 8. Hay filas de seccion sin codigo (ej. "GALLETITAS DULCES") que se saltean. Los codigos son texto con
  ceros adelante ("0044"): leerlos y compararlos como texto. La cantidad va en la columna E. Columnas H-I tienen totales con formulas: no tocar.
- Vitalia: la plantilla la sube la persona (bytes). Una hoja. Fila 3 = encabezados: A Cantidad, B Codigo, C Descripcion,
  D Presentacion, E Precio Unidad, F Total (formula). Productos desde fila 4; filas de seccion sin codigo (ej. "IKEY - ...").
  La cantidad va en la columna A. C1 dice "INGRESE SU NOMBRE AQUI": ahi va el nombre del cliente. D1 dice "Fecha Pedido": la fecha va en E1.

## Que hay que hacer (en `llenar.py`)
1. `leer_productos(xlsx: bytes, proveedor: str) -> list[dict]`: renglones de la plantilla `{"codigo", "descripcion", "presentacion", "fila"}`
   (proveedor = "TAHONA" o "VITALIA"; presentacion = Peso en Tahona, Presentacion en Vitalia).
2. `sugerir(items: list[dict], productos: list[dict]) -> list[dict]`: para cada item nuestro, hasta 3 candidatos de la plantilla
   `{"sku", "producto", "candidatos": [{"codigo", "descripcion", "presentacion", "puntaje"}]}`. Comparar sin acentos ni mayusculas,
   por palabras en comun; si el peso/volumen del nombre ("250 g", "1kg", "360cc") coincide, suma. Es solo una sugerencia: una persona confirma.
3. `llenar(xlsx: bytes, proveedor: str, items: list[dict], mapa: dict[str, str], cliente: str = "", fecha: str = "") -> dict`.
   `mapa` = {sku nuestro: codigo de la distribuidora}, ya confirmado por una persona. Devuelve
   `{"xlsx": bytes, "cargados": [...], "sin_mapa": [items sin codigo en mapa], "no_esta": [items cuyo codigo ya no aparece en la plantilla], "avisos": [str]}`.
   - Escribe SOLO la celda de cantidad de cada fila (y en Vitalia C1 cliente y E1 fecha si vienen). Nada mas: formulas, estilos,
     anchos, otras celdas y hojas quedan iguales. Cargar con `openpyxl.load_workbook(..., data_only=False)` y guardar.
   - Si dos items van al mismo codigo, sumar cantidades y dejar un aviso.
   - Cantidad no entera: escribirla igual y avisar ("va con decimales: revisar").
   - Nunca adivinar: lo que no esta en `mapa` va a `sin_mapa`, no se llena.
4. `bajar_tahona() -> bytes` con httpx (timeout 30 s) desde la URL de arriba.

## Tests (`tests/test_planillas.py`, sin internet)
Armar en el test (con openpyxl) plantillas chicas con la MISMA forma de las de arriba (encabezados, filas de seccion, formulas en F,
codigo "0044" con cero adelante). Probar: leer salta secciones y mantiene ceros; sugerir encuentra "Murke coco 250g" para
"MURKE COCO 250 GR"; llenar escribe solo la columna de cantidad (comparar todas las demas celdas antes/despues, formulas incluidas);
sin_mapa y no_esta; suma de repetidos; Vitalia escribe cliente y fecha.
Opcional: un test marcado `@pytest.mark.skipif` sin internet que baje la Tahona real y verifique que `leer_productos` trae mas de 300 renglones.

## Al terminar
Escribi en el PR (o en un mensaje) que hiciste, que tests corriste con su resultado, y cualquier duda. No hagas merge.
