# CV NATURAL

`id`: `cv_natural` | adaptador: `php_api_custom`

## Como viene rindiendo (medido 2026-09-13)

| | |
|---|---|
| acierta el 1ro solo | 69% |
| esta entre los 5 | 83% |
| equivalencias confirmadas | 127 |
| **confirmadas que apuntan a producto inexistente** | **28 (22%)** |
| catalogo guardado | 1121 productos, actualizado 2026-05-01 |
| tiene SKU en el catalogo | no |

> 22% de las equivalencias confirmadas apuntan a productos que ya no estan en el catalogo.
> El catalogo necesita refresco.

## Como buscar en este proveedor

WooCommerce. Lo mas rapido: Store API publica `/wp-json/wc/store/v1/products?search=<x>&per_page=50`
(da id, nombre, is_in_stock). `buscar-woo.js` muestra solo 10 por termino. Los precios de la API
sin login son minoristas; los del carrito logueado son los mayoristas.

## Como nombra las cosas

`PRODUCTO – TAMANO – MARCA` (marca al final, guiones largos). Nombres con &#8211; en la API.

## Con que se traba

- El carrito armado es Woo "clasico": se corrige por Store API (`remove-item`, `update-item`
  con la `key` de la linea). carrito-woo.js no tiene accion para borrar una sola linea.
- `foto-carrito.js` es para Odoo (/shop/cart). Para CV usar `foto-pagina-tmp.js 9223 <url> /carrito/ <png>`.

## Productos trampa

- 2026-12-09: el id 1625 (barra AFA proteica banana, equivalencia de "INTEGRA BARRA BANANA Y NUEZ",
  confirmado_por_usuario) ahora es BALSAMO LABIAL NUEZ Y COCO. No se cargo; pregunta a Tati entre
  1637 BARRAS DE BANANA 15U y 4164 PROTEICAS MANI Y BANANA 10U. Barras cacao 1638 confirmadas en 15U.
- Antes de cargar, SIEMPRE pasar cada id por /wp-json/wc/store/v1/products/<id> y comparar nombre:
  carrito-woo.js no lo hace y hubiera cargado el balsamo.
- Pagina de carrito: `MSYS_NO_PATHCONV=1` delante de foto-pagina-tmp.js en Git Bash, si no "/carrito/"
  se convierte en ruta de Windows.

- 2026-11-12: el id 4526 (era Magda Fit) ahora es ACEITE COCO 220ML y el 1491 (granola proteica
  pasta de mani 250g) ahora es ACEITE DE JOJOBA. La web reusa numeros: ids viejos pueden meter
  otra cosa. Regrabados: Magda Fit 1811, granola p. mani 250g 1889.
- Barras Integra almendra-nuez / cacao / caju-arandanos pasaron de caja de 10 a caja de 15
  (mismo id 1636/1638/1639). preparar-pedido divide por 10 hasta que se regrabe el package_size.
- Granola Clasica 1K (1886) no dice ingredientes; Tati pide "granola de kilo almendra caju y
  arandanos". Tati confirmo 12/11 que es esa: equivalencia grabada.
- No vende (12/11): Integra bocaditos (mani-choco y arandanos-choco), Legume quinoa y chia,
  Wakas pastas de legumbres con chia. Integra bocaditos y galletita cacao los tiene Consciencia.
