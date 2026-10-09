# Pasar el generador de pedidos a otra computadora

Escrito el 2026-10-09, porque Francisco se va diez dias y Tati tiene que poder generar
los pedidos sin la computadora de escritorio.

**Por que esto funciona sin complicaciones:** la app lee la planilla de Google. Los datos
ya viven en la nube. Lo unico atado a una computadora es el programa, asi que alcanza con
llevarlo. No hay dos copias de los datos que se puedan separar.

---

## Lo que hay que hacer, en orden

### 1. Bajar el proyecto

El repositorio es **privado**: hay que entrar con la cuenta de GitHub de Francisco.

    https://github.com/carenafrancisco-crypto/sistema-gestion-dieteticas-buena-vida

Dos formas:

- **Con Git** (preferible, porque despues se puede actualizar con un comando):

      git clone https://github.com/carenafrancisco-crypto/sistema-gestion-dieteticas-buena-vida.git

- **Sin Git**: en la pagina, boton verde `Code` -> `Download ZIP`, y descomprimir.

La carpeta que importa es:

    app generadora de pedidos buena vida\app local\

### 2. Instalar lo que necesita

Doble click en **`INSTALAR.bat`**, dentro de esa carpeta.

Si avisa que no encuentra Python, bajarlo de python.org y **tildar "Add Python to PATH"**
durante la instalacion. Despues correr `INSTALAR.bat` de nuevo.

El instalador avisa al final si falta alguno de los dos archivos del paso 3.

### 3. Copiar las dos llaves CON UN PENDRIVE

Estos dos archivos **no estan en GitHub a proposito** (son claves, no se suben a ningun
lado). Hay que copiarlos a mano desde la computadora de escritorio, a la misma carpeta
`app local\`:

    glass-setting-490410-q4-e3bf92bb93bb.json     la llave para leer la planilla de Google
    .env                                           el token de Dux

**Por pendrive. No por mail, no por WhatsApp, no subirlos a GitHub.**

Ojo: el `.env` empieza con un punto. Si Windows no lo muestra, hay que activar
"Elementos ocultos" en la pestaña Vista del explorador de archivos.

### 4. Abrir la app

Doble click en **`ABRIR LA APP.bat`**.

### 5. Comprobar que funciona (importante)

Generar el pedido de un proveedor y comparar el Excel con uno hecho en la computadora de
escritorio, la misma semana y la misma localidad. Tienen que dar igual.

Si dan distinto, algo quedo mal: avisar antes de usarlo para comprar.

---

## Lo que NO se lleva

Esto es solo el generador: el programa que dice **que comprar y cuanto**.

La carga automatica de los carritos en las paginas de los proveedores (Pepino, Consciencia
Vegana) **no se lleva**, porque necesita dos navegadores con la sesion de cada proveedor
abierta, y eso vive en la computadora de escritorio.

O sea: Tati genera el pedido con esta app, y despues lo carga a mano en las paginas, como
viene haciendo.

---

## Si hay que arreglar algo durante el viaje

Francisco sube el arreglo a GitHub desde donde este, y en la computadora de Tati:

    git pull

Si se bajo por ZIP en vez de Git, hay que bajar el ZIP de nuevo. Por eso conviene Git.

---

## Cuando Francisco vuelva

Si Tati cambio algo de los archivos del proyecto en su computadora, hay que traerlo antes
de seguir trabajando en la de escritorio. Si solo genero pedidos, no hay nada que traer:
todo lo que cambia queda en la planilla de Google.
