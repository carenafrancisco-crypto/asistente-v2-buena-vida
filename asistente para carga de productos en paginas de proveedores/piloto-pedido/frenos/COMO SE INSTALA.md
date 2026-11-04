# El freno de seguridad

`freno.js` frena antes de que corra: comprar, escribirle a Dux, cargar una boleta, leer la clave de
Dux (`.env`), escribir a mano en `datos/`, y cambiar este freno o los permisos.

Es fuerte, no absoluto: mira el texto de lo que se va a hacer, no lo que hace por dentro un programa
ya guardado.

Prueba: `node tests/test_frenos.js` (desde la carpeta del asistente).

## En otra computadora

La carpeta `.claude` no viaja con git. Hay que crear el archivo `piloto-pedido/.claude/settings.json`
con esto:

```json
{
  "hooks": {
    "PreToolUse": [
      { "matcher": "*", "hooks": [ { "type": "command", "command": "node \"$CLAUDE_PROJECT_DIR/frenos/freno.js\"", "timeout": 10 } ] }
    ]
  }
}
```

Y en `subida de boletas/.claude/settings.json` lo mismo, con esta ruta:
`node \"$CLAUDE_PROJECT_DIR/../piloto-pedido/frenos/freno.js\" --permitir-clave`

(Boletas consulta productos y proveedores en Dux, y para eso lee la clave. Escribirle a Dux sigue
frenado: la carga sale solo del boton de la pantalla Boletas.)
