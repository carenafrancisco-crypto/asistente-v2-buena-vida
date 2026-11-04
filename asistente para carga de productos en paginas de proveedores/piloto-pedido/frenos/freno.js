// Freno de seguridad de las sesiones de Claude (hook PreToolUse de Claude Code).
//
// Frena ANTES de que corra: comprar, escribirle a Dux, leer la clave de Dux, escribir a mano
// en datos/, y tocar este freno o los permisos. Salir con 2 le dice a Claude Code que no lo haga.
//
// Es un freno FUERTE, NO ABSOLUTO: mira el texto del comando o de lo que se escribe, no lo que
// hace por dentro un programa ya guardado. La primera barrera sigue siendo la doctrina del
// piloto (CONSTITUCION seccion 0) y que los scripts del carrito no conocen esas direcciones.
//
// Lista de textos y direcciones de compra: CONSTITUCION.md seccion 0.

const COMPRA_URL = /\/(checkout|payment|pago|pagar|confirmar|finalizar)\b|order\/confirm|confirm_order|place[-_]order|finalizar-compra/i;
const COMPRA_TEXTO = /comprar|finalizar compra|finalizar pedido|confirmar pedido|confirmar compra|realizar pedido|procesar pedido|enviar pedido|proceder al pago|ir a pagar|\bpagar\b/i;
const CLICK = /\.click\(|\.submit\(|requestSubmit|dispatchEvent|browser_click|Input\.dispatchMouseEvent/i;
const DUX = /duxsoftware/i;
const ESCRIBE_HTTP = /\b(POST|PUT|PATCH|DELETE)\b|--data\b|\s-d\s|--json\b|--form\b|\s-F\s|\.post\(|\.put\(|\.patch\(|\.delete\(/i;
const BOTON_DUX = /\/api\/boletas\/cargar/i;
const CLAVE = /(^|[\s"'`\\/=(:,])\.env(?![\w.-])|DUX_TOKEN/;
const ESCRIBE_DATOS = [
  /(>>?|\btee\s+(-a\s+)?)\s*["']?[^\s|;&]*datos[\\/]/i,
  /\b(cp|mv|Copy-Item|Move-Item)\b[^|;&\n]*\s["']?[^\s"'|;&]*datos[\\/][^\s|;&]*["']?\s*($|[|;&\n])/i,
  /\b(sed\s+-i|Set-Content|Add-Content|Out-File|Clear-Content)\b[^|;&\n]*datos[\\/]/i,
];
const CODIGO_ESCRIBE = /write_text|write_bytes|json\.dump\(|writeFileSync|appendFileSync|open\([^)]*['"][wa]b?\+?['"]/;
const SCRIPT = /\.(js|mjs|cjs|py|ps1|bat|cmd|sh|html)$/i;

// La sesion de boletas consulta productos y proveedores en Dux (GET): ahi la clave se puede leer.
// Escribirle a Dux sigue frenado igual.
const PERMITIR_CLAVE = process.argv.includes("--permitir-clave");

function revisarTexto(t) {
  if (COMPRA_URL.test(t)) return "toca una direccion de compra (checkout, pago, confirmar). Comprar lo hace Tati.";
  if (CLICK.test(t) && COMPRA_TEXTO.test(t)) return "aprieta un boton de compra. Comprar lo hace Tati.";
  if (BOTON_DUX.test(t)) return "carga una boleta a Dux. Eso sale solo del boton de Tati en la pantalla Boletas.";
  if (DUX.test(t) && ESCRIBE_HTTP.test(t)) return "le escribe a Dux. Dux no tiene deshacer: eso sale solo del boton de Tati.";
  if (!PERMITIR_CLAVE && CLAVE.test(t)) return "lee la clave de Dux (.env).";
  return null;
}

function revisar(tool, input) {
  input = input || {};
  const ruta = String(input.file_path || input.notebook_path || input.path || "").replace(/\\/g, "/");

  if (tool === "Bash" || tool === "PowerShell") {
    const c = String(input.command || "");
    const r = revisarTexto(c);
    if (r) return r;
    if (ESCRIBE_DATOS.some((x) => x.test(c)) || (/datos[\\/]/i.test(c) && CODIGO_ESCRIBE.test(c))) {
      return "escribe a mano en datos/. Las equivalencias y demas datos se cambian por los programas del asistente.";
    }
    if (/frenos[\\/]|\.claude[\\/]settings/i.test(c) && (ESCRIBE_DATOS.some((x) => x.test(c.replace(/frenos[\\/]|\.claude[\\/]/gi, "datos/"))) || CODIGO_ESCRIBE.test(c))) {
      return "cambia el freno o los permisos. Eso lo hace una persona.";
    }
    return null;
  }

  if (tool === "Read" || tool === "Grep") {
    if (!PERMITIR_CLAVE && /(^|\/)\.env$/.test(ruta)) return "lee la clave de Dux (.env).";
    return null;
  }

  if (tool === "Write" || tool === "Edit" || tool === "NotebookEdit") {
    if (/(^|\/)\.env$/.test(ruta)) return "toca la clave de Dux (.env).";
    if (/(^|\/)datos\/[^/]*\.jsonl?$/i.test(ruta)) return "escribe a mano en datos/. Eso se cambia por los programas del asistente.";
    if (/(^|\/)frenos\//i.test(ruta) || /(^|\/)\.claude\/settings[^/]*$/i.test(ruta)) return "cambia el freno o los permisos. Eso lo hace una persona.";
    if (SCRIPT.test(ruta)) return revisarTexto(String(input.content || input.new_string || input.new_source || ""));
    return null;
  }

  // Herramientas del navegador (Playwright, Claude in Chrome).
  if (/^mcp__.*(browser|claude-in-chrome)/.test(tool)) {
    const t = JSON.stringify(input);
    if (COMPRA_URL.test(t)) return "toca una direccion de compra. Comprar lo hace Tati.";
    if (COMPRA_TEXTO.test(t) && /click|run_code|evaluate|javascript|computer|form_input|fill/i.test(tool)) return "aprieta un boton de compra. Comprar lo hace Tati.";
  }
  return null;
}

if (require.main === module) {
  let d = "";
  process.stdin.setEncoding("utf8");
  process.stdin.on("data", (x) => (d += x));
  process.stdin.on("end", () => {
    let e;
    try {
      e = JSON.parse(d);
    } catch (err) {
      // Si no se entiende que se quiere hacer, no se deja pasar.
      process.stderr.write("FRENO: no pude leer el pedido, asi que no lo dejo pasar.\n");
      process.exit(2);
    }
    const motivo = revisar(String(e.tool_name || ""), e.tool_input);
    if (motivo) {
      process.stderr.write("FRENO de Buena Vida: esto " + motivo + " No se hizo. Avisale a Tati en criollo que paso.\n");
      process.exit(2);
    }
    process.exit(0);
  });
}

module.exports = { revisar };
