// Deja el resumen del carrito a la vista de Tati, en la misma pagina del carrito.
//
//   node resumen-carrito.js <clave> [puerto]
//
//   clave: la de carritos.json (cvnatural-et, bensor-sj, ...)
//   puerto: solo para probar en el otro Chrome; por defecto el de carritos.json
//
// Que hace:
//   1. Instala la extension "extension-resumen" en el Chrome de pedidos (si ya esta, no pasa nada).
//      Chrome tiene que estar abierto con --enable-unsafe-extension-debugging (lo hacen los .bat).
//   2. Arma el informe con lo que quedo en listas/: <clave>.json (lo que se mando a cargar),
//      <clave>-revisar.json (lo que no se cargo solo), <clave>-resultado.json (lo que contesto
//      la web al cargar) y <clave>-notas.json si el piloto dejo notas a mano.
//   3. Lee el carrito REAL de la pagina (cuantas lineas y el total) y lo guarda en el informe.
//   4. Escribe el informe en el localStorage del sitio y recarga la pestaña del carrito para que
//      aparezca el recuadro. Recargar no cambia el carrito.
//
// No agrega, no borra, no compra.
//
// <clave>-notas.json (opcional, lo escribe el piloto cuando sabe algo que los archivos no dicen):
//   { "notas": ["texto", ...],
//     "motivos": { "<nombre BV>": "por que no se cargo, verificado" },
//     "cargados_a_mano": { "<nombre BV>": "nombre en la web, cantidad" } }

const http = require("http");
const fs = require("fs");
const path = require("path");

const AQUI = __dirname;
const CONF = JSON.parse(fs.readFileSync(path.join(AQUI, "carritos.json"), "utf8")).carritos;
const LISTAS = path.join(AQUI, "listas");
const EXTENSION = path.join(AQUI, "extension-resumen");
const TOPE = 2000000; // C-011, subido de 1 a 2 millones por Francisco el 2026-11-09

const CLAVE = process.argv[2];
const c = CONF[CLAVE];
if (!c) { console.log(`  No conozco el carrito "${CLAVE}". Los que hay: ${Object.keys(CONF).join(", ")}`); process.exit(1); }
const PORT = Number(process.argv[3] || c.puerto);
const BASE = c.url.replace(/\/$/, "");
const PAGINA = c.tipo === "woo" ? "/carrito/" : c.tipo === "almacen" ? "/index.php" : "/shop/cart";

const leer = (f, def) => { try { return JSON.parse(fs.readFileSync(path.join(LISTAS, f), "utf8")); } catch (e) { return def; } };
const get = (p) => new Promise((res, rej) => {
  http.get(`http://127.0.0.1:${PORT}${p}`, (r) => {
    let d = ""; r.on("data", (x) => (d += x));
    r.on("end", () => { try { res(JSON.parse(d)); } catch (e) { res(d); } });
  }).on("error", rej);
});
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
let nid = 1;
function cmd(ws, method, params) {
  const id = nid++;
  return new Promise((res) => {
    const h = (m) => { const r = JSON.parse(m.data); if (r.id === id) { ws.removeEventListener("message", h); res(r); } };
    ws.addEventListener("message", h);
    ws.send(JSON.stringify({ id, method, params }));
  });
}
async function conectar(url) {
  const ws = new WebSocket(url);
  await new Promise((r) => (ws.onopen = r));
  return ws;
}
async function ev(ws, expr) {
  const r = await cmd(ws, "Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
  return r.result && r.result.result ? r.result.result.value : undefined;
}

const norm = (s) => String(s || "").replace(/&#(\d+);/g, (_, n) => String.fromCharCode(Number(n)))
  .toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9]+/g, "");
const mismo = (a, b) => { const x = norm(a), y = norm(b); return x && y && (x.startsWith(y) || y.startsWith(x)); };

// Los motivos de los archivos estan en idioma de programa. Esto es lo que lee Tati.
function motivoRevisar(m) {
  if (/no hay equivalencia/.test(m)) return "No tengo anotado cual es en esta web.";
  if (/no esta confirmada/.test(m)) return "Hay uno parecido en la web, no lo cargue sin que lo confirmes.";
  if (/kg/.test(m)) return "Viene en kilos y no pude leer de cuanto es el envase.";
  return m;
}
function motivoFallo(m) {
  if (/agotad|sin stock|out of stock/i.test(m)) return "Sin stock en la web.";
  if (/OTRO producto/.test(m)) return "La web metio otro producto y lo saque.";
  return "La web no lo dejo agregar: " + String(m).replace(/&quot;/g, '"').slice(0, 120);
}
const cantDe = (p) => Array.isArray(p) ? p.map(cantDe).join(" + ") : p && typeof p === "object" ? (p.texto || p.valor) : p;

