# ROADMAP - App Generadora de Pedidos Buena Vida

Fuente de verdad viva de ESTE proyecto (la app de escritorio Tkinter que genera
pedidos a proveedores). NO es el ERP ni el asistente de carga: esos tienen sus
propios roadmaps. No mezclar.

Archivo principal: `app_buena_vida_v4_17.py` (3821 lineas, un solo archivo).

---

## Ritual de sesion (leer esto primero)

1. Al arrancar: leer este ROADMAP entero antes de tocar nada.
2. Cuando Tati diga "seguimos" / "dale" / "hola": leer este archivo y decir en que
   quedamos (seccion "Estado actual" + primer item no tachado de "Prioridad").
3. Al cerrar sesion: tachar lo hecho ([x]), mover a "Hecho / log", y anotar lo
   nuevo que aparezca.
4. Tati NO programa. Hablarle en criollo, sin jerga sin traducir. El codigo y los
   commits van en ingles tecnico igual.
5. Ningun cambio se marca "listo" sin probarlo corriendo la app de verdad
   (instanciar `App()` sin mainloop y simular, o pedirle a Tati que confirme en
   pantalla). La app es GUI: yo no la puedo "ver", asi que o la manejo por script
   o Tati me pasa screenshot (alias "ss" = carpeta Screenshots).

### OJO: `PROJECT.md` esta desactualizado
`PROJECT.md` dice que la app sube pedidos a Drive y manda WhatsApp. **NO es cierto
en v4.17** (ver bugs abajo). No tratar `PROJECT.md` como especificacion. Este
ROADMAP manda.

---

## Estado actual (2026-07-07)

- La app lee/escribe la planilla de stock en Google Sheets (funciona).
- Sincroniza stock real + costo desde la API de Dux (funciona).
- Calcula faltantes (stock real vs stock ideal por localidad) y arma un Excel por
  proveedor. **Los Excel se guardan SOLO en el Escritorio local. No se suben a
  Drive. No se manda WhatsApp.** (Antes si se subian: la ultima corrida en Drive
  de San Jorge es de marzo 2026. Se dejo de llamar la funcion de subida.)
- Datos reales hoy: 89 proveedores registrados, ~2500 productos en la hoja Stock.

### Lo que se arreglo hoy (sesion 2026-07-07)
- [x] Bug grave: cuando un producto se pedia al "Proveedor 2" (ej BENSOR sem 4 ->
      Consciencia Vegana sem 3), la tarjeta agrupaba mal y se PERDIAN ~120
      productos del proveedor real. `_panel_proveedores_rich` agrupaba por
      `Proveedor` literal en vez del proveedor resuelto. FIX aplicado.
- [x] Tarjetas de proveedor ahora arrancan colapsadas (click en header
      expande/contrae). Menos scroll.
- [x] Checkbox en el header de cada proveedor: marca/desmarca TODOS sus productos
      de una, sin abrir la tarjeta. Solo se genera pedido a los marcados.
- [x] Nueva funcion en tab "Pedido extraordinario": pedido a un proveedor puntual
      elegido a mano, ignorando la semana asignada (el negocio a veces lo pide
      asi). Bloque azul abajo en esa pestana.

---

## BUGS CONFIRMADOS (vivos, con evidencia)

### B1 - Los pedidos NO se respaldan en Drive (dead code) [ALTO IMPACTO]
`_guardar_pedidos_en_drive()` esta escrita y completa (linea ~224) pero NUNCA se
llama. `_generar()` y `_generar_extra()` solo guardan en el Escritorio local.
- Riesgo real: si se rompe/formatea la PC, se pierden todos los pedidos. Viven en
  una sola maquina.
- Fix: llamar `_guardar_pedidos_en_drive(generados, loc, sem, es_extra, fecha_dt)`
  al final de `_generar` (y `_generar_extra`), envuelto en try/except para que si
  falla la subida igual quede el local.
- ANTES de implementar: preguntarle a Tati si la subida se saco a proposito
  (puede haber sido por lentitud). Es accion hacia afuera (sube archivos + comparte
  permisos con los duenos de la planilla).

### B2 - No hay modo offline real [ALTO IMPACTO]
El header dice "Archivo local" como fallback si Drive falla, pero el archivo
`stock_v3.xlsx` NO existe en la carpeta. Si `_init_drive()` falla (sin internet o
sin credenciales), `leer_excel` intenta abrir ese xlsx inexistente -> el "Cargar
productos" tira error y la app queda inutil para su tarea central.
- Fix barato: despues de cada sync con Dux (y/o al leer bien de Drive), guardar un
  snapshot local `stock_v3.xlsx` con las hojas. Asi el fallback funciona de verdad.

