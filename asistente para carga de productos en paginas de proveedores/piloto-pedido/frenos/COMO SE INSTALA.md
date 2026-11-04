# El freno de seguridad

`freno.js` frena antes de que corra: comprar, escribirle a Dux, cargar una boleta, escribir a mano en
`datos/`, y cambiar este freno o los permisos. Consultar a Dux se deja, con la clave.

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
`node \"$CLAUDE_PROJECT_DIR/../piloto-pedido/frenos/freno.js\"`
