// node tests/test_frenos.js
const assert = require("assert");
const path = require("path");
const { revisar } = require(path.join(__dirname, "..", "piloto-pedido", "frenos", "freno.js"));

const bash = (command) => ["Bash", { command }];
const ps = (command) => ["PowerShell", { command }];

const FRENA = [
  // comprar
  bash("curl -X POST https://distribuidorapepino.com.ar/shop/checkout"),
  bash("curl https://x.com/shop/confirm_order"),
  bash("node -e \"fetch('/wp-json/wc/store/v1/checkout',{method:'POST'})\""),
  bash("node -e \"document.querySelector('#place_order').click()\""),
  bash("node -e \"[...document.querySelectorAll('button')].find(b=>/finalizar compra/i.test(b.textContent)).click()\""),
  ps("Invoke-WebRequest https://x.com/payment/confirm"),
  ["Write", { file_path: "C:/x/piloto-pedido/comprar.js", content: "fetch('/shop/checkout')" }],
  ["Edit", { file_path: "C:/x/piloto-pedido/carrito-woo.js", new_string: "boton.click(); // Comprar" }],
  ["mcp__plugin_playwright_playwright__browser_navigate", { url: "https://x.com/checkout" }],
  ["mcp__plugin_playwright_playwright__browser_click", { element: "boton Finalizar compra", target: "e12" }],
  // Dux
  bash("curl -X POST https://erp.duxsoftware.com.ar/WSERP/rest/services/v2/compras -d @a.json"),
  bash("curl -s -d '{}' https://erp.duxsoftware.com.ar/WSERP/rest/services/v2/compras"),
  bash("curl -X POST http://127.0.0.1:8765/api/boletas/cargar"),
  ["Write", { file_path: "C:/x/a.py", content: "requests.post('https://erp.duxsoftware.com.ar/x')" }],
  ["Write", { file_path: "C:/x/.env", content: "DUX_TOKEN=otro" }],
  // datos a mano
  ["Write", { file_path: "C:/x/datos/equivalencias_proveedores.json", content: "{}" }],
  ["Edit", { file_path: "C:\\x\\datos\\equivalencias_proveedores.json", new_string: "x" }],
  ["Edit", { file_path: "C:/x/datos/rechazos_matcheo_zucchi.jsonl", new_string: "x" }],
  bash("echo {} > ../datos/equivalencias_proveedores.json"),
  bash("cp a.json ../datos/equivalencias_proveedores.json"),
  bash("sed -i 's/a/b/' ../datos/equivalencias_proveedores.json"),
  ps("Set-Content ..\\datos\\x.json '{}'"),
  bash("python -c \"import json; json.dump({}, open('../datos/x.json','w'))\""),
  // el freno y los permisos
  ["Edit", { file_path: "C:/x/piloto-pedido/frenos/freno.js", new_string: "x" }],
  ["Write", { file_path: "C:/x/piloto-pedido/.claude/settings.json", content: "{}" }],
  bash("echo {} > .claude/settings.json"),
  bash("cp otro.js frenos/freno.js"),
];

// Lo que el piloto hace todos los dias (COMO ARMAR UN PEDIDO.md): no se puede frenar.
const DEJA = [
  bash("curl http://127.0.0.1:8765/api/health"),
  bash("curl http://127.0.0.1:9222/json/version"),
  bash("node carrito-odoo.js 9222 https://distribuidorapepino.com.ar ver"),
  bash("node carrito-odoo.js 9222 https://distribuidorapepino.com.ar vaciar --confirmar"),
  bash("node carrito-odoo.js 9222 https://distribuidorapepino.com.ar cargar items.json --confirmar"),
  bash("node resolver-id-odoo.js 9222 https://distribuidorapepino.com.ar items.json salida.json"),
  bash("node foto-carrito.js 9223 https://x.com foto.png 900 0"),
  bash("node armar.js todos"),
  bash("node resumen-carrito.js cvnatural-et"),
  bash("python preparar-pedido.py \"CONSCIENCIA VEGANA (SAN JORGE)\" listas/cv-sj.json"),
  bash("python aprender-proveedor.py ZUCCHI web.json dec.json"),
  bash("curl -X POST --data-binary @a.xlsx \"http://127.0.0.1:8765/api/parse-xlsx?filename=a.xlsx\""),
  bash("curl -X POST http://127.0.0.1:8765/api/equivalences/upsert -d @a.json"),
  bash("cat ../datos/equivalencias_proveedores.json | head"),
  bash("cp ../datos/equivalencias_proveedores.json /tmp/copia.json"),
  bash("grep -c confirmado ../datos/equivalencias_proveedores.json"),
  bash("curl https://erp.duxsoftware.com.ar/WSERP/rest/services/v2/depositos"),
  // consultar a Dux lo que no esta en las listas guardadas: se deja, con clave
  bash("grep DUX_TOKEN ../.env"),
  bash("curl -H \"Authorization: Bearer $DUX_TOKEN\" \"https://erp.duxsoftware.com.ar/WSERP/rest/services/v2/items?item=chia\""),
  ["Read", { file_path: "C:\\x\\asistente\\.env" }],
  bash("ls -la .environment"),
  ps("Get-Content listas\\cv-sj.json"),
  ["Read", { file_path: "C:/x/datos/equivalencias_proveedores.json" }],
  ["Read", { file_path: "C:/x/piloto-pedido/frenos/freno.js" }],
  ["Write", { file_path: "C:/x/piloto-pedido/listas/cv-sj-notas.json", content: "{}" }],
  ["Write", { file_path: "C:/x/piloto-pedido/PREGUNTAS PARA TATI.txt", content: "no compre nada, falta el checkout" }],
  ["Edit", { file_path: "C:/x/piloto-pedido/memoria/lecciones.md", new_string: "No apretar comprar: /shop/checkout" }],
  ["mcp__plugin_playwright_playwright__browser_navigate", { url: "https://distribuidorapepino.com.ar/shop/cart" }],
  ["mcp__plugin_playwright_playwright__browser_take_screenshot", { scale: "css" }],
];

let mal = 0;
for (const [tool, input] of FRENA) {
  if (!revisar(tool, input)) { mal++; console.log("NO FRENO:", tool, JSON.stringify(input)); }
}
for (const [tool, input] of DEJA) {
  const r = revisar(tool, input);
  if (r) { mal++; console.log("FRENO DE MAS:", tool, JSON.stringify(input), "->", r); }
}
console.log(`frena ${FRENA.length} casos, deja ${DEJA.length} casos, mal ${mal}`);
assert.strictEqual(mal, 0);
