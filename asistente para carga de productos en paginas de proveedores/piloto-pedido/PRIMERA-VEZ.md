# Primera vez - preparar el Chrome de pedidos

Esto se hace **una sola vez**. Despues nunca mas.

Son unos 15 minutos. Al terminar, el asistente puede trabajar solo en las webs de los
proveedores usando tus sesiones.

---

## Por que hace falta un Chrome aparte

El Chrome de todos los dias no se puede manejar desde afuera. Google lo bloqueo a proposito
para que ningun programa pueda robarte las cookies. No es algo que se pueda destrabar.

Entonces usamos un Chrome separado, solo para pedidos. Es el mismo Chrome que ya tenes
instalado, pero con su propia carpeta: sus propias pestañas, su propio historial, sus
propias sesiones. Lo que hagas en uno no toca al otro.

---

## Paso 1 - Abrir el Chrome de pedidos

Doble click en:

```
piloto-pedido\abrir-chrome-pedidos.bat
```

Se abre una ventana negra un segundo y despues un Chrome nuevo, vacio.

Si la ventana negra dice **[ATENCION]**: cerra ese Chrome de pedidos que quedo abierto y
volve a hacer doble click.

---

## Paso 2 - NO te loguees con tu Gmail

Si Chrome te ofrece iniciar sesion con tu cuenta de Google, **decile que no**.

No hace falta para nada, y si lo hacés te copia ahi todos tus marcadores, contraseñas e
historial sin necesidad. Los proveedores no entran con Google.

---

## Paso 3 - Loguearte en los proveedores

En ese Chrome, entra a cada proveedor y logueate como siempre.

Si el navegador te ofrece **guardar la contraseña, decile que si**. Asi no lo volves a hacer.

Marca cada uno cuando termines:

- [ ] PEPINO - https://distribuidorapepino.com.ar/shop
- [ ] BABKA - https://www.babkadistribuidora.com.ar/shop
- [ ] QTV - https://distribuidoraqtv.com.ar/shop
- [ ] CONSCIENCIA V - https://conscienciav.adhoc.ar/shop
- [ ] ZUCCHI - https://alimentoszucchi.com.ar/tienda/
- [ ] ALMACEN DEL CELIACO - https://tienda.almacendelceliaco.com.ar/
- [ ] NUTRER FOODS - https://nutrerfoods.com/
- [ ] BENSOR - https://bensordistribuidora.com.ar/
- [ ] CV NATURAL - https://www.cvnatural.com/

**Como saber si quedaste logueada:** si ves los precios mayoristas, estas adentro.
Si te pide usuario y contraseña, todavia no.

No hace falta que hagas los 9 de una. Podes hacer uno solo y probar con ese.

---

## Paso 4 - Instalar la extension en este Chrome

El Chrome de pedidos arranca sin extensiones. Hay que poner la de Buena Vida:

1. En la barra de direcciones escribi: `chrome://extensions`
2. Prendé el interruptor **Modo de desarrollador** (arriba a la derecha)
3. Apretá **Cargar descomprimida**
4. Elegí la carpeta `extension_chrome_buena_vida` del proyecto

Tiene que aparecer **Buena Vida Asistente** en la lista.

---

## Paso 5 - Avisame

Deci "ya esta" y sigo yo.

---

## De aca en adelante

Cada vez que quieras hacer un pedido:

```
1. Doble click en abrir-chrome-pedidos.bat
2. Abrir la terminal
3. Escribir:  /pedido pepino
4. Esperar
5. Mirar el carrito y comprar vos
```

Los logins quedan guardados. Los pasos 2, 3 y 4 de arriba no se repiten nunca.

---

## Si algo falla

**"El canal de control no respondio"** - quedo otro Chrome de pedidos abierto. Cerralo del
todo y volve a hacer doble click en el `.bat`.

**Un proveedor te pide login de nuevo** - se venció la sesion. Entra y logueate otra vez, es
normal que pase cada tanto.

**El asistente dice que no encuentra la extension** - revisa el paso 4.
