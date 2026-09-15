# Los permisos, para no tener que contestar carteles

Escrito el 2026-09-15, porque Francisco dijo: *"no puedo estar dando yes yes yes yes
constantemente, me quiero ir de la compu"*.

## Por que seguia preguntando aunque ya habias puesto permisos

Dos motivos, los dos medidos hoy:

1. **`blockReadsOutsideWorkingDirectories: true`** en tu `settings.json` global. El `.bat`
   arranca Claude adentro de `piloto-pedido`, pero medio proyecto vive una carpeta mas
   arriba: `datos/` (equivalencias, catalogos, la sesion del dashboard), `app_local/`,
   y los Excel del escritorio. **Cada lectura ahi afuera es un cartel**, y son decenas
   por pedido.

2. **`PowerShell` no estaba en la lista.** El permiso decia `Bash`, pero son dos
   herramientas distintas y en Windows se usan las dos.

---

## Que hacer: UN solo archivo

Abrir `C:\Users\Usuario\.claude\settings.json` y **reemplazarlo entero** por esto. Ya trae
todo lo que tenias (los hooks del modo caveman, los plugins, el tema, el modelo): lo unico
que cambia es el bloque `permissions` del final.

```json
{
  "model": "opus",
  "hooks": {
    "SessionStart": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "node \"C:/Users/Usuario/.claude/hooks/caveman-activate.js\"",
            "timeout": 5,
            "statusMessage": "Loading caveman mode..."
          }
        ]
      }
    ],
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "node \"C:/Users/Usuario/.claude/hooks/caveman-mode-tracker.js\"",
            "timeout": 5,
            "statusMessage": "Tracking caveman mode..."
          }
        ]
      }
    ]
  },
  "statusLine": {
    "type": "command",
    "command": "powershell -ExecutionPolicy Bypass -File \"C:/Users/Usuario/.claude/hooks/caveman-statusline.ps1\""
  },
  "enabledPlugins": {
    "caveman@caveman": true,
    "frontend-design@claude-plugins-official": true,
    "superpowers@claude-plugins-official": true,
    "playwright@claude-plugins-official": true,
    "figma@claude-plugins-official": true
  },
  "extraKnownMarketplaces": {
    "caveman": {
      "source": {
        "source": "github",
        "repo": "JuliusBrussee/caveman"
      }
    }
  },
  "effortLevel": "xhigh",
  "advisorModel": "opus",
  "theme": "dark",
  "permissions": {
    "blockReadsOutsideWorkingDirectories": false,
    "additionalDirectories": [
      "C:/Users/Usuario/Desktop/sandbox de codex/SISTEMA DE GESTION DE DIETETICAS-NEGOCIOS",
      "C:/Users/Usuario/Desktop/PEDIDOS GENERADOS SAN JORGE",
      "C:/Users/Usuario/Desktop/PEDIDOS GENERADOS EL TREBOL",
      "C:/Users/Usuario/Desktop/PEDIDOS EXTRAORDINARIOS SAN JORGE",
      "C:/Users/Usuario/Desktop/PEDIDOS EXTRAORDINARIOS EL TREBOL",
      "C:/Users/Usuario/Pictures/Screenshots"
    ],
    "allow": [
      "Bash",
      "PowerShell",
      "Read",
      "Write",
      "Edit",
      "Glob",
      "Grep",
      "Skill"
    ],
    "deny": [
      "Bash(rm:*)",
      "Bash(rmdir:*)",
      "Bash(del:*)",
      "Bash(format:*)",
      "Bash(git push:*)",
      "Bash(git reset --hard:*)",
      "Bash(git clean:*)",
      "Bash(shutdown:*)",
      "PowerShell(Remove-Item:*)",
      "PowerShell(Stop-Computer:*)",
      "PowerShell(Clear-Content:*)",
      "WebFetch",
      "WebSearch"
    ]
  }
}
```

---

## Que se permite y que no

**Se permite:** leer, escribir y editar archivos; correr comandos de consola (node, python,
git, curl); las carpetas de todo el proyecto y las de los pedidos del escritorio.

**Se sigue frenando:** borrar archivos y carpetas, `git push`, `git reset --hard`,
`git clean`, apagar la maquina, y salir a internet.

## Donde esta el freno que importa

**No en estos carteles.** Apretar comprar no esta en la lista de permitidos ni en la de
prohibidos: **no existe en el codigo**. Los scripts del carrito usan dos direcciones,
`/shop/cart` para leer y `/shop/cart/update_json` para poner cantidades. Las de confirmar
la compra (`/shop/checkout`, `/shop/confirm_order`) no estan escritas en ningun archivo
del proyecto. No hay cartel que haga falta porque no hay boton.

Lo otro: los datos criticos (equivalencias, catalogos) se respaldan antes de tocarlos, por
la regla del `CLAUDE.md` de la raiz.

Y un cartel que se acepta siempre no protege nada. Tati no puede evaluar si un comando es
peligroso: va a apretar que si a todo. Un permiso amplio con un freno real en el codigo es
mas seguro que veinte carteles que se contestan sin leer.

---

## Los carteles que aparecieron hoy, uno por uno

Esto es lo que se pidio el 2026-09-15 armando los 4 carritos. Todo esta cubierto por la
lista de arriba.

| Que se hacia | Herramienta |
|---|---|
| Listar archivos, ver que hay en las carpetas | `Bash(ls)` |
| Leer los JSON del pedido y las equivalencias | `Bash(python -c ...)`, `Read` |
| Buscar texto en archivos | `Bash(grep)` |
| Ver si los dos Chrome estan prendidos | `Bash(curl 127.0.0.1:9222/json/version)` |
| Resolver los id de los productos | `Bash(node resolver-id-odoo.js ...)` |
| Leer y acomodar el carrito | `Bash(node reconciliar.js ...)` |
| Sacar la foto del carrito | `Bash(node foto-carrito.js ...)` |
| Mirar la foto | `Read` sobre un `.png` |
| Escribir la lista de lo que tiene que haber | `Write`, `Edit` |
| Anotar las lecciones | `Bash(cat >> memoria/lecciones.md)` |
| Guardar el trabajo | `Bash(git add)`, `Bash(git commit)` |
| Leer `datos/` y `app_local/`, una carpeta mas arriba | `Read` fuera del directorio de trabajo |
