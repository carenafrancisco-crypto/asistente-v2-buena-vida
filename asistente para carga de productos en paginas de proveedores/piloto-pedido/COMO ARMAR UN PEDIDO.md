# Como armar un pedido, paso por paso

Escrito el 2026-09-14, despues de tardar diez horas en armar cuatro pedidos que tendrian
que haber salido en una. Esto es lo que habria que haber hecho.

Leer primero la seccion "QUE SOS" de `CLAUDE.md`. Esto es el como; eso es el por que.

---

## Antes de empezar

```
curl http://127.0.0.1:8765/api/health                  el backend responde
curl http://127.0.0.1:<puerto>/json/version            el Chrome esta
```

Puertos: **9222 = EL TREBOL**, **9223 = SAN JORGE**.

Cuentas, para verificar que no te equivocaste de sucursal:

| Sucursal | Pepino | Consciencia V |
|---|---|---|
| SAN JORGE | Tatiana Cañeti | Tatiana Cañeti |
| EL TREBOL | Melani Huens | Melani |

En Dux las sucursales figuran con nombre de persona: **MELANI = El Trebol**,
**CASA CENTRAL TATIANA + FRANCISCO = San Jorge**.

---

## 1. Cargar el pedido

Los Excel estan en el escritorio, ordenados por sucursal. No hay que subir nada:

```
C:\Users\Usuario\Desktop\PEDIDOS GENERADOS <SUCURSAL>\        semanales
C:\Users\Usuario\Desktop\PEDIDOS EXTRAORDINARIOS <SUCURSAL>\  puntuales
```

Se listan los mas nuevos numerados, Tati elige, y se cargan:

```
POST http://127.0.0.1:8765/api/parse-xlsx?filename=<nombre>   (el archivo crudo en el body)
```

Tarda 25 a 50 segundos por pedido. Avisarle que espere.

## 2. Mirar el carrito ANTES de cargar nada

```
node carrito-odoo.js <puerto> <urlBase> ver
```

Si tiene cosas, **preguntarle a Tati** si las borra o si es un pedido suyo sin comprar.
Nunca vaciarlo por cuenta propia. Si dice que si:

```
node carrito-odoo.js <puerto> <urlBase> vaciar --confirmar
```

## 3. Lo que ya tiene equivalencia

Sale de `contract.items[].match_proveedor` con `estado: confirmado`. Eso es gratis y
resuelve mas o menos dos tercios.

**Siempre pasar por el resolver antes de cargar.** El ID guardado no es el que quiere el
carrito: medido, cambiaba en 31 de 64 productos.

```
node resolver-id-odoo.js <puerto> <urlBase> items.json salida.json
```

## 4. Lo que no tiene equivalencia: buscarlo A MANO

Aca es donde se gana o se pierde el dia. **Buscar de a uno, mirando.** No escribir filtros.

```
node buscar-odoo.js <puerto> <urlBase> terminos.json
```

- **Un termino corto y distintivo**, la marca o la palabra mas rara. Con frases de tres
  palabras el buscador de Odoo hace AND y no encuentra nada: de 65 busquedas, 57 devolvian
  la categoria "Alacena" del menu en vez de productos.
- **Ojo con como escribe el proveedor.** Pepino pone "ENTRENUTS" todo junto. Consciencia
  pone la marca al final y a veces solo en la foto. Tati: *"sos muy literal, BUSCA MEJOR"*.
- Si NINGUN producto de una marca aparece, no preguntes producto por producto: el proveedor
  designado en Dux debe estar mal. **Una sola pregunta por la marca** (C-016).
- Si hay dos candidatos y no podes separarlos con evidencia, **no elijas**: va a Tati.

**Grabar la equivalencia solo con la ficha abierta y coincidiendo** nombre, tamaño y marca.
Nunca por confianza propia (CONSTITUCION seccion 3).

## 5. La cantidad. Aca esta el 90% de los errores

Tres cosas distintas, y hay que mirar las tres:

**a) ¿Viene en kilos o en unidades?**

| El pedido dice | Significa | Cargas |
|---|---|---|
| `{"valor": 10, "unidad": ""}` | 10 unidades | mirar (b) |
| `{"valor": 150, "unidad": "kg"}` | 150 KILOS | `redondear(150 / tamaño del pack)` |

Se redondea **al mas cercano**, no siempre arriba (C-004). Minimo 1.
El 14/09 se cargaron 150 bolsas de 25 kg = 3.750 kg porque se leyo el 150 como bolsas.

**b) ¿El pack del proveedor trae varias unidades?**

Si el nombre dice "Caja x12", "x 10u", "Display x 12", **hay que dividir**:

```
packs = piso(unidades / por_pack) + 1 si lo que sobra es >= 60% del pack   (C-013)
```

12 alfajores con caja de 12 es **1 caja**, no 12. Esto dejo un carrito en 9 millones.

**c) ¿El proveedor impone un minimo?**

Lo dice en el aviso de la respuesta: *"tiene una cantidad minima de 3"*. No es un fallo, la
cantidad queda ajustada. Va al informe porque le cambia el costo a Tati.

