# BENSOR DISTRIBUIDORA

`id`: `bensor_distribuidora` | adaptador: `woocommerce`

## Como viene rindiendo (medido 2026-09-13)

| | |
|---|---|
| acierta el 1ro solo | 66% |
| esta entre los 5 | 89% |
| equivalencias confirmadas | 85 |
| **confirmadas que apuntan a producto inexistente** | **3 (4%)** |
| catalogo guardado | 239 productos, actualizado 2026-05-01 |
| tiene SKU en el catalogo | si |



## Como buscar en este proveedor

- `/?s=<termino>&post_type=product` anda (probado 2026-12-01 con "arbanit", "pampa vida").
  Si hay un solo resultado salta directo a la ficha. Muestra "N disponibles" (stock).

## Como nombra las cosas

- Marca en el medio: "Pan Rustico La Francia Multicereal", "Leche Pampa Vida de Almendra...".
- Renombra productos sin cambiar el id: el 2026-12-01 los alfajores Doninas pasaron de
  "12 x 40 grs" a " x 40 grs" (id 11978/11980/11982). Son SUELTOS a $780, no caja.
  carrito-woo.js lo marca "entro OTRO producto": es falso, comparar id y precio.

## Con que se traba

- `foto-carrito.js` no sirve para Bensor: arma la url de Odoo y saca foto de un 404.
  Para leer el carrito con precios: navegar a `/carrito/` y leer el texto de la pagina.
- Para BAJAR una cantidad: boton "Reducir la cantidad de ..." en /carrito/ (la Store API ve vacio).
- Login: `node login-proveedor.js bensor_distribuidora et|sj`. La cuenta se ve como
  BUENAVIDA.SANJORGE aun para El Trebol (es la compartida).

## Productos trampa

- Pepas La Francia "x kg": el pedido ET pide 17-22 kg de cada una todas las veces. Es normal.
- "ARBANI ALFAJOR BANADO CHOCO CON DDL" y "ARBANIT ALFAJOR RELLENO DE DDL" van los dos a
  "Arbajor Relleno de dulce de leche x 6" (equivalencia de Tati). Bensor no tiene banado.
  Tati 2026-12-01: es el MISMO producto, va 1 caja. Grabado en memoria/duplicados.json (L-042).
- Pan Rustico Calabaza ya no esta; hay "Rustico Seleccion Calabaza y Mascabo" (otra linea).
- Cubanito pistacho Arbanit (5023): solo display x12 ($9.145 el 9/12). Aplicar C-013 (6 de 12 = no).
- Boccone cookies (6450/6452/6454) pasaron a "... Boccone 130gr" el 9/12: mismo id, $1.805 suelta.
- Nuestros Sabores Papas Thai x 80 grs (6848) = "PAPAS CON PICANTE THAI" (grabada 9/12, unica Thai).
- Carrito muestra "Caja por 12/16 Unidades -5%" (aceites de coco, pasta de mani): es oferta, no caja.
- Agotados el 9/12 (no es para siempre, C-015): pita chips Almadre (las 3), snack Almadre tomate,
  pasta de mani con semillas.
- Pampa Vida vainilla: no la tiene. La sugerencia apuntaba a la sin azucar: mal.
- Levex viene en blister x 25 pares.