### B3 - 12 proveedores usados en Stock NO estan registrados -> 63 productos que
NUNCA se pueden pedir [ALTO IMPACTO, misma clase que el bug de hoy]
La hoja Stock usa nombres de proveedor (en Proveedor y Proveedor 2) que no existen
en la hoja "proveedores datos". Para esos, `mapa_sem` devuelve `[]` -> `hab_p1` y
`hab_p2` dan False -> el producto se descarta en TODA semana, para siempre. Hoy:

| Proveedor usado (sin registrar) | Productos afectados |
|---|---|
| DISTRIBUIDORA PALUNICK | 31 |
| AZUCAR MORENA | 8 |
| DILETTO NATURALE | 5 |
| FUGAZZA | 5 |
| SENTIDA BOTANICA | 4 |
| OLIVAS & DELICATESSEN | 2 |
| FAVA CAROLA | 2 |
| PACAT PAULA TURRE | 2 |
| DISTRIBUIDORA SALUDABLE | 1 |
| GISE HUERTA | 1 |
| BUENA VIDA SAN JORGE | 1 (produccion propia?) |
| HDISTRIBUIDORA PALUNICK | 1 (typo de PALUNICK, sobra la H) |

- Esto se filtra parcialmente por la alerta "Proveedor no registrado", pero solo
  para Proveedor 1 y solo como numerito facil de pasar por alto.
- Fix de datos (no de codigo): registrar esos 12 proveedores en "proveedores datos"
  con su semana, o corregir el nombre en Stock. El typo PALUNICK es correccion
  directa. ESTO ES DATO CRITICO: backup de la hoja antes de tocar.
- Fix de codigo (aparte): hacer la alerta mas visible y que tambien cubra
  Proveedor 2, no solo el 1.

### B4 - No hay WhatsApp (documentado, inexistente)
`PROJECT.md` paso 6 dice que abre WhatsApp con mensaje pre-cargado. No hay una sola
linea de codigo de WhatsApp en v4.17. O se implementa o se saca de PROJECT.md.

---

## LATENTE / A VERIFICAR (no rompe hoy, pero fragil)

### L1 - `parse_semanas` solo entiende "1,2,3"
Si alguna vez alguien pone la semana como "1-4", "1;3", "quincenal", "todas", etc,
el proveedor desaparece de todos los pedidos sin avisar. Hoy los datos estan
limpios (solo valores tipo `1`, `1,3`, `2,4`, vacio, `0`), asi que no rompe. Vale
endurecerlo: aceptar rangos, separadores varios, y avisar si un valor no se pudo
interpretar.

### L2 - `es_frac`: nombre con "x100g" -> divide stock por 10 y muestra en kg
Heuristica fragil: cualquier producto cuyo nombre tenga "x100g" se trata como
fraccionado (se divide la cantidad por 10). Si hay productos que se venden por
unidad y tienen "x100g" en el nombre, la cantidad a pedir sale distorsionada.
VERIFICAR contra la lista real de productos antes de asumir que es bug. No
confundir con el bug de pack-size del asistente de carga (otro proyecto).

### L3 - Contador "N proveedor(es)" probablemente mal
El label de estado usa `df["Proveedor"].nunique()` (cuenta el Proveedor 1 literal),
no los proveedores realmente resueltos. Por eso el header dice "35 proveedor(es)"
pero el resumen del pedido dice 24. Cosmetico, pero confunde. Verificar y unificar
al conteo resuelto.

---

## FALTA (deberia estar y no esta)

- Respaldo de pedidos fuera de la PC (ver B1).
- Modo offline real (ver B2).
- Historial de pedidos consultable: "que le pedi la vez pasada a X", "esto llego?".
  Hoy no queda registro estructurado, solo carpetas de Excel sueltas.
- Aviso "ya generaste un pedido de esta localidad/semana hoy, seguro de nuevo?".
- Backup automatico de la hoja Stock antes de que la tab "Productos sin datos"
  escriba en la planilla (hoy escribe directo, sin red de seguridad).
- Sugerir cantidades segun lo que se suele pedir / vender (hay semilla, ver AI-1).

---

## ALTO IMPACTO / BAJO RIESGO (ranking honesto)

Ordenado de mas seguro a menos:

1. **Re-conectar la subida a Drive (B1).** El codigo YA existe, solo hay que
   llamarlo con try/except. Riesgo casi nulo, valor enorme (deja de vivir en una
   sola PC). Confirmar con Tati primero por que se desactivo.
2. **Snapshot local tras cada sync (B2).** Escribir un xlsx local cuando la lectura
   de Drive sale bien. Hace que el modo offline exista de verdad. Bajo riesgo.
