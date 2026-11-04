# Cargar las boletas que llegaron: los pasos

## Lo que hace falta una sola vez

1. Prender el control remoto en la computadora del asistente.
2. Tener esa computadora y la de Tati en la misma red de Tailscale.

## La direccion para entrar al asistente

```
https://desktop-pci48ed.tail327208.ts.net:8765/boletas
```

Se abre desde cualquier computadora o celular que este en la red de Tailscale. **No anda
desde afuera de esa red**, que es justamente lo que la hace segura.

Para que funcione, el asistente tiene que estar **prendido en la computadora de siempre**
(el `.bat` de abrir el asistente, en el puerto 8765). Si la direccion no abre, es casi
seguro que el asistente esta apagado.

Esa direccion la publica Tailscale con este comando, que ya se corrio una vez y queda
andando solo:

```
tailscale serve --bg --https=8765 8765
```

## Cada vez que llegan boletas

**1. Abrir la sesion**

Abrir Claude Code **parado en esta carpeta** (`subida de boletas`) y escribir:

> vamos a cargar boletas

Con eso alcanza. Esa frase sola hace que la sesion **prenda el asistente si estaba apagado**,
chequee que este publicado en la red de Tailscale, y te diga la direccion para Tati. No hay
que abrir ningun programa a mano.

**2. Mandar las fotos**

Sacar la foto de cada papel y mandarla al chat. Pueden ir varias juntas.
Si el papel **no dice de que distribuidor es**, hay que decirlo a mano: sin eso no se puede
cargar, porque Dux necesita saber a quien le compraste.

**3. Esperar el aviso**

Va a decir algo como: *"La de Raiz quedo lista: 6 renglones entran, 2 quedaron dudosos
porque..."*. Las boletas quedan guardadas, no se carga nada todavia.

**4. Abrir el asistente y dar el OK**

En la computadora de Tati, abrir el asistente y entrar a **Boletas**.
Por cada boleta:

- Mirar que arriba diga el **deposito correcto** (San Jorge o El Trebol).
- Mirar que diga **"Las cuentas cierran"**.
- Mirar los renglones en rojo: esos **no se cargan**.
- Apretar el boton, que dice cuantos productos entran y a donde.

**Eso no se puede deshacer.** Si sale mal, se arregla a mano adentro de Dux.

## Si algo no cierra

- **"Las cuentas NO cierran"**: algun numero se leyo mal en la foto. Avisar en el chat, con
  una foto mejor del renglon si se puede.
- **Renglones en rojo**: decir en el chat cual es el producto correcto, y se corrige.
- **"Esta compra ya esta en Dux"**: esa boleta ya se habia cargado. No insistir.
