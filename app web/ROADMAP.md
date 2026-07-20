# ROADMAP - App Web Generadora de Pedidos Buena Vida

Fuente de verdad viva de la version WEB de la app de pedidos. La version de
escritorio (Tkinter, `../app local/app_buena_vida_v4_17.py`) tiene su propio
ROADMAP y sigue siendo la que se usa hoy. No mezclar con el ERP ni con el
asistente de carga: esos son otros proyectos.

Meta del proyecto: que la web haga el mismo pedido que la desktop pero se pueda usar
desde cualquier lado (no atada a una sola PC). Va a un VPS y se accede desde donde sea.
IMPORTANTE: la desktop NO se apaga. Tati la sigue usando siempre. Si algun dia decide
usar la web en su lugar, es 100% decision suya y cuando quiera. Nada de apagados
programados.

## OBJETIVO: la web es un CLON de la desktop. Gemelas identicas.

No esta terminado hasta que la web haga TODO lo que hace la desktop hoy, con el
MISMO resultado. La desktop es la referencia. Recien cuando sean gemelas se sube al
VPS. Parity funcional (mismas capacidades, mismos resultados); la UI puede ser web,
no hace falta clonar el aspecto Tkinter.

## RESTRICCION: la desktop se sigue usando; casi no se toca

Tati usa la desktop v4.17 todo el tiempo. Regla:
- Por defecto, si la web difiere de la desktop, se cambia la WEB para igualar. La
  desktop es la fuente de verdad (ej: bug round(,2) -> se arreglo en la web).
- EXCEPCION (permiso de Tati): si aparece un BUG REAL (output equivocado, no "yo lo
  haria distinto"), se arregla en AMBOS lados. Antes de tocar `../app local/*.py`:
  1) backup fechado del archivo, 2) cambio igual en los dos, 3) avisar a Tati
  ("encontre X, lo arregle en los dos"). NUNCA tocar la local en silencio.
- NO replicar en la web los bugs conocidos de la desktop sin avisar. Si sale uno,
  preguntar "es bug, lo arreglo en ambos?".
- La web NO escribe la Sheet todavia: seria un segundo escritor sobre la planilla
  que la desktop esta usando. Las funciones que escriben (sync Dux, guardar
  correcciones, guardar sugerencias) van al final, con backup y confirmacion.
La web solo LEE la misma Sheet (lectura concurrente no la entorpece).

---

## Ritual de sesion (leer esto primero)

1. Al arrancar: leer este ROADMAP entero antes de tocar nada.
2. Cuando Tati diga "seguimos" / "dale" / "hola": leer este archivo y decir en que
   quedamos (seccion "Estado actual" + primer item no tachado de la etapa en curso).
3. Al cerrar sesion: tachar lo hecho ([x]), anotar lo nuevo, actualizar "Estado".
4. Tati NO programa. Hablarle en criollo, sin jerga sin traducir. El codigo y los
   commits van en ingles tecnico igual.
5. Nada se marca "listo" sin probarlo. Para pedidos: el criterio de "listo" es el
   DIFF del Excel contra la local (misma Sheet, misma semana, misma localidad).

---

## Decision de arquitectura (2026-07-20)

**Los datos se manejan igual que en la local: la Google Sheet es la fuente de
verdad. Supabase queda DESCARTADO del camino critico.**

Por que:
- La meta es sacar la app de una sola PC, no cambiar de base de datos. La Sheet ya
  vive en la nube. El unico pedazo atado a la maquina es la app que la maneja.
- Supabase obligaba a migrar la verdad de los datos (Sheets -> Postgres), validar
  esa migracion y mantener dos fuentes. Mas trabajo y mas riesgo, sin acercar la
  meta.
- Camino elegido (Opcion A): la web hace lo mismo que la local -> lee la Sheet,
  calcula faltantes, exporta Excel por proveedor. Cero migracion de datos.

Supabase puede volver como mejora futura (DB real, historial, multiusuario) mas
adelante, si alguna vez hace falta. No ahora.

---

## Estado actual (2026-07-20)

- La web es un andamiaje FastAPI + templates server-side, congelado desde marzo 2026.
- Se habia construido apuntando a Supabase y a la base v4.13. La local ya va en v4.17.
- Rutas que existen (parcial/mock): login, dashboard, setup, products (list/
  incomplete/edit), sync, orders, orders/review.
- `app/repositories/order_repository.py` ya tiene logica de faltantes (P1/P2 por
  semana) en camino mock y camino supabase. FALTA el camino "desde Sheets".
- NO existe export de Excel (el corazon de la app). `openpyxl` esta en requirements
  pero no hay una linea que lo use para el pedido.
- La app no esta corriendo (logs uvicorn en 0 bytes).

---

## Flujo de datos objetivo (igual que la local)