// Donde mas se consigue lo que falta: otras distribuidoras con equivalencia CONFIRMADA para el
// mismo producto de Buena Vida. El precio es el de referencia guardado: puede estar viejo.
const normProv = (s) => norm(String(s || "").split(" (")[0]);
const EQUIV = (() => {
  const por = {};
  try {
    const db = JSON.parse(fs.readFileSync(path.join(AQUI, "..", "datos", "equivalencias_proveedores.json"), "utf8"));
    for (const e of db.equivalencias || []) {
      if (e.estado !== "confirmado") continue;
      (por[norm(e.producto_buena_vida)] = por[norm(e.producto_buena_vida)] || []).push(e);
    }
  } catch (e) { /* sin equivalencias no hay sugerencias, el resumen sale igual */ }
  return por;
})();
function precioRef(p) {
  if (typeof p === "number") return p;
  const s = String(p || "").trim();
  if (!s) return null;
  const n = Number(s.includes(",") ? s.replace(/\./g, "").replace(",", ".") : s);
  return isFinite(n) && n > 0 ? n : null;
}
function otrasDistribuidoras(bv, propio) {
  const vistos = new Set([propio]), out = [];
  for (const b of [].concat(bv)) {
    for (const e of EQUIV[norm(b)] || []) {
      const k = normProv(e.proveedor);
      if (vistos.has(k)) continue;
      vistos.add(k);
      const p = precioRef(e.precio_referencia);
      out.push(e.proveedor.replace(/_/g, " ") + (p ? " ($ " + Math.round(p).toLocaleString("es-AR") + ")" : ""));
    }
  }
  return out.length ? "Tambien lo tiene: " + out.join(", ") : "";
}

// Lo que se ve en la pagina del carrito, el mismo criterio que el recuadro.
const LEER = `(function(){
  var q = document.querySelectorAll('form.woocommerce-cart-form input.qty, .wc-block-cart-items input[type="number"], input.js_quantity, .js_cart_lines .js_quantity');
  var nombres = [], unidades = 0;
  q.forEach(function(i){
    unidades += Number(i.value) || 0;
    // Odoo 17 (Pepino, Consciencia) arma cada linea como div.o_cart_product, no como tr.
    var row = i.closest('tr') || i.closest('.o_cart_product') || i.closest('li') || i.parentElement;
    var a = row && (row.querySelector('.product-name a, a.wc-block-components-product-name, .td-product_name a, .td-product_name, h6, strong') || row.querySelector('a[href*="/product"], a[href*="/shop/"]'));
    nombres.push({ nombre: String((a && a.textContent) || '').trim(), cant: Number(i.value) || null });
  });
  var t = document.querySelector('.order-total .amount, .wc-block-components-totals-footer-item .wc-block-components-totals-item__value, #order_total .oe_currency_value');
  var total = null;
  if (t) { var s = t.textContent.replace(/[^0-9,]/g, '').replace(',', '.'); total = s ? Number(s) : null; }
  return JSON.stringify({ lineas: q.length, unidades: unidades, nombres: nombres, total: total });
})()`;
// Almacen del Celiaco no tiene pagina de carrito (es una ventana): se lee su propio JSON,
// el mismo que usa carrito-almacen.js.
const LEER_ALMACEN = `(async function(){
  try {
    var r = await fetch('/carritoJson.php?action=show&_=' + Date.now(), { credentials: 'include', cache: 'no-store' });
    var c = await r.json(), arts = (c && c.articulos) || {}, nombres = [], unidades = 0, total = 0, conPrecio = true;
    Object.keys(arts).forEach(function (k) {
      var a = arts[k], cant = Number(a.cantidad) || 0, precio = Number(a.precio);
      unidades += cant;
      nombres.push({ nombre: String(a.descrip || a.descripcion || a.nombre || ''), cant: cant || null, cod: String(a.codigo || '') });
      if (isFinite(precio) && precio > 0) total += precio * cant; else conPrecio = false;
    });
    return JSON.stringify({ lineas: nombres.length, unidades: unidades, nombres: nombres, total: conPrecio && nombres.length ? total : null });
  } catch (e) { return JSON.stringify({ lineas: 0, nombres: [], total: null }); }
})()`;

