// Lee y carga el carrito de una tienda WooCommerce (Zucchi, Bensor) por la Store API.
//
//   node carrito-woo.js <puerto> <urlBase> ver
//   node carrito-woo.js <puerto> <urlBase> buscar <terminos.json>
//   node carrito-woo.js <puerto> <urlBase> cargar <items.json> [--confirmar]
//   node carrito-woo.js <puerto> <urlBase> vaciar --confirmar   (solo si Tati lo pidio)
//
// items.json: [{ "id": 11982, "cant": 2, "nombre": "Alfajor Doninas ..." }, ...]
//
// SEGURIDAD
// - Usa solo /wp-json/wc/store/v1/cart (leer), /cart/add-item (agregar) y /products (buscar).
//   La Store API tiene endpoints de checkout, pero aca NO se nombran en ningun lado.
// - Sin --confirmar no escribe: muestra que haria y sale.
// - Avisa si el carrito ya tiene productos (Zucchi y Bensor comparten cuenta entre sucursales).
// - Verifica comparando EL PRODUCTO que quedo, no solo que suba el total. El 2026-09-13 se
//   cargaron 28 productos equivocados en Odoo por chequear solo la cantidad (leccion L-008).

const http = require("http");
const fs = require("fs");

const PORT = Number(process.argv[2]);
const BASE = process.argv[3];
const ACCION = process.argv[4] || "ver";
const ARCHIVO = process.argv[5];
const CONFIRMAR = process.argv.includes("--confirmar");
// Cargar arriba de un carrito que ya tiene cosas mezcla dos pedidos sin vuelta atras.
// Por eso frena y sale con codigo 2. Solo sigue si alguien lo decidio a mano despues
// de hablar con Tati, que es la unica que sabe si ese carrito ya se compro.
const IGUAL_CARGAR = process.argv.includes("--igual-cargar");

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

// La Store API devuelve SU propia sesion de carrito, que no siempre es la misma que ve el
// usuario en /carrito/. El 2026-09-13 reporto 0 productos mientras la pagina mostraba 36.
// Por eso el nonce se saca de la API (que es donde hace falta) pero el CONTENIDO se lee de
// la pagina del carrito, que es lo que realmente va a comprar Tati.
const NONCE = `(async function(){
  try {
    var ra = await fetch('/wp-json/wc/store/v1/cart', { credentials:'include', cache:'no-store' });
    return JSON.stringify({ ok:true, nonce: ra.headers.get('Nonce') || ra.headers.get('X-WC-Store-API-Nonce') || '' });
  } catch(e){ return JSON.stringify({ ok:false, motivo:String(e) }); }
})()`;

// Leer /carrito/ con fetch tambien daba 0 (P-006): el HTML que devuelve no es el que se ve.
// Esto corre en la pestaña YA NAVEGADA a /carrito/ (ver leerCarrito), sobre el documento real.
const VER = `(async function(){
  try {
    var doc = document;
    var items = [];
    // Cada tema de WooCommerce arma la tabla distinto. Lo estable es el input de cantidad:
    // se busca cada uno y se toma el nombre de la fila que lo contiene.
    doc.querySelectorAll('form.woocommerce-cart-form input.qty, input[name^="cart["], .wc-block-cart-items input[type="number"]').forEach(function(qi){
      var row = qi.closest('tr') || qi.closest('li') || qi.parentElement;
      if (!row) return;
      // .product-name primero: con 'td a' suelto agarraba la "x" de borrar como nombre (2026-10-30).
      // Carrito "de bloques" (Bensor, 2026-11-02): el nombre esta en .wc-block-components-product-name;
      // el primer link a /producto/ es la foto, sin texto, y la linea se perdia.
      var a = row.querySelector('.product-name a, a.wc-block-components-product-name') || row.querySelector('a[href*="/producto/"], a[href*="/product/"]');
      // Doble barra: esto vive adentro de un template de JS y "\s" solo se vuelve "s" (comia las s).
      var nombre = String((a && a.textContent) || '').split(/\\s+/).join(' ').trim();
      if (!nombre) {
        var celdas = row.querySelectorAll('td');
        for (var k = 0; k < celdas.length && !nombre; k++) {
          var txt = String(celdas[k].textContent || '').split(/\\s+/).join(' ').trim();
          if (txt.length > 6 && txt.indexOf('$') < 0) nombre = txt;
        }
      }
      if (!nombre) return;
      var rm = row.querySelector('a.remove');
      items.push({ id: rm ? (rm.getAttribute('data-product_id') || '') : '', nombre: nombre.slice(0,60), cant: Number(qi.value) || null,
                   borrar: rm ? rm.href : '', key: row.getAttribute('data-cart-item-key') || '' });
    });
    // Sin sesion WooCommerce muestra un carrito de visitante, vacio, y la carga iria ahi.
    var logueado = document.body.classList.contains('logged-in') || /Cerrar sesi/i.test(document.body.innerText);
    return JSON.stringify({ ok:true, logueado: logueado, items: items, total: null });
  } catch(e){ return JSON.stringify({ ok:false, motivo:String(e) }); }
})()`;

