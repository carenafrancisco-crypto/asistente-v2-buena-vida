# Blueprint V5 Web

## 1. Qué es V5

V5 debe nacer como una app web nueva, separada de la desktop `v4.13`, con foco en:

- simplicidad
- bajo riesgo
- claridad operativa
- crecimiento ordenado

La idea no es copiar la desktop tal cual, sino separar bien las piezas importantes del negocio para que después podamos sumar funciones sin volver a caer en un archivo gigante con todo mezclado.

## 2. Qué aprendimos de v4.13

La versión desktop actual resuelve estos bloques reales del negocio:

- pedidos semanales
- pedidos extraordinarios
- sincronización de stock con Dux
- control rápido de stock
- productos con datos incompletos
- lectura de base histórica

También muestra algo importante: hoy el sistema depende de varias fuentes a la vez:

- Dux como origen operativo de stock y catálogo
- Google Sheets / Drive como base editable actual
- carpetas locales con exportaciones históricas
- generación de Excel como salida práctica del pedido

Eso significa que la migración correcta no es "tirar todo y cambiar de golpe", sino pasar por una transición ordenada.

## 3. Estrategia técnica recomendada

## Decisión

Conviene arrancar con:

- FastAPI como app principal
- páginas web simples renderizadas por FastAPI
- Supabase como base de datos, auth y storage
- JavaScript mínimo

## Por qué esta estrategia es la mejor acá

- Es más simple que tener un frontend complejo separado desde el día 1.
- Evita sobrearquitectura.
- Permite salir rápido con algo usable.
- Mantiene el backend y las reglas del negocio bien ordenadas.
- Si más adelante hace falta un frontend más potente, se puede sumar sin tirar el backend.

## Lo que no conviene hacer ahora

- no conviene meter microservicios
- no conviene separar backend y frontend en dos proyectos grandes de entrada
- no conviene arrancar por Pareto, clientes o IA
- no conviene intentar migrar todo histórico antes de validar el flujo principal

## 4. Estructura de carpetas del proyecto

```text
buena-vida-v5-web/
├─ app/
│  ├─ api/
│  │  ├─ auth.py
│  │  ├─ products.py
│  │  ├─ suppliers.py
│  │  ├─ stock.py
│  │  ├─ orders.py
│  │  └─ sync.py
│  ├─ core/
│  │  ├─ config.py
│  │  ├─ security.py
│  │  └─ db.py
│  ├─ models/
│  │  └─ domain models / enums
│  ├─ repositories/
│  │  └─ acceso a datos en Supabase/Postgres
│  ├─ schemas/
│  │  └─ request/response schemas
│  ├─ services/
│  │  ├─ product_service.py
│  │  ├─ stock_service.py
│  │  ├─ order_service.py
│  │  ├─ sync_dux_service.py
│  │  └─ export_service.py
│  ├─ templates/
│  │  ├─ login.html
│  │  ├─ dashboard.html
│  │  ├─ orders/
│  │  ├─ products/
│  │  └─ sync/
│  ├─ static/
│  │  ├─ css/
│  │  └─ js/
│  └─ main.py
├─ docs/
│  └─ BLUEPRINT_V5.md
├─ scripts/
│  ├─ import_from_v413.py
│  ├─ bridge_sheet_to_supabase.py
│  └─ compare_weekly_orders.py
├─ supabase/
│  ├─ migrations/
│  └─ seed/
└─ tests/
   ├─ unit/
   └─ integration/
```

## Regla importante

La lógica del negocio no debe ir pegada a la pantalla.

Eso significa:

- la pantalla pide una acción
- el servicio decide la lógica
- el repositorio accede a la base

Con eso evitamos que V5 termine como un archivo enorme difícil de mantener.

## 5. Módulos principales

## Módulo 1: Auth y usuarios

Responsabilidad:

- login
- sesión
- permisos básicos

Para el MVP alcanza con roles simples:

- `admin`
- `operaciones`
- `compras`
- `consulta`

## Módulo 2: Catálogo

Responsabilidad:

- productos
- proveedores
- relación producto-proveedor
- proveedor principal y secundario
- unidad o fraccionado

Este módulo reemplaza la parte estructural que hoy vive en las hojas `Stock` y `proveedores datos`.

## Módulo 3: Stock por sucursal

Responsabilidad:

- stock real por sucursal
- stock ideal por sucursal
- costo último conocido
- fecha de última sincronización

Sucursales iniciales:

- San Jorge
- El Trébol

## Módulo 4: Sync con Dux

Responsabilidad:

- traer productos y stock desde Dux
- registrar corrida de sincronización
- detectar altas, bajas y cambios
- guardar costos

Punto clave:

la importación debe dejar trazabilidad. Siempre tiene que quedar registrado:

- cuándo corrió
- cuántos productos trajo
- si falló
- qué cambió

## Módulo 5: Pedidos semanales