```
Dux API  -->  sync  -->  Google Sheet (Stock, Stock real y codigos de product)
Google Sheet  -->  web lee  -->  calcula faltantes  -->  Excel por proveedor (descarga)
```

Hojas que se usan:
- `Stock`: catalogo. Stock ideal por localidad, Proveedor 1/2, semanas.
- `Stock real y codigos de product`: stock real + costo (lo que trae Dux).

---

## Lista del clon (las 6 pestañas de la desktop)

Regla: cada funcion no se marca lista hasta que un diff contra la desktop (Sheet
real) de CERO diferencias. Depth-first: no arrancar la siguiente hasta cerrar la
anterior. Primero las de solo lectura, al final las que escriben la Sheet.

### 1. Generar pedidos (pedido semanal)
- [x] Calculo + Excel por proveedor. Diff web vs desktop: IDENTICO (San Jorge +
      El Trebol, semanas 1-4). `sheets_orders.py`, `order_export.py`.
- [ ] Flujo interactivo: tildar/destildar productos, ajustar cantidad, override
      P1/P2, tildar proveedor entero, alertas. Hoy la web exporta con los defaults
      (todo tildado, cantidad calculada). ROCA grande = plomeria de UI sobre logica
      ya verde.

### 2. Control rapido de stock (solo lectura)
- [x] Muestreo prioritario (Critico/Atencion/Control) por localidad y cantidad.
      `sheets_stock_control.py` + ruta `/control`. Diff vs desktop: IDENTICO
      (San Jorge + El Trebol x muestras 5/8/12).

### 3. Pedido extraordinario (solo lectura para calcular)
- [x] Urgencias fuera de semana. Port fiel de `cargar_pedido_extraordinario_v2`
      (con mask_completo). Diff vs desktop: IDENTICO (8 combos). Falta la UI
      interactiva (misma roca que el semanal).
- [ ] Pedido a proveedor puntual (nuevo v4.17). Port de `cargar_pedido_por_proveedor`.
- [ ] Recalibracion extra.

### 4. Base historica (lectura; el guardado escribe la Sheet)
- [ ] Top productos, top clientes, clientes a reactivar, cobros.
- [ ] Sugerir stock ideal historico (`_sugerir_stock_ideal_historico`).
- [ ] Completar proveedor faltante historico.
- [ ] (escribe Sheet) Guardar sugerencias de stock ideal / proveedores.

### 5. Sincronizar con Dux (ESCRIBE la Sheet) - va al final
- [ ] Traer de Dux, actualizar `Stock real y codigos de product`, sincronizar
      catalogo (altas/bajas). Port de `_importar_dux` / `_sync_procesar`.
      Segundo escritor de la Sheet: backup + confirmacion antes de habilitar.

### 6. Productos sin datos (ESCRIBE la Sheet) - va al final
- [ ] Detectar y corregir stock ideal / proveedor. Port de `_cargar_sin_datos` /
      `_guardar_config`. Escribe la Sheet: mismas precauciones.

## Despues del clon: subir al VPS
- [ ] uvicorn + reverse proxy. Credenciales (DUX_TOKEN + service account Google)
      como secretos en el server.

---

## Diferido (polish, no core)
- Features de julio v4.17: tarjetas colapsables, checkbox de proveedor entero,
  pedido a proveedor puntual.
- Auth real (login.html hoy es cascara).
- Nota de control de productos incompletos en el export.
- Historial de pedidos consultable.

---

## Deuda / a limpiar del andamiaje viejo
- Camino Supabase en los repositorios: queda dormido (fallback a mock). Se saca o
  se aisla cuando entre el camino Sheets, sin apuro.
- Scripts Supabase-era (`apply_migrations.py`, `bootstrap_v5.py`, `run_dux_sync.py`
  que graba en Supabase): quedan como legacy, no son el camino actual.

---

## Notas de datos criticos
- La Sheet es dato critico. Etapa 1 es SOLO LECTURA a proposito: no toca nada.
- Cualquier escritura (Etapa 2) exige backup fechado previo.

---

## Hecho / log
- 2026-07-20: decision Opcion A (Sheet como fuente de verdad, Supabase descartado
  del camino critico). Diagnostico de paridad web vs local. Limpieza de docs
  brainstorm-era (BLUEPRINT Supabase-first, READMEs). Este ROADMAP como fuente de
  verdad.
- 2026-07-20: Etapa 1 COMPLETO para pedido semanal. Nuevo: order_math.py,
  sheets_orders.py, order_export.py, ruta /orders/export, boton en review, backend
  "sheets" en config/db. Verificado con datos reales: diff web vs desktop, 8 combos
  (San Jorge + El Trebol x semanas 1-4), IDENTICO por proveedor. Bug corregido:
  round(stock_real,2) corria el borde del .1f en fraccionados (la desktop usa float
  crudo). Pendiente menor: diff del extraordinario.
