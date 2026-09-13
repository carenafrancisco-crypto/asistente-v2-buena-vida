// Resuelve el ID de WooCommerce de cada producto buscandolo por nombre en la Store API.
//
//   node resolver-id-woo.js <puerto> <urlBase> <items.json> <salida.json>
//
// items.json: [{ "nombre": "Galletitas Doninas Chips de Chocolate x 200 grs.", "cant": 2 }, ...]
//
// Busca por las primeras palabras significativas del nombre y se queda con el producto cuyo
// nombre coincida. Devuelve tambien si esta disponible, porque la Store API lo dice y eso
// evita cargar algo que el proveedor no puede despachar.
//
// NO toca el carrito.

const http = require("http");
const fs = require("fs");

const PORT = Number(process.argv[2]);
const BASE = process.argv[3];
const ENTRADA = process.argv[4];
const SALIDA = process.argv[5] || "woo_resueltos.json";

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

function buscar(term) {
  return `(async function(){
    try {
      var r = await fetch('/wp-json/wc/store/v1/products?per_page=30&search=' + encodeURIComponent(${JSON.stringify(term)}), { credentials:'include' });
      var j = await r.json();
      return JSON.stringify((j||[]).map(function(p){
        return { id:p.id, nombre:String(p.name), comprable: !!(p.is_purchasable && p.is_in_stock),
                 precio: (p.prices && p.prices.price) || '', stock: p.stock_quantity }; }));
    } catch(e){ return JSON.stringify([]); }
  })()`;
}

const norm = (s) => String(s || "").toLowerCase()
  .normalize("NFD").replace(/[̀-ͯ]/g, "")
  .replace(/[^a-z0-9]+/g, " ").trim();
// Comparar solo los primeros N caracteres no alcanza. Los tres aceites Ebenezer
// (2LT / 1LT / 500ML) comparten los primeros 34 caracteres: con una ventana corta
// se confunden entre si, que es justo donde esta la diferencia de precio.
// Se exige el nombre completo, o que uno contenga al otro (los nombres guardados
// vienen truncados a 44 caracteres de pantallas viejas, leccion L-005).
function mismoNombre(a, b) {
  const x = norm(a).split(" ").join(""), y = norm(b).split(" ").join("");
  if (!x || !y) return false;
  if (x === y) return true;
  const corto = x.length < y.length ? x : y;
  const largo = x.length < y.length ? y : x;
  if (!largo.startsWith(corto)) return false;
  // El nombre corto puede ser el mismo producto truncado ("... x 2LT" vs "... x 2LT bidon"),
  // pero si lo que sobra tiene numeros es otra presentacion ("x 40 g" vs "x 40 g x 10 u").
  return !/[0-9]/.test(largo.slice(corto.length));
}


// La Store API busca con AND sobre todas las palabras: con frases largas no encuentra nada.
// Se usa la palabra mas distintiva (la mas larga que no sea generica).
function termino(nombre) {
  const generico = new Set(["galletitas", "alfajor", "leche", "pack", "caja", "grs", "gr", "kg", "x", "de", "con", "sin", "y", "la", "el", "para"]);
  const palabras = norm(nombre).split(" ").filter((w) => w.length > 3 && !generico.has(w) && !/^\d+$/.test(w));
  return palabras.sort((a, b) => b.length - a.length)[0] || norm(nombre).split(" ")[0];
}

(async () => {
  const items = JSON.parse(fs.readFileSync(ENTRADA, "utf8"));
  const v = await get("/json/version");
  const bws = new WebSocket(v.webSocketDebuggerUrl);
  await new Promise((r) => (bws.onopen = r));
  const t = await cmd(bws, 1, "Target.createTarget", { url: BASE });
  const tid = t.result.targetId;
  await sleep(9000);
  const tabs = await get("/json");
  const pws = new WebSocket(tabs.find((x) => x.id === tid).webSocketDebuggerUrl);
  await new Promise((r) => (pws.onopen = r));

  const listos = [], problemas = [];
  let id = 10;
  const cache = {};
  for (const it of items) {
    const term = termino(it.nombre);
    if (!cache[term]) {
      const r = await cmd(pws, id++, "Runtime.evaluate", { expression: buscar(term), returnByValue: true, awaitPromise: true });
      const val = r.result && r.result.result && r.result.result.value;
      cache[term] = val ? JSON.parse(val) : [];
      await sleep(450);
    }
    const cands = cache[term];
    const objetivo = norm(it.nombre);
    let elegido = cands.find((c) => norm(c.nombre) === objetivo);
    if (!elegido) {
      const parecidos = cands.filter((c) => mismoNombre(c.nombre, it.nombre));
      // Si mas de uno encaja, no se elige: asi se pisaron los tres aceites Ebenezer.
      if (parecidos.length > 1) {
        problemas.push({ ...it, termino: term, motivo: `"${it.nombre.slice(0,44)}" encaja con ${parecidos.length} productos distintos, no elijo solo` });
        continue;
      }
      elegido = parecidos[0];
    }
    if (!elegido) { problemas.push({ ...it, termino: term, motivo: `no encontre "${it.nombre.slice(0,44)}" buscando "${term}" (${cands.length} resultados)` }); continue; }
    if (!elegido.comprable) { problemas.push({ ...it, id: elegido.id, motivo: "el proveedor lo marca NO DISPONIBLE" }); continue; }
    listos.push({ id: elegido.id, cant: it.cant, nombre: elegido.nombre, precio: elegido.precio, stock: elegido.stock });
  }

  fs.writeFileSync(SALIDA, JSON.stringify(listos, null, 1), "utf8");
  fs.writeFileSync(SALIDA.replace(/\.json$/, "_problemas.json"), JSON.stringify(problemas, null, 1), "utf8");
  console.log(`\n  resueltos     : ${listos.length}`);
  console.log(`  con problemas : ${problemas.length}`);
  listos.slice(0, 12).forEach((x) => console.log(`     ${String(x.id).padEnd(7)} x${String(x.cant).padEnd(4)} ${x.nombre.slice(0, 52)}`));
  if (problemas.length) {
    console.log("\n  problemas:");
    problemas.slice(0, 12).forEach((x) => console.log(`     ${String(x.nombre).slice(0, 40).padEnd(42)} ${x.motivo.slice(0, 54)}`));
  }
  pws.close();
  await cmd(bws, 999, "Target.closeTarget", { targetId: tid });
  bws.close();
  process.exit(0);
})();
