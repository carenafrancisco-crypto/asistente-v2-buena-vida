# Pendientes para terminal

Lo que el piloto no pudo resolver solo y necesita que alguien meta mano al codigo.
Lo escribe el piloto al final de cada corrida. Se trabaja despues con Claude Code.

Formato por entrada: que paso, que intente, que hace falta.

---

## Abierto


### P-002 - El buscador de Almacen del Celiaco no se puede usar como en los otros

**Que pasa:** en Pepino y Consciencia Vegana (ambos Odoo) se busca con una URL
(`/shop?search=termino`) y los productos son enlaces normales que se leen del HTML.
Almacen del Celiaco no: el buscador es un formulario POST con campo `textBuscador` y accion
vacia, y la grilla de productos no tiene enlaces con `cod=` en el HTML. Los enlaces son
`javascript:void(0)` y los productos se arman por JavaScript.

**Que intente:**
- `/index.php?bus=<termino>` y `/index.php?buscar=<termino>`: la pagina carga bien y con la
  sesion mayorista activa, pero no aparece ningun producto ni ningun enlace con `cod=`.
- Llenar el input `textBuscador` y hacer `form.submit()`: la pagina no navega.

**Lo que SI funciona:** el login por CUIT (`#usuarioMayorista`, campo `cuit`). Verificado:
la pagina dice "MAYORISTA: CARENA FRANCISCO" y muestra el saldo de la cuenta.

**Que hace falta:** entender como Almacen lista y busca productos. Dos caminos:
1. Mirar el HAR que ya existe en la raiz del modulo (`tienda.almacendelceliaco.com.ar.har`,
   13MB, de mayo) para ver que request hace el buscador de verdad.
2. Mirar como lo resuelve la extension, que SI carga productos de Almacen hoy
   (`web-unified-content.js`, adaptador `php_custom_almacen_del_celiaco`).

La extension ya sabe hacerlo. Lo mas rapido es leer como lo hace ella en vez de reinventarlo.

**Bloquea:** trabajar los 627 pendientes de Almacen contra la web. Mientras tanto solo se
puede usar el catalogo aprendido de junio, que es el mas fresco que hay pero igual tiene
3 meses.

---


### P-001 - El endpoint de equivalencias no verifica la evidencia, confia en quien llama

**Que pasa:** `assign_manual_equivalence` (`app_local/server.py`) acepta un nombre y una URL
"override" sin chequear nada contra una pagina real. Hoy esa puerta esta pensada para que la
abra Tati a mano, donde la confianza esta justificada. Un piloto autonomo que se auto-evalua
la evidencia puede grabar cualquier cosa.

**Que hace falta:** que el servidor exija, cuando quien llama NO es Tati, o bien un match real
de catalogo (`lookup.found == true`), o bien un campo de evidencia (URL leida + nombre + pack +
precio) que el servidor pueda cotejar antes de escribir. Toca `server.py` y `matcher_store.py`.

**Bloquea:** el punto 5 de la spec (que el piloto confirme equivalencias solo). Hasta que esto
exista, el piloto propone y Tati confirma.

---

## Resuelto

_(se mueven aca con la fecha y el commit que lo arreglo)_