Responsabilidad:

- elegir sucursal
- elegir semana
- elegir umbral
- calcular sugerencias
- agrupar por proveedor
- permitir ajuste antes de confirmar
- exportar pedido

Este es el corazón del MVP.

## Módulo 6: Pedidos extraordinarios

Responsabilidad:

- elegir sucursal
- elegir semana
- elegir umbral
- detectar faltantes urgentes fuera del pedido semanal
- agrupar por proveedor
- permitir ajuste antes de confirmar
- exportar pedido

Punto importante:

no conviene dejarlo muy atrás porque comparte casi toda la base con el pedido semanal:

- catálogo
- stock por sucursal
- proveedores
- costos
- exportación

La diferencia fuerte está en la regla de selección, no en la arquitectura.

Por eso, para Buena Vida, conviene que semanal y extraordinario nazcan muy cerca entre sí.

## Módulo 7: Calidad de datos

Responsabilidad:

- detectar productos sin proveedor
- detectar proveedor no registrado
- detectar stock ideal faltante
- permitir corregir desde la web

Esto reemplaza la pestaña de `Productos sin datos`, que hoy es muy útil operativamente.

## Módulo 8: Exportación y archivos

Responsabilidad:

- generar Excel o CSV
- subir archivo a Supabase Storage
- dejar link para descargar

No hace falta empezar con WhatsApp automatizado ni con envío complejo.
Primero hay que asegurar que el pedido se calcule bien y salga limpio.

## Módulos futuros, no MVP

- control rápido de stock
- ventas históricas
- Pareto
- clientes
- tareas / marketing / IA

## 6. Modelo de datos inicial

## Tablas iniciales que sí conviene crear ya

### `profiles`

Extiende los usuarios autenticados.

Campos clave:

- usuario
- nombre
- rol
- activo o no

### `locations`

Representa sucursales.

Campos clave:

- código
- nombre
- depósito Dux asociado

### `suppliers`

Representa proveedores.

Campos clave:

- nombre
- nombre normalizado
- WhatsApp
- semanas activas de pedido
- canal de contacto

### `products`

Representa productos del catálogo.

Campos clave:

- código / SKU
- nombre
- tipo de unidad
- si está activo
- referencia externa a Dux

### `product_suppliers`

Relación entre producto y proveedor.

Campos clave:

- producto
- proveedor
- prioridad 1 o 2

### `product_location_settings`

Configuración por producto y sucursal.

Campos clave:

- stock ideal
- producto activo o no para esa sucursal

### `stock_snapshots`

Histórico de stock real y costo por producto y sucursal.

Campos clave:

- producto
- sucursal
- stock real
- costo
- origen
- fecha de captura

### `sync_runs`

Registro de corridas de sincronización o importación.

Campos clave:

- origen
- estado
- inicio
- fin
- métricas
- error si hubo

### `purchase_orders`

Cabecera de pedido.

Campos clave:

- tipo de pedido
- estado
- sucursal
- proveedor
- semana
- umbral
- total
- archivo exportado

### `purchase_order_items`

Detalle de pedido.

Campos clave:

- pedido
- producto
- cantidad sugerida
- cantidad final
- stock real
- stock ideal
- costo unitario

## Tablas que no conviene crear todavía

No porque no sirvan, sino porque hoy agregarían ruido:

- clientes
- ventas históricas completas
- Pareto persistido
- tareas
- marketing
- IA

Eso se suma cuando el flujo de compras ya esté estable en V5.

## 7. Pantallas mínimas para un MVP real

Estas son las pantallas mínimas que sí harían que V5 sea utilizable de verdad:

## 1. Login

Simple y limpio.

## 2. Dashboard

Debe responder rápido estas preguntas:

- cuándo fue la última sync con Dux
- cuántos productos tienen datos incompletos
- si hay pedidos recientes
- accesos rápidos

## 3. Productos y configuración

Lista de productos con:

- código
- nombre
- proveedor principal
- proveedor secundario
- stock ideal por sucursal
- estado

## 4. Productos incompletos

Vista filtrada de lo que falta corregir.

Esta pantalla es clave porque evita errores antes del pedido.

## 5. Sync con Dux

Pantalla con:

- botón de sincronización
- estado actual
- resumen de cambios
- log simple

## 6. Generar pedido semanal

Flujo:

- elegir sucursal
- elegir semana
- elegir umbral
- calcular sugerencias
- revisar por proveedor
- ajustar cantidades

## 7. Generar pedido extraordinario

Flujo:

- elegir sucursal
- elegir semana
- elegir umbral
- calcular urgencias fuera del semanal
- revisar por proveedor
- ajustar cantidades

## 8. Revisión y exportación

Antes de confirmar hay que ver:

- total de productos
- total estimado
- proveedores involucrados
- archivo a descargar

La misma pantalla de revisión puede servir para semanal y extraordinario, cambiando las reglas de cálculo.

