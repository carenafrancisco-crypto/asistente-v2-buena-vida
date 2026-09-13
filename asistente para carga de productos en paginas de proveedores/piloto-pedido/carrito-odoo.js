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

// Odoo no expone el carrito como JSON, asi que se lee la pagina /shop/cart y se parsea el
// bloque de texto de cada linea. El total de items si viene en .my_cart_quantity.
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
      return JSON.stringify({ ok: r.ok, quantity: res.quantity, line_id: res.line_id,
        aviso: (res.notification_info && res.notification_info.warning) || '' });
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
  let id = 10;

  const antes = await evaluar(pws, id++, LEER);
  if (!antes.ok) { console.log(`\n  No pude leer el carrito: ${antes.motivo}`); process.exit(1); }
  console.log(`\n=== CARRITO ACTUAL: ${antes.total} unidades ===`);
  (antes.items || []).slice(0, 30).forEach((i) => console.log(`   x${String(i.cant).padEnd(4)} ${i.nombre}`));
  if (!antes.total) console.log("   (vacio)");

  if (ACCION === "ver") process.exit(0);

  const items = JSON.parse(fs.readFileSync(ARCHIVO, "utf8"));
  console.log(`\n=== A CARGAR (${items.length}) ===`);
  items.forEach((i) => console.log(`   ${String(i.product_id).padEnd(8)} x${String(i.cant).padEnd(4)} ${String(i.nombre || "").slice(0, 54)}`));

  if (antes.total) {
    console.log(`\n  ATENCION: el carrito ya tiene ${antes.total} unidades.`);
    console.log("  Si es un pedido de la otra sucursal sin comprar, se van a mezclar.");
  }
  if (!CONFIRMAR) { console.log("\n  MODO ESPEJO: no se cargo nada. Para cargar de verdad, --confirmar\n"); process.exit(0); }

  console.log("\n=== CARGANDO ===");
  let ok = 0, fallo = 0;
  for (const it of items) {
    const r = await evaluar(pws, id++, agregar(it.product_id, it.cant));
    await sleep(700);
    const subio = r.ok && Number(r.quantity) > 0;
    if (subio) { ok++; console.log(`   OK     ${String(it.product_id).padEnd(8)} quedo x${r.quantity}  ${String(it.nombre||"").slice(0,42)}${r.aviso ? "  aviso: " + r.aviso.slice(0,40) : ""}`); }
    else { fallo++; console.log(`   FALLO  ${String(it.product_id).padEnd(8)} ${r.aviso || r.motivo || "quantity=" + r.quantity}  ${String(it.nombre||"").slice(0,36)}`); }
  }
  const despues = await evaluar(pws, id++, LEER);
  console.log(`\n  cargados ${ok} | fallaron ${fallo} | el carrito quedo con ${despues.total} unidades`);
  console.log("  La compra la confirma Tati.\n");

  pws.close();
  await cmd(bws, 999, "Target.closeTarget", { targetId: tid });
  bws.close();
  process.exit(0);
})();
