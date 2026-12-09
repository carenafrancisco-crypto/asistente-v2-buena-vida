
- 2026-12-05: para validar que algo anda igual (web vs local), proponer comparacion automatica masiva, no semanas de uso manual de Tati.
- 2026-12-05: al proponer funciones nuevas, separar las que tienen casos reales (errores que ya costaron plata, reglas de Tati sin codigo) de las ideas sin evidencia. No inflar la lista porque el usuario pide "funciones superiores".
- 2026-12-07: Antes de proponer arrancar un paso, leer el codigo de las piezas de las que depende
  y decir que falta. Se propuso "paso 1 / paso 2 del piloto de los lunes" sin ver que la app web no
  tiene donde guardar un pedido preparado (calcula en vivo, lo de Tati vive en el navegador).
  Francisco lo descubrio preguntando. Regla: plan -> verificar piezas -> recien ahi pedir OK.
- 2026-12-09: Nunca `git stash` en este repo: otra sesion (el piloto) trabaja en la misma carpeta y
  commitea en la rama que este activa. Stash guarda y repone SUS archivos a mitad de su trabajo.
  Commitear solo con rutas explicitas (`git commit -- <archivos>`) y no cambiar de rama con su trabajo sin commitear.
