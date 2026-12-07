# Lecciones

- 2026-07-20: NO enmarcar el trabajo como "apagar la local" / "cortar el cordon" /
  "reemplazar la desktop". Tati la sigue usando siempre; usar la web en su lugar es
  decision suya, cuando quiera. La web se arma AL LADO, la desktop no se apaga sola.
- 2026-07-20: Hablar en criollo con Tati. NO usar "milestone" ni jerga sin traducir.
  Decir "etapa" o "paso". El codigo y los commits van en ingles tecnico igual.
- 2026-07-21: EJECUTAR AUTONOMO. Tati se va y vuelve; si freno a preguntar de a un
  paso, quedo trabado sin avanzar y pierde el tiempo. Una vez que el objetivo y el
  diseno estan aprobados (o me delega "lo que te parezca mejor"), construir TODO de
  punta a punta -> probar -> mostrar andando. NO pedir OK por cada subpaso, NO usar
  el gate de brainstorming paso-a-paso con ella. Preguntar solo si hay una decision
  real irreversible o ambiguedad que cambia el rumbo. "Hace todo" = hacer todo.
- 2026-08-20: API Dux, medido contra el ERP real (detalle en
  `sandbox de codex/gestor finanzas/tasks/lessons.md`):
  - `dux_sync_service.py` usa `httpx` y eso ESTA BIEN. Dux devuelve 403 al User-Agent
    `Python-urllib`, pero deja pasar `python-httpx/0.27.0`. No migrar estas llamadas a
    `urllib` de stdlib "para sacar una dependencia": rompe el sync.
  - Ademas de `/items` existen `/facturas`, `/pedidos`, `/rubros`, `/sucursales`.
    `/facturas` trae la forma de pago real de cada venta en
    `detalles_cobro[].detalles_mov_cobro[].tipo_de_valor`.
  - `/facturas` exige `idEmpresa` (5462), `idSucursal` (1..4) y rango de fechas en
    `YYYY-MM-DD`. Con `DD/MM/YYYY` devuelve 200 con lista vacia y sin error.
- 2026-12-05: Francisco HIZO la app y es el que decide. No mandarle a "avisarle a Tati" ni
  pedirle el OK de Tati por cada arreglo: le molesta ("como si yo fuera un inutil"). Los OK se
  piden a Francisco; Tati es la usuaria.
- 2026-12-07: dije "la web tiene las mismas funciones que la compu" mirando solo que la funcion
  existiera. Tati busco "pedido a un proveedor puntual" donde lo tiene la compu (abajo del
  extraordinario) y no estaba. Paridad = misma funcion EN EL MISMO LUGAR de la pantalla.
