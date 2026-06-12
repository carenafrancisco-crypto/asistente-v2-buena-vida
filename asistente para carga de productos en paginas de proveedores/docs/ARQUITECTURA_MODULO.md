# Arquitectura del modulo de carga en proveedores

Este proyecto se piensa como un modulo posterior al generador de pedidos web.

El generador decide que hay que pedir.  
El modulo de carga decide como se carga ese pedido segun el proveedor.

Durante la transicion, el generador puede ser la app local actual o la app web futura.

## Principio de desacople

El asistente no debe depender de:

- el HTML actual del generador de pedidos web;
- el formato visual de la pantalla de revision;
- el Excel exportado en una version puntual;
- nombres internos de funciones, templates o repositorios del generador.

El asistente si debe depender de un contrato estable de datos:

- proveedor;
- sucursal;
- fecha/semana;
- productos;
- cantidades finales;
- codigos internos;
- observaciones;
- modalidad de envio del proveedor.

Si en el futuro cambia el generador web, el asistente deberia seguir funcionando mientras el generador entregue el mismo contrato, o mientras exista un adaptador que convierta el nuevo formato al contrato.

Mientras se siga usando la app local, el adaptador de Excel cumple esa funcion de conversion.

## Flujo general

```text
App local o generador de pedidos web
  -> Pedido revisado por proveedor
  -> Adaptador de entrada si hace falta
  -> Contrato pedido_para_carga.v1 o formato equivalente
  -> Modulo asistente de carga
  -> Adaptador del proveedor
  -> Carrito web / WhatsApp / CSV / otro canal
  -> Revision humana final
```

## Responsabilidades

### Generador web

- Calcular faltantes.
- Aplicar reglas de semana, sucursal, stock ideal y stock real.
- Permitir revisar cantidades finales.
- Emitir un pedido estable por proveedor.

### App local actual

- Seguir generando el pedido como hasta ahora.
- Entregar Excel, texto o archivo equivalente.
- Usar un adaptador para convertir esa salida a un formato que el asistente entienda.

### Modulo asistente

- Leer el pedido estable.
- Elegir estrategia segun proveedor.
- Mantener equivalencias entre productos internos y productos del proveedor.
- Armar carrito o preparar mensaje.
- Reportar cargados, pendientes, agotados, no encontrados y dudas.

### Adaptador por proveedor

Cada proveedor tiene su propia carpeta y logica.

Ejemplos:

- `proveedores/pepino`: carga asistida en tienda Odoo.
- `proveedores/proveedor_x_whatsapp`: genera mensaje para WhatsApp.
- `proveedores/proveedor_y_csv`: genera archivo CSV si el proveedor lo acepta.

## Registro de proveedores y motores

La configuracion operativa de proveedores vive en:

- `datos/proveedores_config.json`

Ese archivo separa dos conceptos:

- **Proveedor**: Pepino, Babka, QTV, etc.
- **Motor**: `odoo`, `excel`, `whatsapp`, `manual`, etc.

Ademas conviene separar un tercer concepto:

- **Canal**: `web`, `file`, `whatsapp`, `email`, `manual`

El proveedor dice con quien se opera.
El motor dice que tecnologia o familia de interfaz usa.
El canal dice que tipo de salida o accion espera el dashboard.

La idea es no escribir una extension distinta para cada distribuidora cuando comparten plataforma. Si dos proveedores usan Odoo, deberian reutilizar el mismo motor con pequenas diferencias de configuracion.

Ejemplo conceptual:

```json
{
  "id": "pepino",
  "nombre": "PEPINO",
  "channel": "web",
  "modalidad": "web",
  "engine": "odoo",
  "adaptador": "pepino",
  "flow_type": "web_assisted",
  "output_format": "panel_text",
  "url": "https://distribuidorapepino.com.ar/shop"
}
```

El contrato `pedido_para_carga.v1` se arma leyendo ese registro. Si el proveedor no esta configurado, el pedido queda como `manual` para no romper el flujo.

Endpoints utiles:

- `/api/providers`: lista proveedores y motores conocidos.
- `/api/health`: muestra estado general, catalogo y cantidad de equivalencias confirmadas.
- `/api/dashboard-session`: devuelve la sesion del dashboard con multiples pedidos abiertos.

## Modularidad recomendada

Para evitar un backend monstruoso, la app local se debe partir en piezas chicas:

- `provider_registry`: resuelve configuracion, canal, motor y datos operativos del proveedor.
- `dashboard_state`: mantiene la sesion del dashboard, pestañas activas y seleccion para analisis.
- `catalog_store`: resuelve lectura y escritura de catalogos por proveedor.
- `server.py`: solo HTTP, validacion basica y coordinacion entre modulos.

Con esta separacion, agregar un proveedor nuevo deberia requerir primero configuracion y solo despues codigo, si realmente hace falta un adaptador nuevo.

## Regla de seguridad

El modulo puede preparar carritos, mensajes o archivos, pero la confirmacion final del pedido queda en manos de Tati o de la persona responsable.