## 6. Cargar

```
node carrito-odoo.js <puerto> <urlBase> cargar items.json --confirmar
```

**`add_qty` SUMA.** Si cargas el mismo producto en dos pasadas, queda al doble. Si hubo
varias pasadas, al final recalcular desde el pedido cuanto tiene que haber de cada producto
del PROVEEDOR -- sumando todas las lineas que apuntan a el -- y fijarlo:

```
node carrito-odoo.js <puerto> <urlBase> corregir arreglos.json --confirmar
```

`set_qty` sirve para BAJAR. Para SUBIR es peligroso: si no hay stock deja la linea en CERO
y perdes lo que ya tenias (L-011).

## 7. Verificar MIRANDO

No es opcional y no es el ultimo paso por importancia:

```
node foto-carrito.js <puerto> <urlBase> foto.png 900 0
```

Y mirar la foto. Chequear:

1. **El total.** Arriba de $2.000.000 hay algo mal (C-011, subido de 1 a 2 millones el 2026-11-09). Pepino es el unico que llega
   legitimamente a ese monto.
2. **La cuenta**, arriba a la derecha. Que sea la de la sucursal correcta.
3. **Las lineas mas caras.** Ahi aparecen las cajas cargadas como unidades.
4. **Ninguna linea de mas de 25 kg** salvo que el pedido lo pida.
5. **Dos productos del pedido apuntando al mismo producto del proveedor**: una de las dos
   equivalencias esta mal (L-019).

## 8. El informe para Tati

Un archivo nuevo, **nunca pisar uno que ella pueda tener abierto**. Con:

- Lo que entro y el total de cada carrito
- Lo que no entro por falta de stock, **con el nivel de urgencia** y en que otra
  distribuidora conseguirlo (C-003, C-007)
- Los productos con cantidad minima impuesta por el proveedor
- Las preguntas de criterio, **con las opciones numeradas y el precio**, y un renglon
  `TU RESPUESTA:` para que conteste con un numero

Un "no hay" va al informe y **a ningun lado mas**: no se graba como que el producto no
existe, porque el mes que viene puede volver (C-015).

### 8b. El recuadro en el carrito (pedido de Tati, 2026-11-03)

Tati quiere ver el resumen **en la misma pagina del carrito**, no solo en el chat. Al terminar
cada carrito, siempre:

```
node resumen-carrito.js <clave>          (clave de carritos.json: cvnatural-et, bensor-sj...)
```

Pone un recuadro en el carrito, que Tati puede arrastrar a donde quiera: cuantos se cargaron de
cuantos, lo que falta resolver con el motivo y en que otra distribuidora esta, las cantidades a
mirar, la sucursal, y el boton "Ya lo compre" (lo anota en `datos/pedidos_comprados.jsonl`).
Aparece cada vez que Tati abre o recarga el carrito, tambien al dia siguiente. En Almacen del
Celiaco, que no tiene pagina de carrito, aparece en toda la tienda.
`armar.js` ya lo llama solo; si el carrito se armo a mano o se corrigio despues, correrlo de nuevo.

**Regla de Tati (2026-11-03): toda mejora o correccion se aplica a TODAS las distribuidoras,
adaptada a las diferencias de cada una.** No solo a la que se esta usando.

Lo que el piloto sabe y los archivos no (lo que busco en la web, lo que cargo a mano, dudas)
va en `listas/<clave>-notas.json` ANTES de correrlo. Solo cosas comprobadas:

```json
{ "notas": ["texto corto para Tati"],
  "motivos": { "<nombre BV tal cual el pedido>": "Lo busque en la web el 2/11: no lo venden." },
  "cargados_a_mano": { "<nombre BV>": "<nombre exacto en la web>" } }
```

La extension (`extension-resumen/`) la instala `cargar-extension.js`: Chrome la borra al
cerrarse, por eso la llaman los .bat, `abrir-carritos.js` y `resumen-carrito.js` cada vez.
No toca el carrito. "Ya lo compre" solo le avisa al asistente de esta PC (`fondo.js`).

## 9. Recien ahora, aprender

Con el pedido terminado y verificado:

- Grabar las equivalencias nuevas con `criterio_decision`: que se eligio, por que, de donde
  salio el dato
- Si algo se repitio y se puede escribir como regla, va a `memoria/criterios.json`
- Si fue un error, va a `memoria/lecciones.md` con el caso concreto y el numero medido

**Este paso va al final. Nunca antes, nunca en el medio.**

---

## Lo que NO se hace

- **No se aprieta comprar.** Nunca. Seccion 0 de `CONSTITUCION.md`.
- No se escriben filtros de texto para no tener que mirar productos.
- No se graba una equivalencia por confianza propia.
- No se pisa un registro `confirmado_por_usuario` ni `manual_tati` (L-007).
- No se toca un archivo que Tati pueda tener abierto.
- No se pide permiso para trabajar. Si se pregunta cuando la duda es de criterio.
