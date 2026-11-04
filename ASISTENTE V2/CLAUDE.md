# ASISTENTE V2 - proyecto en curso

Aca vive el asistente v2 de Buena Vida: pantalla por sucursal -> 4 semanas -> proveedores, chat con
Claude Code (Opus 5.5) adentro, carritos, boletas, ventas.

## Ritual de sesion

1. Al arrancar o cuando Tati diga "seguimos" / "dale" / "hola": leer `PLAN.md` entero, empezando por
   "COMO SEGUIR". Decir en 3-4 lineas en criollo donde quedamos y cual es el proximo paso.
2. Tati NO programa y se marea con el detalle tecnico. Reportes cortos, sin jerga.
3. Regla dura: nada de lo que anda hoy se rompe (desktop, `HACER PEDIDO.bat`, boletas, piloto).
   Cada paso se prueba sobre copia y se muestra andando.
4. Al cerrar: actualizar "COMO SEGUIR" en `PLAN.md` y commitear solo archivos propios.

## Reglas de Tati y Francisco (viajan con el repositorio)

- Toda mejora o correccion va a TODAS las distribuidoras, adaptada a las diferencias de cada una.
- Si la charla se va del plan, avisarlo en el momento. No mezclar temas ni listas.
- Respuestas cortas. Si dicen "no se", seguir con lo recomendado que no sea irreversible.
- Pedir pocos permisos: Read, Edit, Write, Grep y Glob antes que la terminal; juntar comandos.
- Si pegan una charla con otra IA "para vos": no redactar un prompt; decir si se entendio y actuar.
- Nunca tocar un carrito pendiente de comprar. Para probar, otra distribuidora, y preguntar cual.
- Las apps generadoras de hoy siguen hasta que el sistema nuevo sea identico y ampliamente superador.
- Ideas descartadas "por ahora" quedan anotadas; no se borran.

## El repositorio

Este repositorio es la carpeta `app generadora de pedidos buena vida` entera, autocontenida, con
todo adentro. Lo nuevo va en esta carpeta. Para instalarlo en otra PC: `INSTALAR EN OTRA COMPUTADORA.md`.

## Donde esta lo que se reusa (no se mueve de su lugar)

- Backend del asistente 1, equivalencias, boletas, piloto:
  `../asistente para carga de productos en paginas de proveedores/`
- Calculo del pedido (clon verificado de la desktop): `../app web/`
- Desktop en uso: `../app local/app_buena_vida_v4_17.py`
- Documentos de la API de Dux: `../API DE DUX - *.md`
