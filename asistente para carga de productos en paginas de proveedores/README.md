# Asistente para carga de productos en paginas de proveedores

Objetivo: funcionar como modulo posterior al generador de pedidos web, ayudando a armar carritos de compra, mensajes o archivos segun la modalidad de cada proveedor.

Regla principal del proyecto:

- El asistente carga o prepara el carrito.
- Tati revisa la orden final.
- La compra final la confirma una persona, no el asistente.
- El aprendizaje no vive en la conversacion: queda guardado en `datos/` por proveedor.
- El chat solo sirve para coordinar; la memoria real del sistema la guardan los archivos del proyecto.
- Si un proveedor nuevo repite el mismo proceso, el sistema aprende igual sin volver a explicarlo en el chat.

## Flujo esperado

1. La app local actual o el generador web calculan y revisan los pedidos.
2. Se pueden subir varios Excels al dashboard del asistente, uno por proveedor.
3. El dashboard detecta el proveedor de cada archivo y abre una pestaña por pedido.
4. Cada pestaña conserva la logica propia del proveedor: web, WhatsApp, CSV o manual.
5. El dashboard permite marcar que pedidos queres incluir en el analisis de catalogos y precios.
6. Tati revisa el carrito, mensaje, archivo o comparacion antes de confirmar.

## Estructura

- `scripts/leer_pedido_excel.py`: lee un `.xlsx` de pedido y lo convierte a JSON.
- `proveedores/pepino/`: primera logica asistida para Distribuidora Pepino.
- `proveedores/babka/`: segunda logica asistida para Distribuidora Babka.
- `datos/`: lugar sugerido para guardar pedidos convertidos, equivalencias, catálogos y resultados.
- `contratos/pedido_para_carga.v1.schema.json`: contrato estable entre generador web y asistente.
- `docs/ARQUITECTURA_MODULO.md`: criterio de integracion con el generador web.
- `docs/ENTRADAS_SOPORTADAS.md`: entrada actual por Excel y entrada futura desde app web.
- `docs/MATCHING_Y_APRENDIZAJE.md`: estrategia para matchear productos y aprender equivalencias por proveedor.
- `docs/BASE_CENTRAL_PRODUCTOS.md`: diseño de la base central Dux/Proveedor/Equivalencias.

## Proveedores web relevados

Pepino, Babka, QTV y Consciencia V usan una tienda tipo Odoo eCommerce. La pagina permite buscar productos, abrir una ficha o cargar desde listado, elegir cantidad y agregar al carrito.

Zucchi usa WooCommerce y tambien permite carga asistida desde la tienda web.

Para estos proveedores ya existe un script unico:

- `proveedores/asistente_web_unificado.user.js`

Ese script detecta automaticamente en que tienda estas y muestra el panel correcto para:

- `Pepino`
- `Babka`
- `QTV`
- `Consciencia V`
- `Zucchi`

La version actual es asistida:

- el usuario esta logueado en el proveedor;
- el asistente busca el producto;
- Tati o el usuario confirma el producto correcto cuando hay varias opciones;
- el asistente prepara/carga la cantidad;
- el carrito queda listo para revision.

## Dashboard principal

La app local del asistente ahora esta pensada como dashboard principal:

- admite cargar varios Excels `.xlsx` en una sola tanda;
- mantiene multiples pedidos abiertos a la vez, uno por pestaña;
- deja marcar que pedidos queres incluir en el analisis cruzado;
- muestra si ya hay catalogos suficientes para comparar precios entre distribuidores;
- conserva un pedido activo para seguir con la carga proveedor por proveedor.

## Base modular

La parte local esta organizada para crecer sin volver `server.py` un archivo inmanejable:

- `app_local/provider_registry.py`: registro de proveedores, canales y motores.
- `app_local/dashboard_state.py`: sesion del dashboard, pestañas y seleccion para analisis.
- `app_local/catalog_store.py`: lectura y escritura de catalogos por proveedor.
- `app_local/server.py`: rutas HTTP y coordinacion.

## Proximo bloque de motores

Motores web ya cubiertos o encaminados:

- `odoo`: Pepino, Babka, QTV, Consciencia V.
- `woocommerce`: Zucchi.

Motores/canales a seguir:

- `file`: proveedores que piden subir Excel o CSV.
- `whatsapp`: proveedores con mensaje estructurado.
- `email`: proveedores con asunto, cuerpo y adjuntos.
- `manual`: fallback cuando todavia no existe adaptador.

## Prueba inicial creada

Con el archivo `PEDIDO - PEPINO.xlsx` se generaron:

- `datos/pedido_pepino_generado.json`: pedido estructurado completo.
- `datos/pedido_pepino_para_panel.txt`: listado simple para pegar en el panel del asistente Pepino.

Para generar esos archivos con otro pedido:

```powershell
python scripts/leer_pedido_excel.py "C:\ruta\PEDIDO - PROVEEDOR.xlsx" --output datos\pedido.json --panel-output datos\pedido_para_panel.txt
```

Si `python` no aparece en la terminal de Codex, usar la ruta completa instalada:

```powershell
& "C:\Users\Usuario\AppData\Local\Programs\Python\Python313\python.exe" scripts\leer_pedido_excel.py "C:\ruta\PEDIDO - PROVEEDOR.xlsx" --output datos\pedido.json --panel-output datos\pedido_para_panel.txt
```

## Base central y aprendizaje

- La base central se puede refrescar manualmente desde Dux con el boton del dashboard.
- Los productos aprendidos desde cada proveedor guardan `sku`, `precio`, `descripcion` y `url` cuando existen.
- La memoria del sistema queda en `datos/` por proveedor, no en la conversacion.
