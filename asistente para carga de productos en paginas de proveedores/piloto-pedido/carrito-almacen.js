// Lee y carga el carrito de Almacen del Celiaco usando su propia API HTTP, sin clicks.
//
//   node carrito-almacen.js <puerto> ver
//   node carrito-almacen.js <puerto> cargar <items.json>     [--confirmar]
//   node carrito-almacen.js <puerto> vaciar --confirmar      (solo si Tati lo pidio)
//
// items.json: [{ "cod": "05000", "cant": 2, "nombre": "Mixcroc x45g" }, ...]
//
// SEGURIDAD
// - Solo usa /add_carrito.php (agregar) y /carritoJson.php (leer y, para vaciar, action=delete,
//   que es lo que hace la "x" de la pagina). Esos son los dos unicos endpoints que toca. NO existe aca ninguna llamada que confirme o finalice una compra:
//   no es que este prohibido, es que no esta escrito.
// - Sin --confirmar no carga nada: muestra lo que haria y sale (modo espejo).
// - Antes de cargar avisa si el carrito ya tiene cosas, para no pisar un pedido a medio
//   armar de la otra sucursal.
// - Verifica cada item leyendo el carrito despues de agregarlo. Si no subio, lo reporta.

const http = require("http");
const fs = require("fs");

const PORT = Number(process.argv[2] || 9223);
const ACCION = process.argv[3] || "ver";
const ARCHIVO = process.argv[4];
const CONFIRMAR = process.argv.includes("--confirmar");
// Cargar arriba de un carrito que ya tiene cosas mezcla dos pedidos sin vuelta atras.
// Por eso frena y sale con codigo 2. Solo sigue si alguien lo decidio a mano despues
// de hablar con Tati, que es la unica que sabe si ese carrito ya se compro.
const IGUAL_CARGAR = process.argv.includes("--igual-cargar");
const HOME = "https://tienda.almacendelceliaco.com.ar/";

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

const LEER_CARRITO = `(async function(){
  try {
    var r = await fetch('/carritoJson.php?action=show&_=' + Date.now(), { credentials: 'include', cache: 'no-store' });
    if (!r.ok) return JSON.stringify({ ok: false, motivo: 'status ' + r.status });
    var c = await r.json();
    var items = [];
    var arts = (c && c.articulos) || {};
    Object.keys(arts).forEach(function (k) {
      var a = arts[k];
      items.push({ cod: String(a.codigo || ''), cant: Number(a.cantidad) || 0, nombre: String(a.descrip || a.descripcion || a.nombre || ''),
                   orden: a.orden, precio: Number(a.precio) || null });
    });
    return JSON.stringify({ ok: true, items: items });
  } catch (e) { return JSON.stringify({ ok: false, motivo: String(e) }); }
})()`;