3. **Registrar/corregir los 12 proveedores fantasma (B3).** Es dato, no codigo.
   Con backup previo, riesgo bajo y desbloquea 63 productos. Empezar por el typo
   PALUNICK y DISTRIBUIDORA PALUNICK (31 productos de un saque).
4. **Endurecer `parse_semanas` (L1).** Defensivo, aislado, testeable.
5. **Backup de la hoja Stock antes de escribir (tab Productos sin datos).**

---

## OPORTUNIDADES DE IA (hoy es terreno virgen en esta app)

Aclaracion importante: ESTA app NO tiene ninguna API de LLM conectada. El `.env`
solo tiene `DUX_TOKEN`. Cuando hablamos de "tenemos API", la key de DeepSeek es del
proyecto asistente de carga, no de aca. Asi que sumar IA aca es arrancar de cero
(cheap, pero no "ya esta").

Regla de oro: la IA sugiere, NO decide sola cantidades que disparan una compra
real. Nada de un LLM en vivo poniendo numeros en un pedido sin que Tati confirme
(una alucinacion = compra equivocada + plata).

### AI-1 - Mejor sugeridor de stock ideal (el mas barato y seguro) [OFFLINE]
Ya existe `_sugerir_stock_ideal_historico`: usa ventas del ultimo ano
(venta_anual / 52 * 2 semanas de cobertura) y solo rellena celdas vacias. Es una
regla naive. Mejora sin LLM: estacionalidad (mes a mes), tendencia, quiebres de
stock. Es estadistica local, cero costo, cero riesgo de red. Este es el camino.

### AI-2 - Deteccion de anomalias en el pedido [OFFLINE o LLM opcional]
Antes de confirmar, avisar "este pedido a X es 3x lo que sueles pedir, seguro?".
Se hace con estadistica sobre el historial. Alto valor, evita errores caros.

### AI-3 - Completar proveedor faltante por nombre de producto [LLM opcional]
Para los productos sin proveedor, sugerir el probable segun el nombre y el
historial. Ya hay un `_completar_proveedor_faltante_historico` por matching; un LLM
podria mejorar los casos dudosos. Sugerencia, siempre con confirmacion.

### AI-4 - "Arma el pedido de X" en lenguaje natural [LLM, mas ambicioso]
Interfaz para pedir en criollo. Mas complejo, dejar para despues.

---

## DEUDA TECNICA / ESTRUCTURA

- Todo en UN archivo de 3821 lineas, versionado a mano (v4_3 ... v4_17). Sin tests,
  sin logging a archivo. Excepciones tragadas en silencio (`except Exception: pass`
  en init de Drive, en compartir permisos, en lectura de hojas) -> cuando algo
  falla, no queda rastro. Eso es lo que hizo que el bug de hoy fuera invisible.
- Codigo muerto a limpiar (arrastra bugs viejos si alguien lo reusa):
  - `cargar_pedido_extraordinario` (v1, ~100 lineas) - solo se usa la v2.
  - `_panel_proveedores` y `_card_proveedor` - reemplazados por `_panel_proveedores_rich`,
    pero TODAVIA tienen el bug de agrupacion que arreglamos hoy. Peligroso.
- Mojibake (texto corrupto por encoding) en comentarios y strings por todo el
  archivo. Cosmetico, pero si algun string corrupto se compara contra datos, rompe.
- Datos de contacto y IDs hardcodeados (telefono "Tati 3406457748" en el Excel, IDs
  de deposito Dux). Deberian ser config.
- Sugerencia de fondo: no seguir forkeando `v4_18`, `v4_19`... Usar git de verdad
  para versionar y dejar UN `app_buena_vida.py`.

---

## Hecho / log

- 2026-07-07: fix agrupacion Proveedor 2 (recuperados ~120 productos de Consciencia
  Vegana que no se generaban). Tarjetas colapsables. Checkbox de marcar/desmarcar
  proveedor entero en el header. Nueva funcion "pedido a proveedor puntual" en tab
  Pedido extraordinario. Diagnostico completo -> este ROADMAP.

---

## Como anotar para la proxima (instrucciones para mi mismo)

- Bug nuevo -> a "BUGS CONFIRMADOS" con: evidencia, conteo real (no "varios"),
  archivo:linea, y como se arregla. Si no lo verifique corriendo, va a "LATENTE".
- Al implementar algo de "Prioridad / alto impacto", moverlo a "Hecho / log" con
  fecha y que se probo.
- Antes de tocar datos criticos (hoja Stock, proveedores, equivalencias): backup
  fechado primero. Sin backup, no se ejecuta.
- No meter items del ERP ni del asistente de carga aca. Son otros proyectos.