## 9. Historial de pedidos

Lista simple de pedidos generados:

- fecha
- sucursal
- proveedor
- tipo
- estado
- descarga

## Qué no pondría en el MVP inicial

- clientes
- Pareto
- histórico completo
- automatizaciones complejas

No porque no importen, sino porque no son el primer cuello de botella.

## 8. Estrategia de migración desde v4.13 a V5

La migración correcta es por capas.

## Etapa A: congelar la desktop como sistema estable

La `v4.13` sigue operativa y no se toca.

Eso ya está alineado con tu pedido.

## Etapa B: importar estructura maestra a Supabase

Primera carga desde lo que hoy existe:

- `Stock`
- `proveedores datos`
- `Stock real y codigos de product`

Objetivo:

tener en Supabase la misma base de productos, proveedores y parámetros con la que hoy trabaja la desktop.

## Etapa C: bridge temporal desde el sistema actual

Mientras V5 todavía no sea fuente principal, conviene tener un importador puente:

- lee la data actual
- la sube a Supabase
- no escribe de vuelta en la desktop

Importante:

la transición debe ser de una sola dirección al principio.

No conviene hacer sincronización bidireccional. Eso aumenta muchísimo el riesgo.

## Etapa D: comparar resultados de pedido semanal

Antes de usar V5 en producción:

- correr mismo local
- misma semana
- mismo umbral
- comparar resultado V4.13 vs V5

Qué queremos validar:

- mismos productos sugeridos
- cantidades iguales o explicables
- mismo proveedor asignado
- mismo total estimado

## Etapa E: salida controlada

Primero usar V5 solo para:

- sync
- catálogo
- calidad de datos

Luego pasar a:

- pedido semanal
- pedido extraordinario

Y recién después:

- histórico y analítica adicional

## Etapa F: apagar dependencias viejas de forma gradual

Cuando V5 ya sea confiable:

- dejar de editar productos en Sheets
- dejar Supabase como fuente principal
- mantener V4.13 solo como respaldo temporal

## 9. Orden de implementación por etapas

## Fase 0: fundación

Hacer primero:

- estructura del proyecto
- configuración FastAPI
- conexión a Supabase
- auth básica
- modelo de datos inicial

Resultado:

base lista para construir sin rehacer nada después.

## Fase 1: catálogo y calidad de datos

Hacer:

- productos
- proveedores
- relación producto-proveedor
- stock ideal por sucursal
- pantalla de productos incompletos

Resultado:

V5 ya puede ordenar y limpiar la base maestra.

## Fase 2: sync con Dux

Hacer:

- conexión a Dux
- corrida manual
- persistencia de stock y costo
- log y resumen

Resultado:

V5 ya puede alimentarse sola sin depender del pegado manual.

## Fase 3: pedidos operativos

Hacer:

- cálculo de pedido semanal
- cálculo de pedido extraordinario
- agrupación por proveedor
- revisión
- exportación
- historial

Resultado:

primer MVP realmente útil para operar compras normales y urgentes.

## Fase 4: salida controlada

Hacer:

- comparación V4.13 vs V5
- ajustes finos
- uso operativo en un flujo real

Resultado:

pasaje con bajo riesgo.

## Fase 5: histórico, Pareto, clientes

Con la operación de compras ya estable, sumar:

- importación histórica
- ranking de productos
- clientes
- Pareto

## Fase 6: tareas / marketing / IA

Esto va al final.

Solo conviene cuando:

- la base está limpia
- las compras están estables
- el histórico ya vive en la nueva plataforma

## 10. Qué conviene hacer primero y qué dejar para después

## Hacer primero

- estructura limpia del proyecto
- auth
- catálogo
- proveedores
- stock ideal por sucursal
- productos incompletos
- sync con Dux
- pedido semanal
- pedido extraordinario

## Dejar para después

- control rápido de stock
- histórico completo
- Pareto
- clientes
- tareas
- marketing
- IA

## Priorización real

Si solo pudiéramos elegir una cadena de valor para lanzar bien, sería esta:

`sync con Dux -> catálogo correcto -> pedido semanal -> pedido extraordinario -> exportación`

Esa cadena resuelve el problema más operativo y te da una base sólida para todo lo demás.

## 11. Recomendación final

La mejor estrategia para Buena Vida V5 es:

1. arrancar con una web monolítica simple en FastAPI
2. usar Supabase como núcleo de datos, auth y archivos
3. migrar primero catálogo + stock + pedidos semanales y extraordinarios
4. mantener la desktop como respaldo mientras comparamos resultados
5. sumar lo histórico y lo analítico recién cuando la operación base ya esté firme

En otras palabras:

V5 no debería nacer como "la app definitiva con todo".
Debería nacer como "la nueva columna vertebral de compras y stock", bien hecha, chica y extensible, contemplando desde el arranque tanto el flujo semanal como el extraordinario.