function buscar(term) {
  return `(async function(){
    try {
      var r = await fetch('/wp-json/wc/store/v1/products?per_page=20&search=' + encodeURIComponent(${JSON.stringify(term)}), { credentials:'include' });
      var j = await r.json();
      return JSON.stringify({ ok:true, productos: (j||[]).map(function(p){
        return { id:p.id, nombre:String(p.name).slice(0,66),
                 precio:(p.prices && p.prices.price) || '', stock:p.stock_quantity,
                 comprable:p.is_purchasable && p.is_in_stock }; }) });
    } catch(e){ return JSON.stringify({ ok:false, motivo:String(e) }); }
  })()`;
}

function agregar(pid, cant, nonce) {
  return `(async function(){
    try {
      var r = await fetch('/wp-json/wc/store/v1/cart/add-item', {
        method:'POST', credentials:'include',
        headers:{ 'Content-Type':'application/json', 'Nonce': ${JSON.stringify(nonce)} },
        body: JSON.stringify({ id: ${Number(pid)}, quantity: ${Number(cant)} })
      });
      var j = await r.json();
      if (!r.ok) return JSON.stringify({ ok:false, motivo: String(j.message || r.status).slice(0,130) });
      var mio = (j.items||[]).filter(function(i){ return i.id === ${Number(pid)}; })[0];
      return JSON.stringify({ ok:true, nombre_linea: mio ? String(mio.name) : '', cant: mio ? mio.quantity : 0 });
    } catch(e){ return JSON.stringify({ ok:false, motivo:String(e) }); }
  })()`;
}

// Navega la pestaña a /carrito/ y lee lo que se ve. Despues la pestaña queda ahi: los fetch
// de agregar andan igual desde cualquier pagina del sitio.
async function leerCarrito(pws, id) {
  await cmd(pws, id, "Page.navigate", { url: BASE.replace(/\/$/, "") + "/carrito/" });
  await sleep(6000);
  return ev(pws, id + 1, VER);
}

