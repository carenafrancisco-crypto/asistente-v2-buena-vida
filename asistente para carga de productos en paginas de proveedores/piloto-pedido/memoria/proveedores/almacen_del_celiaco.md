# ALMACEN DEL CELIACO

`id`: `almacen_del_celiaco` | adaptador: `php_custom`

## Como viene rindiendo (medido 2026-09-13)

| | |
|---|---|
| acierta el 1ro solo | 84% |
| esta entre los 5 | 95% |
| equivalencias confirmadas | 511 |
| **confirmadas que apuntan a producto inexistente** | **23 (5%)** |
| catalogo guardado | 2067 productos, actualizado 2026-06-21 |
| tiene SKU en el catalogo | si |

> El que mejor rinde y el unico con catalogo fresco. Todos los productos tienen SKU.
> La URL de producto es `/index.php?cod=<codigo>`. El POST al carrito necesita el header
> `X-Requested-With: XMLHttpRequest`.

## Como buscar en este proveedor

- `buscar-almacen.js <puerto> terminos.json` (lista de strings). Una palabra sola: la marca
  ("crisppino", "smams") o la mas rara ("oblea", "surtidas"). Devuelve como mucho 15 por
  busqueda: si la marca tiene mas, buscar por otra palabra.
- Sin pagina de carrito. Total y lineas: `/carritoJson.php?action=show` (campos `importe`,
  `subtotal`, y `total` del carrito). El script de `armar.js` todavia dice "total ?".
- Corrida ET 2026-11-10: 112 de 125 en ~15 min en total, $957.450, sin cajas infladas.
- Cargar arriba de lo que cargo uno mismo en la misma corrida: `cargar ... --igual-cargar`.
- Un "no esta" cambia de una semana a otra: el 9/11 no habia obleas Santa Maria, el 10/11 si.

## Como nombra las cosas

_(completar: patrones de nombre. Ej: pone la marca al final, usa "X 500g" con espacios,
abrevia de tal forma...)_

## Con que se traba

_(completar: selectores que fallan, pasos que hay que repetir, timeouts)_

## Productos trampa

_(completar: duplicados, variantes que se confunden, packs con minimo de compra)_
