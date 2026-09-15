// Abre la ficha de unos productos y dice que contesta la pagina, sin tocar el carrito.
// Sirve para no escribir "no hay" en un informe sin comprobarlo (leccion L-025).
//   node sonda-ficha.js <puerto> <urlBase> <rutas.json>
const http = require("http");
const fs = require("fs");
const PORT = Number(process.argv[2]), BASE = process.argv[3], ENTRADA = process.argv[4];
const get = (p) => new Promise((res, rej) => {
  http.get(`http://127.0.0.1:${PORT}${p}`, (r) => { let d = ""; r.on("data", c => d += c);
    r.on("end", () => { try { res(JSON.parse(d)); } catch (e) { res(d); } }); }).on("error", rej);
});
const sleep = ms => new Promise(r => setTimeout(r, ms));
function cmd(ws, id, m, p) { return new Promise(res => { const h = e => { const r = JSON.parse(e.data); if (r.id === id) { ws.removeEventListener("message", h); res(r); } }; ws.addEventListener("message", h); ws.send(JSON.stringify({ id, method: m, params: p })); }); }
function ficha(ruta) {
  return `(async function(){
    try{
      var r = await fetch(${JSON.stringify(ruta)}, {credentials:'include', redirect:'follow'});
      var t = await r.text();
      var doc = new DOMParser().parseFromString(t,'text/html');
      var pid = doc.querySelector('input[name="product_id"]');
      var boton = doc.querySelector('#add_to_cart, a#add_to_cart, button#add_to_cart, .js_check_product');
      var cuerpo = String(doc.body ? doc.body.textContent : '').replace(/[^ -~]+/g,' ').replace(/  +/g,' ');
      var pistas = [];
      ['no disponible','No disponible','Agotado','Sin stock','fuera de stock','Proximamente','Consultar'].forEach(function(p){
        if (cuerpo.indexOf(p) >= 0) pistas.push(p);
      });
      return JSON.stringify({ status:r.status, url:r.url, product_id: pid?pid.value:null,
        hay_boton: !!boton, boton_clase: boton?String(boton.className).slice(0,80):'',
        boton_deshabilitado: boton ? (boton.hasAttribute('disabled') || String(boton.className).indexOf('disabled')>=0) : null,
        pistas: pistas });
    }catch(e){ return JSON.stringify({error:String(e)}); }
  })()`;
}
(async () => {
  const items = JSON.parse(fs.readFileSync(ENTRADA, "utf8"));
  const v = await get("/json/version");
  const bws = new WebSocket(v.webSocketDebuggerUrl); await new Promise(r => bws.onopen = r);
  const t = await cmd(bws, 1, "Target.createTarget", { url: `${BASE}/shop` });
  const tid = t.result.targetId; await sleep(9000);
  const tabs = await get("/json");
  const pws = new WebSocket(tabs.find(x => x.id === tid).webSocketDebuggerUrl);
  await new Promise(r => pws.onopen = r);
  let id = 10;
  for (const it of items) {
    const ruta = String(it.url || "").split("#")[0].split("?")[0].replace(/^https?:\/\/[^/]+/, "");
    const r = await cmd(pws, id++, "Runtime.evaluate", { expression: ficha(ruta), returnByValue: true, awaitPromise: true });
    const o = JSON.parse(r.result.result.value || "{}");
    console.log(`  ${String(it.pid).padEnd(7)} ${String(it.nombre).slice(0, 40).padEnd(42)} status=${o.status} pid_ficha=${o.product_id} boton=${o.hay_boton} deshab=${o.boton_deshabilitado} pistas=${JSON.stringify(o.pistas || [])}`);
    await sleep(400);
  }
  try { pws.close(); } catch (e) {}
  await cmd(bws, 999, "Target.closeTarget", { targetId: tid });
  process.exit(0);
})();