async function ev(pws, id, expr) {
  const r = await cmd(pws, id, "Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
  const v = r.result && r.result.result && r.result.result.value;
  return v ? JSON.parse(v) : { ok: false, motivo: "sin respuesta" };
}
// La Store API devuelve el nombre con entidades HTML (&#8220; en vez de comillas): sin
// decodificarlas, el mismo producto daba "entro OTRO producto" (medido 2026-10-30, 32 falsos).
const sinEntidades = (s) => String(s || "")
  .replace(/&#(\d+);/g, (_, n) => String.fromCharCode(Number(n)))
  .replace(/&amp;/g, "&").replace(/&quot;/g, '"').replace(/&#039;/g, "'");
const norm = (s) => sinEntidades(s).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "")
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


(async () => {
  const v = await get("/json/version");
  const bws = new WebSocket(v.webSocketDebuggerUrl);
  await new Promise((r) => (bws.onopen = r));
  const t = await cmd(bws, 1, "Target.createTarget", { url: BASE });
  const tid = t.result.targetId;
  await sleep(10000);
  const tabs = await get("/json");
  const pws = new WebSocket(tabs.find((x) => x.id === tid).webSocketDebuggerUrl);
  await new Promise((r) => (pws.onopen = r));

  // Toda salida pasa por aca: si no, la pestaña queda abierta y se acumulan en Chrome.
  async function salir(codigo) {
    try { pws.close(); } catch (e) {}
    try { await cmd(bws, 99999, "Target.closeTarget", { targetId: tid }); } catch (e) {}
    try { bws.close(); } catch (e) {}
    process.exit(codigo || 0);
  }
  let id = 10;

  const antes = await leerCarrito(pws, id); id += 2;
  if (!antes.ok) { console.log(`\n  No pude leer el carrito: ${antes.motivo}`); await salir(1); }
  if (!antes.logueado) { console.log("\n  No hay sesion iniciada en este Chrome. Correr login-proveedor.js antes."); await salir(1); }
  console.log(`\n=== CARRITO ACTUAL (${antes.items.length} productos) ===`);
  antes.items.forEach((i) => console.log(`   ${String(i.id).padEnd(7)} x${String(i.cant).padEnd(4)} ${i.nombre}`));
  if (!antes.items.length) console.log("   (vacio)");

  if (ACCION === "ver") await salir(0);

  // Vaciar usa los mismos links de borrar que la "x" de la pagina. Nunca por cuenta propia:
  // puede ser un pedido de la otra sucursal sin comprar.
  if (ACCION === "vaciar") {
    if (!CONFIRMAR) { console.log("\n  Para vaciar de verdad: --confirmar (solo si Tati lo pidio)\n"); await salir(0); }
    // El carrito de bloques no tiene links de borrar: ahi se borra por la Store API con la clave de la linea.
    const n = antes.items.some((i) => !i.borrar && i.key) ? await ev(pws, id++, NONCE) : {};
    for (const i of antes.items) {
      if (i.borrar) {
        await ev(pws, id++, `fetch(${JSON.stringify(i.borrar)}, { credentials: 'include' }).then(function(r){ return JSON.stringify({ ok: r.ok }); })`);
      } else if (i.key) {
        await ev(pws, id++, `fetch('/wp-json/wc/store/v1/cart/remove-item', { method:'POST', credentials:'include',
          headers:{ 'Content-Type':'application/json', 'Nonce': ${JSON.stringify(n.nonce || "")} },
          body: JSON.stringify({ key: ${JSON.stringify(i.key)} }) }).then(function(r){ return JSON.stringify({ ok: r.ok }); })`);
      }
      await sleep(400);
    }
    const fin = await leerCarrito(pws, id); id += 2;
    console.log(`\n  carrito vaciado: quedan ${fin.items.length} productos\n`);
    await salir(fin.items.length ? 1 : 0);
  }

  if (ACCION === "buscar") {
    const terms = JSON.parse(fs.readFileSync(ARCHIVO, "utf8"));
    const salida = {};
    for (const term of terms) {
      const r = await ev(pws, id++, buscar(term));
      salida[term] = r.productos || [];
      console.log(`\n=== ${term}  (${salida[term].length})`);
      salida[term].slice(0, 10).forEach((p) =>
        console.log(`   ${String(p.id).padEnd(7)} ${p.nombre.slice(0, 52).padEnd(54)} ${p.comprable ? "" : "NO DISPONIBLE"}`));
      await sleep(500);
    }
    fs.writeFileSync("woo_api_busq.json", JSON.stringify(salida, null, 1), "utf8");
    await salir(0);
  }

  const items = JSON.parse(fs.readFileSync(ARCHIVO, "utf8"));
  console.log(`\n=== A CARGAR (${items.length}) ===`);
  items.forEach((i) => console.log(`   ${String(i.id).padEnd(7)} x${String(i.cant).padEnd(4)} ${String(i.nombre || "").slice(0, 54)}`));
  if (!CONFIRMAR) { console.log("\n  MODO ESPEJO: no se cargo nada. Para cargar de verdad, --confirmar\n"); await salir(0); }
  if (antes.items.length && !IGUAL_CARGAR) {
    console.log(`\n  FRENO: el carrito ya tiene ${antes.items.length} productos. Zucchi y Bensor comparten cuenta entre sucursales.`);
    console.log("  Puede ser un pedido de la otra sucursal sin comprar todavia. Si se carga");
    console.log("  arriba, los dos pedidos quedan mezclados y no hay como separarlos despues.");
    console.log("  Preguntale a Tati. Si dice que se puede cargar igual: agregar --igual-cargar\n");
    await salir(2);
  }

  console.log("\n=== CARGANDO ===");
  let ok = 0, fallo = 0;
  // Lo que contesto la web por cada producto. Lo lee resumen-carrito.js para el recuadro de Tati.
  const resultado = [];
  const archivoResultado = ARCHIVO.replace(/-carga\.json$/, "") + "-resultado.json";
  for (const it of items) {
    const est = await ev(pws, id++, NONCE);
    const r = await ev(pws, id++, agregar(it.id, it.cant, est.nonce || ""));
    await sleep(700);
    if (!r.ok) {
      fallo++; resultado.push({ id: it.id, estado: "fallo", motivo: r.motivo });
      console.log(`   FALLO  ${String(it.id).padEnd(7)} ${r.motivo}  ${String(it.nombre||"").slice(0,32)}`); continue;
    }
    const mismo = mismoNombre(r.nombre_linea, it.nombre);
    resultado.push({ id: it.id, estado: mismo ? "ok" : "mal", motivo: mismo ? "" : "entro OTRO producto: " + r.nombre_linea });
    if (mismo) { ok++; console.log(`   OK     ${String(it.id).padEnd(7)} quedo x${r.cant}  ${String(it.nombre||"").slice(0,46)}`); }
    else {
      fallo++;
      console.log(`   MAL    ${String(it.id).padEnd(7)} entro OTRO producto!`);
      console.log(`                  esperaba: ${String(it.nombre||"").slice(0,50)}`);
      console.log(`                  entro   : ${String(r.nombre_linea||"?").slice(0,50)}`);
    }
  }
  fs.writeFileSync(archivoResultado, JSON.stringify(resultado, null, 1), "utf8");
  const fin = await leerCarrito(pws, id); id += 2;
  console.log(`\n  cargados ${ok} | fallaron ${fallo} | el carrito quedo con ${fin.items.length} productos`);
  console.log("  La compra la confirma Tati.\n");
  await salir(0);
})();