function agregar(cod, cant) {
  return `(async function(){
    try {
      var f = new URLSearchParams();
      f.set('action', 'ajax');
      f.set('cod', ${JSON.stringify(String(cod))});
      f.set('cant', ${JSON.stringify(String(cant))});
      var r = await fetch('/add_carrito.php', {
        method: 'POST', credentials: 'include',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8', 'X-Requested-With': 'XMLHttpRequest' },
        body: f.toString()
      });
      var t = await r.text();
      return JSON.stringify({ ok: r.ok, status: r.status, body: String(t).slice(0, 120) });
    } catch (e) { return JSON.stringify({ ok: false, motivo: String(e) }); }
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
  const t = await cmd(bws, 1, "Target.createTarget", { url: HOME });
  const tid = t.result.targetId;
  await sleep(9000);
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

  // Sin el CUIT cargado la tienda es MINORISTA: otros precios, y el carrito no es el de la sucursal.
  const mayorista = await evaluar(pws, id++, `JSON.stringify({ ok: true, si: /MAYORISTA/.test(document.body.innerText) })`);
  if (!mayorista.si) {
    console.log("\n  No hay sesion MAYORISTA en este Chrome. Correr login-proveedor.js antes.");
    await salir(1);
  }

  const antes = await evaluar(pws, id++, LEER_CARRITO);
  if (!antes.ok) {
    console.log(`\n  No pude leer el carrito: ${antes.motivo}. Probablemente no hay sesion.`);
    await salir(1);
  }
  console.log(`\n=== CARRITO ACTUAL (${antes.items.length} productos) ===`);
  antes.items.forEach((i) => console.log(`   ${i.cod.padEnd(8)} x${String(i.cant).padEnd(4)} ${i.nombre.slice(0, 54)}`));
  if (!antes.items.length) console.log("   (vacio)");

  if (ACCION === "ver") { await salir(0); }

  // De a uno, releyendo cada vez: el indice ("orden") de los que quedan puede cambiar al borrar.
  if (ACCION === "vaciar") {
    if (!CONFIRMAR) { console.log("\n  Para vaciar de verdad: --confirmar (solo si Tati lo pidio)\n"); await salir(0); }
    let quedan = antes.items;
    for (let vuelta = 0; quedan.length && vuelta < 400; vuelta++) {
      await evaluar(pws, id++, `fetch('/carritoJson.php?action=delete&ind=' + encodeURIComponent(${JSON.stringify(String(quedan[0].orden))}), { credentials: 'include' }).then(function(r){ return JSON.stringify({ ok: r.ok }); })`);
      await sleep(300);
      quedan = (await evaluar(pws, id++, LEER_CARRITO)).items || [];
    }
    console.log(`\n  carrito vaciado: quedan ${quedan.length} productos\n`);
    await salir(quedan.length ? 1 : 0);
  }

  const items = JSON.parse(fs.readFileSync(ARCHIVO, "utf8"));
  console.log(`\n=== A CARGAR (${items.length}) ===`);
  items.forEach((i) => console.log(`   ${String(i.cod).padEnd(8)} x${String(i.cant).padEnd(4) } ${String(i.nombre || "").slice(0, 54)}`));

  if (!CONFIRMAR) {
    console.log("\n  MODO ESPEJO: no se cargo nada. Para cargar de verdad, agregar --confirmar\n");
    await salir(0);
  }
  if (antes.items.length && !IGUAL_CARGAR) {
    console.log(`\n  FRENO: el carrito ya tiene ${antes.items.length} productos.`);
    console.log("  Puede ser un pedido de la otra sucursal sin comprar todavia. Si se carga");
    console.log("  arriba, los dos pedidos quedan mezclados y no hay como separarlos despues.");
    console.log("  Preguntale a Tati. Si dice que se puede cargar igual: agregar --igual-cargar\n");
    await salir(2);
  }

  console.log("\n=== CARGANDO ===");
  const previo = {};
  antes.items.forEach((i) => (previo[i.cod] = i.cant));
  let ok = 0, fallo = 0;
  for (const it of items) {
    const r = await evaluar(pws, id++, agregar(it.cod, it.cant));
    await sleep(600);
    const ahora = await evaluar(pws, id++, LEER_CARRITO);
    const enCarro = (ahora.items || []).find((x) => x.cod === String(it.cod));
    const cant = enCarro ? enCarro.cant : 0;
    const subio = cant > (previo[String(it.cod)] || 0);
    if (subio) { ok++; console.log(`   OK     ${String(it.cod).padEnd(8)} quedo x${cant}  ${String(it.nombre || "").slice(0, 44)}`); }
    else { fallo++; console.log(`   FALLO  ${String(it.cod).padEnd(8)} no subio (respuesta: ${r.body || r.motivo || r.status})  ${String(it.nombre || "").slice(0, 34)}`); }
  }
  console.log(`\n  cargados ${ok} | fallaron ${fallo}`);
  console.log("  El carrito queda armado. La compra la confirma Tati.\n");
  await salir(0);
})();
