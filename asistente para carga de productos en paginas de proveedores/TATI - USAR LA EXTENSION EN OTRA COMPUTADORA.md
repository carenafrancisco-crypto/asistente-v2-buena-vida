# Tati: usar la extension para cargar pedidos, en otra computadora

Esto se hace **una sola vez**. Despues, cada pedido son 3 pasos (al final del todo).

---

## PREPARAR (una sola vez)

### Paso 1 - Bajar el proyecto

Entrar a esta direccion con la cuenta de Google/GitHub de Francisco:

    https://github.com/carenafrancisco-crypto/sistema-gestion-dieteticas-buena-vida

Boton verde **Code** -> **Download ZIP**. Descomprimir en el Escritorio.

Va a quedar una carpeta con todo adentro. Anotar donde quedo.

### Paso 2 - Las llaves

Francisco las manda por mail. Son tres archivos. Van asi:

| Archivo | En que carpeta va |
|---|---|
| `glass-setting-490410-q4-e3bf92bb93bb.json` | `app generadora de pedidos buena vida\app local\` |
| `.env` (el de la app) | `app generadora de pedidos buena vida\app local\` |
| `.env` (el del asistente) | `app generadora de pedidos buena vida\asistente para carga de productos en paginas de proveedores\` |

**Los dos `.env` son distintos y van en carpetas distintas. No mezclarlos.**

Si Windows no muestra los archivos que empiezan con punto: en el explorador de
archivos, pestaña **Vista**, tildar **Elementos ocultos**.

### Paso 3 - Instalar la extension en Chrome

1. Abrir Chrome.
2. En la barra de arriba escribir esto y apretar Enter:

       chrome://extensions

3. Arriba a la derecha, prender **Modo de desarrollador**.
4. Arriba a la izquierda, tocar **Cargar descomprimida**.
5. Elegir esta carpeta de las que se bajaron:

       app generadora de pedidos buena vida\asistente para carga de productos en paginas de proveedores\extension_chrome_buena_vida

6. Tiene que aparecer en la lista: **Buena Vida Asistente**.

### Paso 4 - Entrar a los proveedores

En ese mismo Chrome, entrar una vez a cada distribuidora y quedar logueada:

- Pepino
- Consciencia Vegana
- Almacen del Celiaco
- Zucchi
- Bensor
- Babka
- QTV
- CV Natural
- Nutrer Foods

Si Chrome ofrece recordar la contraseña, decirle que si.

---

## CADA VEZ QUE SE HACE UN PEDIDO

### 1. Prender el asistente

Doble click en:

    asistente para carga de productos en paginas de proveedores\abrir_asistente.bat

Se abre una ventana negra. **Dejarla abierta todo el tiempo.** Si se cierra, la
extension deja de funcionar.

### 2. Generar el pedido

Doble click en:

    app generadora de pedidos buena vida\app local\ABRIR LA APP.bat

Elegir localidad y semana, y generar. Quedan los Excel en el Escritorio.

**Mirar la franja de arriba de la app.** Si aparece una franja ROJA, hay un
problema y ahi mismo dice que hacer. No hacer el pedido hasta resolverlo.

### 3. Cargar el pedido en la distribuidora

1. Abrir la pagina de la distribuidora en Chrome.
2. Abajo a la derecha aparece el panel **Buena Vida**.
3. Desde ahi se sube el Excel del pedido y se van cargando los productos.
4. **Mirar el carrito antes de comprar.** Fijarse sobre todo en:
   - el total, que no sea una barbaridad
   - las cajas: si dice "Caja x12" y el pedido pedia 12 unidades, va **1 caja**, no 12
   - que la cuenta de arriba a la derecha sea la de la sucursal correcta

**La compra la aprieta Tati. El programa no compra nunca.**

---

## SI ALGO NO ANDA

| Que pasa | Que hacer |
|---|---|
| No aparece el panel Buena Vida en la pagina | Fijarse que la ventana negra del paso 1 siga abierta |
| El panel dice que no se conecta | Cerrar la ventana negra y volver a abrir `abrir_asistente.bat` |
| La app de pedidos muestra franja roja | Leer lo que dice ahi: explica que falta |
| Falta un archivo `.env` o la llave de Google | Revisar el mail de Francisco y copiarlo a la carpeta que corresponde |
| Cualquier otra cosa | Sacarle una foto a la pantalla y mandarsela a Francisco |

---

## LO QUE TODAVIA NO ESTA PROBADO

La extension se probo solo con **Pepino**. Con las otras ocho distribuidoras
deberia andar, pero no esta comprobado.

Si en alguna no funciona, se carga a mano como siempre. El pedido generado por la
app sirve igual: dice que comprar y cuanto.
