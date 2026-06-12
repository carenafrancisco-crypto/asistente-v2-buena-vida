# Entradas soportadas

El modulo debe funcionar con dos caminos de entrada.

## 1. Entrada actual: pedido generado por la app local

Mientras la app web no este completa, el flujo principal sigue siendo:

```text
App local / proceso actual
  -> Excel de pedido por proveedor
  -> scripts/leer_pedido_excel.py
  -> datos/pedido_*.json y datos/pedido_*_para_panel.txt
  -> Asistente del proveedor
```

Ejemplo:

```powershell
python scripts/leer_pedido_excel.py "C:\ruta\PEDIDO - PEPINO.xlsx" --output datos\pedido_pepino.json --panel-output datos\pedido_pepino_para_panel.txt
```

Esta entrada sirve para trabajar ya, sin esperar a que el generador web este listo.

## 2. Entrada futura: pedido emitido por el generador web

Cuando la app web este lista, el flujo ideal sera:

```text
Generador de pedidos web
  -> Contrato pedido_para_carga.v1
  -> Asistente del proveedor
```

El asistente no deberia saber si el pedido vino de la app local, de un Excel o de la app web. Su entrada interna debe terminar normalizada al contrato estable.

## Regla de compatibilidad

Todo adaptador nuevo debe intentar producir o aceptar el mismo formato conceptual:

- proveedor;
- producto interno;
- cantidad final;
- unidad;
- stock real si existe;
- observaciones;
- equivalencia con producto del proveedor si ya esta confirmada.

Asi el trabajo hecho para Pepino sigue sirviendo aunque cambie el origen del pedido.

## Navegador y login del proveedor

El asistente no debe guardar usuarios ni contrasenas de proveedores.

Para proveedores web como Pepino:

- Tati sigue usando Chrome.
- Tati mantiene iniciada su sesion como siempre.
- La app local abre la pagina del proveedor en Chrome con el perfil `Buena Vida Tienda`.
- En esta computadora, ese perfil corresponde internamente a `Profile 6`.
- El modulo de Pepino trabaja sobre esa pagina ya logueada.
- Si la sesion expiro, Tati inicia sesion manualmente y luego continua.