(async () => {
  const v = await get("/json/version").catch(() => null);
  if (!v) { console.log(`  El Chrome del puerto ${PORT} no esta abierto.`); process.exit(1); }
  const bws = await conectar(v.webSocketDebuggerUrl);

  const ext = await cmd(bws, "Extensions.loadUnpacked", { path: EXTENSION });
  if (ext.error) {
    console.log(`  No pude instalar el recuadro: ${ext.error.message}`);
    console.log("  Ese Chrome se abrio sin el permiso. Cerrarlo y abrirlo con abrir-chrome-pedidos.bat.");
  }

  const lista = leer(`${CLAVE}.json`, []);
  const rev = leer(`${CLAVE}-revisar.json`, { revisar: [], avisos: [] });
  const resultado = leer(`${CLAVE}-resultado.json`, null);
  const notas = leer(`${CLAVE}-notas.json`, { notas: [], motivos: {} });

  // La pestaña del carrito: si ya esta abierta no se navega, se usa esa.
  let tabs = await get("/json");
  let tab = tabs.find((t) => t.type === "page" && t.url.startsWith(BASE) && /carrito|\/cart|index\.php/i.test(t.url));
  if (!tab) {
    const t = await cmd(bws, "Target.createTarget", { url: BASE + PAGINA });
    await sleep(9000);
    tabs = await get("/json");
    tab = tabs.find((x) => x.id === t.result.targetId);
  }
  const pws = await conectar(tab.webSocketDebuggerUrl);
  // Una pestaña abierta de antes muestra el carrito viejo (2026-11-09: decia $1.628.460 con el
  // carrito ya corregido a $792.493). Se recarga antes de leer.
  await cmd(pws, "Page.reload", {});
  await sleep(8000);
  // La pestaña puede estar recien abierta, y el carrito de bloques se dibuja tarde: esperar.
  let carrito = { lineas: 0, nombres: [], total: null };
  for (let i = 0; i < 20 && !carrito.lineas; i++) {
    carrito = JSON.parse(await ev(pws, c.tipo === "almacen" ? LEER_ALMACEN : LEER) || '{"lineas":0,"nombres":[],"total":null}');
    if (!carrito.lineas) await sleep(1000);
  }
  if (!carrito.lineas) { console.log("  El carrito se ve vacio (o no cargo la pagina). No dejo resumen."); process.exit(1); }
  if (!resultado && !carrito.nombres.some((n) => n.nombre)) {
    console.log("  No pude leer los nombres del carrito en esta web. No dejo resumen: diria cosas sin comprobar.");
    process.exit(1);
  }

  const cargados = [], noEntraron = [];
  for (const it of lista) {
    const r = resultado && resultado.find((x) => String(x.id) === String(it.product_id));
    // La cantidad que se muestra es la del carrito, no la de la lista: puede haberse corregido despues.
    // Almacen trae el codigo: se compara por codigo (L-022). El nombre cambia (acentos, tamaño).
    const enCarrito = carrito.nombres.find((n) => (n.cod && n.cod === String(it.product_id)) || mismo(n.nombre, it.nombre));
    const fila = { nombre: it.nombre, cant: enCarrito ? enCarrito.cant : it.cant, url: it.url };
    if (r ? r.estado === "ok" : enCarrito) cargados.push(fila);
    else noEntraron.push({ ...fila, motivo: notas.motivos[it.bv] || (r ? motivoFallo(r.motivo) : "No esta en el carrito."),
      otros: otrasDistribuidoras(it.bv, normProv(c.pedido)) });
  }
  // Lo que el piloto cargo a mano despues de mirar la web: sale de "para revisar" y va a cargados.
  const aMano = notas.cargados_a_mano || {};
  for (const [bv, texto] of Object.entries(aMano)) {
    const enCarrito = carrito.nombres.find((n) => mismo(n.nombre, texto));
    cargados.push({ nombre: texto, cant: enCarrito ? enCarrito.cant : null, motivo: `Pediste "${bv}". Lo busque y lo cargue a mano.` });
  }
  const paraRevisar = (rev.revisar || []).filter((x) => !aMano[x.bv]).map((x) => ({
    nombre: Array.isArray(x.bv) ? x.bv.join(" / ") : x.bv,
    cant: cantDe(x.pide),
    url: x.url,
    motivo: notas.motivos[x.bv] || motivoRevisar(x.motivo) + (x.prov ? ` (en la web: ${x.prov})` : ""),
    otros: otrasDistribuidoras(x.bv, normProv(c.pedido)),
  }));
  const dudas = (rev.avisos || [])
    .map((a) => ({ a, k: cargados.find((k) => mismo(k.nombre, a.prov)) }))
    .filter(({ a, k }) => /envase/.test(a.motivo) && k)
    .map(({ a, k }) => ({ nombre: a.prov, cant: k.cant, motivo: `Pediste "${a.bv}". El nombre no dice si es caja o unidad.` }));

  const informe = {
    v: 1, clave: CLAVE, proveedor: c.nombre.split(" - ")[0], sucursal: c.sucursal || null,
    cuenta_compartida: !!c.cuenta_compartida, fecha: new Date().toISOString(),
    lineas_pedido: lista.length + (rev.revisar || []).length,
    cargados, no_entraron: noEntraron, para_revisar: paraRevisar, dudas, notas: notas.notas || [],
    carrito: { lineas: carrito.lineas, unidades: carrito.unidades, total: carrito.total }, tope: TOPE,
  };
  fs.writeFileSync(path.join(LISTAS, `${CLAVE}-resumen.json`), JSON.stringify(informe, null, 1), "utf8");

  await ev(pws, `localStorage.setItem("buenavida.resumen", ${JSON.stringify(JSON.stringify(informe))}); "ok"`);
  await cmd(pws, "Page.reload", {});

  console.log(`\n  Recuadro listo en el carrito de ${c.nombre}:`);
  console.log(`    cargados ${cargados.length} | no entraron ${noEntraron.length} | para revisar ${paraRevisar.length} | cantidades a mirar ${dudas.length}`);
  console.log(`    el carrito tiene ${carrito.lineas} lineas, total ${carrito.total == null ? "?" : "$" + carrito.total}`);
  pws.close(); bws.close();
  process.exit(0);
})();
