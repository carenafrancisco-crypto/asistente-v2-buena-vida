# Lecciones - reglas que valen para todos los proveedores

Se escribe cuando el piloto se equivoca: la regla que hubiera evitado el error.
Si el mismo error aparece 3 veces, no es error de ejecucion, es problema de especificacion.
Escalarlo a Tati en vez de seguir parchando.

Formato: una leccion por bloque. Corto. Si una leccion ya no aplica, borrarla.

---

## L-001 - Confianza alta no es lo mismo que acierto

**Origen:** medido 2026-09-13 sobre las 1229 equivalencias confirmadas.

Caso: `DELICEL PREMEZCLA PARA PAN 500G`. La heuristica puso primero
`PREMEZCLA PARA PAN INTEGRAL X 500g DELICEL` con **0.870 de confianza**. El correcto era
`POLVO PAN X 500 G DELICEL MIX`, que salio 0.360.

**Regla:** nunca grabar una equivalencia porque la confianza sea alta. Grabar solo con
evidencia objetiva (SKU exacto, o ficha abierta con nombre + pack + precio coincidentes).

---

## L-002 - Un token de mas a veces cambia el producto y a veces no

**Origen:** medido 2026-09-13. Se implemento un filtro que descartaba candidatos que agregaban
una variante no pedida. Resultado: rompio 76 casos para arreglar 9 (balance -67).

El proveedor escribe "sin gluten", "vegano", "sin azucar" donde Buena Vida no lo escribe.
Ahi el token de mas NO cambia el producto. Pero "integral" SI lo cambia.

Tokens que rompen casos que hoy andan bien: vegano (7), azucar (6), gluten (6),
chocolate (4), integral (4).

**Regla:** no hay regla de texto que resuelva esto. Es criterio de producto, caso por caso.
Preguntarse: "esta caracteristica hace que sea otro producto, o es solo como lo describe
este proveedor?"

---

## L-003 - El catalogo guardado miente

**Origen:** medido 2026-09-13. 133 de 1229 equivalencias confirmadas (11%) apuntan a productos
que ya no existen en el catalogo aprendido. QTV al 100%, CV Natural 22%, ConscienciaV 16%.

Causa: un scrape parcial piso un catalogo bueno y no aviso.

**Regla:** cuando navegas en vivo, la pagina del proveedor gana sobre el catalogo guardado.
Si el catalogo dice una cosa y la pagina dice otra, la pagina tiene razon. Y anotalo, porque
significa que ese catalogo hay que refrescarlo.

---

## L-004 - Ante duda, no elegir

**Regla:** si hay dos candidatos parecidos y no hay evidencia que los separe, no elijas.
Mandalo a revision de Tati.

Un "no se" que Tati mira cuesta 30 segundos. Un match confiado y equivocado se graba como
verdad y se repite en todos los pedidos siguientes por el escalon 0, sin que nadie lo mire.
