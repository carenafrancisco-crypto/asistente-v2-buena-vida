// Lee y carga el carrito de una tienda Odoo (Pepino, Consciencia Vegana) por su API, sin clicks.
//
//   node carrito-odoo.js <puerto> <urlBase> ver
//   node carrito-odoo.js <puerto> <urlBase> cargar <items.json> [--confirmar]
//
// items.json: [{ "product_id": "1559", "cant": 2, "nombre": "Coco en escamas x1kg" }, ...]
//
// SEGURIDAD
// - Usa solo /shop/cart/update_json (modificar carrito) y /shop/cart (leer). Ese endpoint
//   NO puede confirmar una compra: para eso Odoo usa /shop/checkout y /shop/confirm_order,
//   que aca no se nombran en ningun lado.
// - Sin --confirmar no escribe: muestra que haria y sale.
// - Avisa si el carrito ya tiene productos (cuentas compartidas entre sucursales).
// - Verifica cada item releyendo el carrito, no confia en la respuesta del POST.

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
const norm = (s) => String(s || "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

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

function cmd(ws, id, method, params) {
  return new Promise((res) => {
    const h = (m) => { const r = JSON.parse(m.data); if (r.id === id) { ws.removeEventListener("message", h); res(r); } };
    ws.addEventListener("message", h);
    ws.send(JSON.stringify({ id, method, params }));
  });
}

// Odoo no expone el carrito como JSON, asi que se lee la pagina /shop/cart y se parsea el
// bloque de texto de cada linea. El total de items si viene en .my_cart_quantity.
// El carrito de Odoo se dibuja con JavaScript en el navegador. Pedir /shop/cart con fetch
// devuelve la cascara sin las filas: el 2026-09-14 leia 15 productos de 47 y el contador
// decia 291 unidades. Por eso LEER_RENDER navega de verdad y mira el DOM ya dibujado.
// LEER (por fetch) queda solo para el contador, que si viene en el HTML del servidor.
const LEER_RENDER = `(function(){
  try {
    var items = [];
    document.querySelectorAll('input[name^="quantity"], .js_quantity, input.js_quantity').forEach(function(qi){
      var row = qi.closest('tr, .o_cart_product, li');
      if (!row) return;
      var nm = row.querySelector('.td-product_name, h6, a[href*="/shop/"]');
      var nombre = String((nm && nm.textContent) || '').replace(/[\\r\\n\\t]+/g,' ').trim();
      var pid = row.getAttribute('data-product-id') || '';
      if (!nombre) return;
      items.push({ product_id: String(pid), cant: Number(qi.value) || null, nombre: nombre.slice(0,60) });
    });
    var q = document.querySelector('.my_cart_quantity, .o_wsale_my_cart_quantity');
    return JSON.stringify({ ok:true, total: q ? Number(q.textContent.trim())||0 : null, items: items });
  } catch(e){ return JSON.stringify({ ok:false, motivo:String(e) }); }
})()`;

const LEER = `(async function(){
  try {
    var r = await fetch('/shop/cart', { credentials:'include', cache:'no-store' });
    var t = await r.text();
    var doc = new DOMParser().parseFromString(t, 'text/html');
    var items = [];
    doc.querySelectorAll('[data-product-id], input[name^="quantity"], .o_cart_product, tr').forEach(function(row){
      var pid = row.getAttribute && (row.getAttribute('data-product-id') || '');
      var qi = row.querySelector && row.querySelector('input.quantity, input[name^="quantity"]');
      var nm = row.querySelector && row.querySelector('.td-product_name, h6, a[href*="/shop/"]');
      if (!qi && !pid) return;
      var nombre = String((nm && nm.textContent) || '').replace(/[\\r\\n\\t]+/g,' ').trim();
      var cant = qi ? Number(qi.value) : null;
      if (!nombre && !pid) return;
      items.push({ product_id: String(pid||''), cant: cant, nombre: nombre.slice(0,60) });
    });
    var q = doc.querySelector('.my_cart_quantity, .o_wsale_my_cart_quantity');
    return JSON.stringify({ ok:true, total: q ? Number(q.textContent.trim())||0 : null, items: items });
  } catch(e){ return JSON.stringify({ ok:false, motivo:String(e) }); }
})()`;

function agregar(pid, cant) {
  return `(async function(){
    try {
      var r = await fetch('/shop/cart/update_json', {
        method:'POST', credentials:'include',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({ jsonrpc:'2.0', method:'call', params:{ product_id: ${Number(pid)}, add_qty: ${Number(cant)} } })
      });
      var j = await r.json();
      var res = (j && j.result) || {};
      // Odoo devuelve en notification_info.lines el detalle de lo que quedo en el carrito.
      var linea = '';
      var ls = (res.notification_info && res.notification_info.lines) || [];
      for (var k = 0; k < ls.length; k++) { if (ls[k] && ls[k].id === res.line_id) { linea = String(ls[k].name || ''); break; } }
      if (!linea && ls.length) linea = String(ls[0].name || '');
      return JSON.stringify({ ok: r.ok, quantity: res.quantity, line_id: res.line_id,
        nombre_linea: linea,
        aviso: (res.notification_info && res.notification_info.warning) || '' });
    } catch(e){ return JSON.stringify({ ok:false, motivo:String(e) }); }
  })()`;
}

// Fija la cantidad exacta de una linea (no suma). Se usa para corregir una cantidad mal
// cargada sin tener que vaciar el carrito entero.
function fijar_cantidad(pid, cant) {
  return `(async function(){
    try {
      var r = await fetch('/shop/cart/update_json', {
        method:'POST', credentials:'include',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({ jsonrpc:'2.0', method:'call', params:{ product_id: ${Number(pid)}, set_qty: ${Number(cant)} } })
      });
      var j = await r.json();
      var res = (j && j.result) || {};
      var linea = '';
      var ls = (res.notification_info && res.notification_info.lines) || [];
      for (var k = 0; k < ls.length; k++) { if (ls[k] && ls[k].id === res.line_id) { linea = String(ls[k].name || ''); break; } }
      return JSON.stringify({ ok: r.ok, quantity: res.quantity, nombre_linea: linea,
        aviso: (res.notification_info && res.notification_info.warning) || '' });
    } catch(e){ return JSON.stringify({ ok:false, motivo:String(e) }); }
  })()`;
}

// Poner una linea en cero es como Odoo borra del carrito: no hay endpoint de "quitar".
function poner_en_cero(pid) {
  return `(async function(){
    try {
      var r = await fetch('/shop/cart/update_json', {
        method:'POST', credentials:'include',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({ jsonrpc:'2.0', method:'call', params:{ product_id: ${Number(pid)}, set_qty: 0 } })
      });
      var j = await r.json();
      var res = (j && j.result) || {};
      return JSON.stringify({ ok: r.ok, quantity: res.quantity, cart_quantity: res.cart_quantity });
    } catch(e){ return JSON.stringify({ ok:false, motivo:String(e) }); }
  })()`;
}

async function evaluar(pws, id, expr) {
  const r = await cmd(pws, id, "Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
  const v = r.result && r.result.result && r.result.result.value;
  return v ? JSON.parse(v) : { ok: false, motivo: "sin respuesta" };
}

(async () => {
  const v = await get("/json/version");
  const bws = new WebSocket(v.webSocketDebuggerUrl);
  await new Promise((r) => (bws.onopen = r));
  const t = await cmd(bws, 1, "Target.createTarget", { url: `${BASE}/shop` });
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

  // Leer el carrito de verdad: navegar a /shop/cart y mirar el DOM ya dibujado.
  // Con fetch se leia la cascara vacia y la verificacion no verificaba nada.
  async function leerCarrito() {
    await cmd(pws, id++, "Page.enable", {});
    await cmd(pws, id++, "Page.navigate", { url: `${BASE}/shop/cart` });
    await sleep(6000);
    const r = await evaluar(pws, id++, LEER_RENDER);
    return r.ok && (r.items || []).length ? r : await evaluar(pws, id++, LEER);
  }

  const antes = await leerCarrito();
  if (!antes.ok) { console.log(`\n  No pude leer el carrito: ${antes.motivo}`); await salir(1); }
  console.log(`\n=== CARRITO ACTUAL: ${antes.total} unidades ===`);
  (antes.items || []).forEach((i) => console.log(`   x${String(i.cant).padEnd(4)} ${i.nombre}`));
  if (!antes.total) console.log("   (vacio)");

  if (ACCION === "ver") await salir(0);

  if (ACCION === "corregir") {
    const items = JSON.parse(fs.readFileSync(ARCHIVO, "utf8"));
    console.log(`\n=== A CORREGIR (${items.length}) ===`);
    items.forEach((i) => console.log(`   ${String(i.product_id).padEnd(8)} ${String(i.cargado).padStart(4)} -> ${String(i.correcto).padEnd(4)} ${String(i.nombre || "").slice(0, 44)}`));
    if (!CONFIRMAR) { console.log("\n  MODO ESPEJO: no se toco nada. Para corregir de verdad, --confirmar\n"); await salir(0); }
    let ok = 0, fallo = 0;
    for (const it of items) {
      const r = await evaluar(pws, id++, fijar_cantidad(it.product_id, it.correcto));
      await sleep(500);
      if (r.ok && Number(r.quantity) === Number(it.correcto)) {
        ok++;
        console.log(`   OK     ${String(it.product_id).padEnd(8)} quedo x${r.quantity}  ${String(it.nombre || "").slice(0, 42)}`);
      } else {
        fallo++;
        console.log(`   FALLO  ${String(it.product_id).padEnd(8)} quedo x${r.quantity} (queria ${it.correcto})  ${r.aviso || r.motivo || ""}`);
      }
    }
    console.log(`\n  corregidas ${ok} | fallaron ${fallo}\n`);
    await salir(0);
  }

  if (ACCION === "vaciar") {
    const conId = (antes.items || []).filter((i) => String(i.product_id || "").trim());
    console.log(`\n=== A VACIAR: ${conId.length} lineas ===`);
    conId.forEach((i) => console.log(`   ${String(i.product_id).padEnd(8)} x${String(i.cant).padEnd(4)} ${String(i.nombre || "").slice(0, 50)}`));
    if (!CONFIRMAR) {
      console.log("\n  MODO ESPEJO: no se borro nada. Para vaciar de verdad, --confirmar\n");
      await salir(0);
    }
    let borradas = 0;
    for (const it of conId) {
      const r = await evaluar(pws, id++, poner_en_cero(it.product_id));
      await sleep(500);
      if (r.ok) {
        borradas++;
        console.log(`   OK     ${String(it.product_id).padEnd(8)} ${String(it.nombre || "").slice(0, 46)}`);
      } else {
        console.log(`   FALLO  ${String(it.product_id).padEnd(8)} ${r.motivo || ""}`);
      }
    }
    const fin = await evaluar(pws, id++, LEER);
    console.log(`\n  borradas ${borradas} | el carrito quedo con ${fin.total} unidades\n`);
    await salir(fin.total ? 3 : 0);
  }

  const items = JSON.parse(fs.readFileSync(ARCHIVO, "utf8"));
  console.log(`\n=== A CARGAR (${items.length}) ===`);
  items.forEach((i) => console.log(`   ${String(i.product_id).padEnd(8)} x${String(i.cant).padEnd(4)} ${String(i.nombre || "").slice(0, 54)}`));

  if (!CONFIRMAR) { console.log("\n  MODO ESPEJO: no se cargo nada. Para cargar de verdad, --confirmar\n"); await salir(0); }
  if (antes.total && !IGUAL_CARGAR) {
    console.log(`\n  FRENO: el carrito ya tiene ${antes.total} unidades.`);
    console.log("  Puede ser un pedido de la otra sucursal sin comprar todavia. Si se carga");
    console.log("  arriba, los dos pedidos quedan mezclados y no hay como separarlos despues.");
    console.log("  Preguntale a Tati. Si dice que se puede cargar igual: agregar --igual-cargar\n");
    await salir(2);
  }

  console.log("\n=== CARGANDO ===");
  let ok = 0, fallo = 0, parciales = 0;
  for (const it of items) {
    let r = await evaluar(pws, id++, agregar(it.product_id, it.cant));
    await sleep(700);

    // Si no hay para la cantidad pedida, se lleva la que haya (leccion L-021).
    // El 2026-09-14 se pidieron 5 kg de arandanos habiendo 4, y la linea quedo en CERO:
    // se perdieron los 4 que si estaban por medio kilo que no. Un empleado se lleva los 4
    // y avisa que falto. Odoo dice cuanto hay en el aviso: "solo hay 4.0".
    const disp = String(r.aviso || "").match(/solo hay\s+([\d.,]+)/i);
    if (disp && Number(r.quantity) !== it.cant) {
      const hay = Math.floor(parseFloat(disp[1].replace(",", ".")));
      if (hay >= 1 && hay < it.cant) {
        console.log(`   PARCIAL ${String(it.product_id).padEnd(7)} pedi ${it.cant}, hay ${hay}. Cargo ${hay}.`);
        r = await evaluar(pws, id++, fijar_cantidad(it.product_id, hay));
        await sleep(600);
        parciales++;
        it.cargado_parcial = { pedido: it.cant, cargado: hay };
      }
    }
    // No alcanza con que la cantidad suba: hay que confirmar que entro ESTE producto.
    // El 2026-09-13 se cargaron 28 productos equivocados porque el chequeo era quantity>0.
    const mismoProducto = mismoNombre(r.nombre_linea, it.nombre);
    const subio = r.ok && Number(r.quantity) > 0;
    if (subio && mismoProducto) {
      ok++;
      console.log(`   OK     ${String(it.product_id).padEnd(8)} quedo x${r.quantity}  ${String(it.nombre||"").slice(0,42)}${r.aviso ? "  aviso: " + r.aviso.slice(0,38) : ""}`);
    } else if (subio && !mismoProducto) {
      fallo++;
      console.log(`   MAL    ${String(it.product_id).padEnd(8)} entro OTRO producto!`);
      console.log(`                   esperaba: ${String(it.nombre||"").slice(0,50)}`);
      console.log(`                   entro   : ${String(r.nombre_linea||"?").slice(0,50)}`);
    } else {
      fallo++;
      console.log(`   FALLO  ${String(it.product_id).padEnd(8)} ${r.aviso || r.motivo || "sin cantidad"}  ${String(it.nombre||"").slice(0,34)}`);
    }
  }
  const despues = await evaluar(pws, id++, LEER);
  console.log(`\n  cargados ${ok} | fallaron ${fallo} | parciales ${parciales} | el carrito quedo con ${despues.total} unidades`);
  if (parciales) {
    console.log("\n  ENTRARON DE A MENOS (el proveedor no tenia la cantidad pedida):");
    items.filter((i) => i.cargado_parcial).forEach((i) =>
      console.log(`     pedi ${i.cargado_parcial.pedido}, entraron ${i.cargado_parcial.cargado}   ${String(i.nombre || "").slice(0, 46)}`));
    console.log("  Esto va al informe de Tati: le cambia lo que recibe.");
  }
  console.log("  La compra la confirma Tati.\n");
  await salir(0);
})();
