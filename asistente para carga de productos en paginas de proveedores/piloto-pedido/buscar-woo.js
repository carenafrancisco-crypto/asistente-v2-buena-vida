// Busca terminos en una tienda WooCommerce (Zucchi, Bensor) usando el Chrome logueado.
// Se parsea el TEXTO de la pagina y no el HTML: los temas de WooCommerce cambian las clases
// seguido, pero el bloque de texto por producto es estable:
//
//   <nombre>
//   $ <precio>
//   <N> disponibles          (puede faltar)
//   <nombre> cantidad
//   ANADIR AL CARRITO
//
// Uso: node buscar-woo.js <puerto> <urlBase> <archivo_terminos.json>
const http = require("http");
const fs = require("fs");

const PORT = Number(process.argv[2] || 9223);
const BASE = process.argv[3];
const TERMS = JSON.parse(fs.readFileSync(process.argv[4], "utf8"));

const get = (p) => new Promise((res, rej) => {
  http.get(`http://127.0.0.1:${PORT}${p}`, (r) => {
    let d = ""; r.on("data", (c) => (d += c));
    r.on("end", () => { try { res(JSON.parse(d)); } catch (e) { res(d); } });
  }).on("error", rej);
});
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
function cmd(ws, id, method, params) {
  return new Promise((res) => {
    const h = (m) => { const r = JSON.parse(m.data); if (r.id === id) { ws.removeEventListener("message", h); res(r); } };
    ws.addEventListener("message", h);
    ws.send(JSON.stringify({ id, method, params }));
  });
}

const EXTRAER = `JSON.stringify((function(){
  var NL = String.fromCharCode(10);
  var lineas = (document.body.innerText || '').split(NL).map(function(s){return s.trim();}).filter(function(s){return s.length > 0;});
  var out = [], vistos = {};
  for (var i = 1; i < lineas.length; i++) {
    if (lineas[i].charAt(0) !== '$') continue;
    var nombre = lineas[i-1];
    if (!nombre || nombre.length < 4 || nombre.charAt(0) === '$') continue;
    if (/^(ordenar|relevancia|buscar|categor|todo|almacen|salud)/i.test(nombre)) continue;
    if (vistos[nombre]) continue;
    vistos[nombre] = 1;
    var stock = '';
    for (var j = i + 1; j < Math.min(i + 4, lineas.length); j++) {
      var sm = lineas[j].match(/^(\\d+)\\s+disponibles?/i);
      if (sm) { stock = sm[1]; break; }
      if (/agotado|sin stock/i.test(lineas[j])) { stock = '0'; break; }
    }
    out.push({ nombre: nombre, precio: lineas[i], stock: stock });
  }
  return { productos: out.slice(0, 40) };
})())`;

(async () => {
  const v = await get("/json/version");
  const bws = new WebSocket(v.webSocketDebuggerUrl);
  await new Promise((r) => (bws.onopen = r));
  const t = await cmd(bws, 1, "Target.createTarget", { url: "about:blank" });
  const tid = t.result.targetId;
  await sleep(2500);
  const tabs = await get("/json");
  const pws = new WebSocket(tabs.find((x) => x.id === tid).webSocketDebuggerUrl);
  await new Promise((r) => (pws.onopen = r));

  const salida = {};
  let id = 100;
  for (const term of TERMS) {
    await cmd(pws, id++, "Page.navigate", { url: `${BASE}/?s=${encodeURIComponent(term)}&post_type=product` });
    await sleep(8000);
    const r = await cmd(pws, id++, "Runtime.evaluate", { expression: EXTRAER, returnByValue: true });
    const val = r.result && r.result.result && r.result.result.value;
    const o = val ? JSON.parse(val) : { productos: [] };
    salida[term] = o.productos || [];
    console.log(`\n=== ${term}  (${salida[term].length})`);
    salida[term].slice(0, 10).forEach((p) =>
      console.log(`   ${p.nombre.slice(0, 56).padEnd(58)} ${p.precio.padEnd(13)}${p.stock === '0' ? 'SIN STOCK' : (p.stock ? p.stock + ' disp' : '')}`));
  }

  pws.close();
  await cmd(bws, 9999, "Target.closeTarget", { targetId: tid });
  bws.close();
  fs.writeFileSync("woo_busq.json", JSON.stringify(salida, null, 1), "utf8");
  process.exit(0);
})();
