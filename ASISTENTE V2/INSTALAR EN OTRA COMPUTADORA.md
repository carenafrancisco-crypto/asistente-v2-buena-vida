# Instalar en otra computadora

El repositorio trae todo el sistema: generador, app web, piloto, boletas, equivalencias y el plan.
Lo que NO trae, a proposito:

| Que falta | Donde va | De donde sacarlo |
|---|---|---|
| Claves de Dux, IA y logins de proveedores | `asistente para carga de productos en paginas de proveedores/.env` | Copiarlo a mano de la PC de siempre |
| Clave de Dux | `.env` y `app local/.env` | Igual |
| Google y Dux de la app web | `app web/.env` | Igual; revisar `GOOGLE_CREDENTIALS_PATH` |
| Credencial de Google | `app local/glass-setting-*.json` | Igual |
| Historial de ventas y clientes | `app local/BASE DE DATOS DE VENTAS HISTORICAS Y CLIENTES/` | Igual, solo si hace falta |

**Pasar las claves por un medio privado. Nunca por el repositorio.**

## Pasos

1. Instalar Git, Python, Node, Google Chrome y Claude Code. Python: tildar "Add Python to PATH".
2. Bajar el repositorio:

       git clone https://github.com/carenafrancisco-crypto/asistente-v2-buena-vida.git

3. Copiar las claves de la tabla.
4. `app local`: doble click en `INSTALAR.bat`.
5. `app web`: `pip install -r requirements.txt`.
6. Asistente: `pip install openpyxl`. Si al arrancar falta otra libreria, instalarla igual.
7. Abrir `piloto-pedido/HACER PEDIDO.bat`. La primera vez hay que entrar a cada proveedor: las
   sesiones viven en el Chrome de cada computadora (`node login-proveedor.js <proveedor> <sj|et>`).
8. Para que el piloto no pida permiso a cada rato: copiar
   `piloto-pedido/PERMISOS - copiar a punto claude.json` a `piloto-pedido/.claude/settings.local.json`
   y revisar las rutas `C:/Users/...`, que son de la PC de siempre.

## Que no viaja y se vuelve a generar

- Sesion del asistente y marcas de carritos armados: `HACER PEDIDO` y `armar.js` las vuelven a crear.
- Excel de pedidos: se generan en el escritorio de cada computadora.
- Publicacion por Tailscale: `tailscale serve --bg --https=8765 8765`, si esa PC la va a publicar.

## Si se usan dos computadoras

Antes de empezar en una: `git pull`. Al terminar: guardar y subir. Las equivalencias se aprenden en un
archivo, asi que si dos computadoras aprenden a la vez, hay que unir los cambios.
