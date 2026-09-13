// Busca terminos en la tienda de un proveedor usando el Chrome logueado (CDP).
// Uso: node buscar.js <puerto> <urlBase> <archivo_terminos.json>
const http = require("http");
const fs = require("fs");

const PORT = Number(process.argv[2] || 9223);
const BASE = process.argv[3] || "https://distribuidorapepino.com.ar";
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

const EXTRAER = `
(function () {
  var out = [], vistos = {};
  var cards = document.querySelectorAll('.oe_product, form[action*="/shop/cart/update"], .o_wsale_product_grid_wrapper > div');
  var lista = cards.length ? Array.from(cards) : Array.from(document.querySelectorAll('a[href*="/shop/"]')).map(function(a){return a.closest('li, .card, article') || a.parentElement;});
  lista.forEach(function (card) {
    if (!card) return;
    var a = card.querySelector('a[href*="/shop/"]');
    if (!a) return;
    var href = a.getAttribute('href') || '';
    var m = href.match(/-(\\d+)(?:[?#\\/]|$)/);
    var pid = m ? m[1] : '';
    if (!pid || vistos[pid]) return;
    var h6 = card.querySelector('h6 a, h5 a, .o_wsale_product_information h6, .oe_product_name, h6, h5');
    var nombre = String((h6 || a).textContent || '').replace(/\\s+/g, ' ').trim();
    if (!nombre || nombre.length < 3) return;
    var pe = card.querySelector('.oe_currency_value');
    vistos[pid] = 1;
    out.push({ id: pid, nombre: nombre, precio: String(pe ? pe.textContent : '').trim(),
               url: new URL(href, location.origin).toString() });
  });
  return JSON.stringify(out.slice(0, 60));
})()
`;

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
    const url = `${BASE}/shop?search=${encodeURIComponent(term)}`;
    await cmd(pws, id++, "Page.navigate", { url });
    await sleep(6000);
    const r = await cmd(pws, id++, "Runtime.evaluate", { expression: EXTRAER, returnByValue: true });
    const val = r.result && r.result.result && r.result.result.value;
    salida[term] = val ? JSON.parse(val) : [];
    console.log(`\n=== ${term}  (${salida[term].length} resultados)`);
    salida[term].slice(0, 6).forEach((p) => console.log(`   ${p.nombre.slice(0, 66)}  |  $${p.precio}`));
  }

  pws.close();
  await cmd(bws, 9999, "Target.closeTarget", { targetId: tid });
  bws.close();
  fs.writeFileSync("resultados_busqueda.json", JSON.stringify(salida, null, 1), "utf8");
  process.exit(0);
})();
