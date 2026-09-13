// Busca en Almacen del Celiaco. Busca con /index.php?bus=<termino> (igual que el adaptador
// de la extension). Los productos NO tienen enlaces: el codigo viene en el texto como
// "COD: 02078", asi que se parsea el bloque de texto, no el HTML de los links.
//
// Uso: node buscar_alm.js <puerto> <archivo_terminos.json>
const http = require("http");
const fs = require("fs");

const PORT = Number(process.argv[2] || 9223);
const TERMS = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));
const BASE = "https://tienda.almacendelceliaco.com.ar";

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

// Bloque por producto:  AGREGAR / COD: xxxxx / nombre / $precio / Sin Impuestos Nacionales: / $precio_sin_imp
const EXTRAER = `JSON.stringify((function(){
  var NL = String.fromCharCode(10);
  var lineas = (document.body.innerText || '').split(NL).map(function(s){return s.trim();}).filter(function(s){return s.length > 0;});
  var out = [];
  for (var i = 0; i < lineas.length; i++) {
    var m = lineas[i].match(/^COD:\\s*(\\w+)/);
    if (!m) continue;
    var cod = m[1];
    var nombre = lineas[i+1] || '';
    var precio = '';
    var sinImp = '';
    for (var j = i + 2; j < Math.min(i + 7, lineas.length); j++) {
      if (lineas[j].indexOf('Sin Impuestos') >= 0) { sinImp = lineas[j+1] || ''; break; }
      if (!precio && lineas[j].charAt(0) === '$') precio = lineas[j];
    }
    if (nombre && nombre.charAt(0) !== '$') {
      out.push({ cod: cod, nombre: nombre, precio: precio, sin_impuestos: sinImp });
    }
  }
  return {
    productos: out,
    mayorista: (document.body.innerText || '').indexOf('MAYORISTA') >= 0
  };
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
    await cmd(pws, id++, "Page.navigate", { url: `${BASE}/index.php?bus=${encodeURIComponent(term)}` });
    await sleep(7000);
    const r = await cmd(pws, id++, "Runtime.evaluate", { expression: EXTRAER, returnByValue: true });
    const val = r.result && r.result.result && r.result.result.value;
    const o = val ? JSON.parse(val) : { productos: [] };
    salida[term] = o.productos || [];
    console.log(`\n=== ${term}  (${salida[term].length})${o.mayorista ? "" : "  [OJO: NO dice MAYORISTA, precios minoristas]"}`);
    salida[term].slice(0, 10).forEach((p) => console.log(`   ${p.cod.padEnd(7)} ${p.nombre.slice(0, 58).padEnd(60)} ${p.sin_impuestos || p.precio}`));
  }

  pws.close();
  await cmd(bws, 9999, "Target.closeTarget", { targetId: tid });
  bws.close();
  fs.writeFileSync("alm_busq.json", JSON.stringify(salida, null, 1), "utf8");
  process.exit(0);
})();
