// Deja el carrito igual a una lista escrita de antemano. Se puede correr las veces que
// haga falta: la segunda corrida no tiene que cambiar nada.
//
//   node reconciliar.js <puerto> <urlBase> <deseado.json> [--confirmar]
//
// deseado.json: [{ "pid": "4470", "cant": 8, "nombre": "Semillas de Chia x 1kg" }, ...]
//   pid  = el id que usa el CARRITO (product.product), no el de la URL. Sale del resolver.
//   cant = lo que tiene que haber. Es lo que se quiere, no lo que se suma.
//   aceptado (opcional) = lo que el proveedor dejo poner de verdad cuando no pudo dar
//                         la cantidad pedida. Si esta, se compara contra esto.
//
// POR QUE EXISTE
// Cargar con add_qty suma: dos pasadas dejan el doble. El 2026-09-15, con el carrito de
// Pepino San Jorge, la lista de "faltantes" estaba armada comparando NOMBRES, y el
// proveedor le habia cambiado el nombre a 12 productos que ya estaban cargados: se
// cargaron de nuevo y quedaron al doble. Comparando por id eso no puede pasar.
//
// Y fijar la cantidad a ciegas tampoco alcanza: si se pide mas de lo que hay, Odoo deja
// la linea en CERO y se pierde lo que ya estaba (leccion L-011 y L-021). Por eso cuando
// el proveedor avisa "solo hay N", se fija en N y se anota que fue el proveedor el que
// mando, para que la proxima corrida no vuelva a pelear por lo mismo.
//
// SEGURIDAD
// - Solo toca /shop/cart/update_json y lee /shop/cart. No existe checkout en este archivo.
// - Sin --confirmar muestra el plan y no escribe nada.
// - Nunca borra una linea que no este en la lista: la reporta y la deja.

const http = require("http");
const fs = require("fs");

const PORT = Number(process.argv[2]);
const BASE = process.argv[3];
const ARCHIVO = process.argv[4];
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

// El id sale UNICAMENTE de data-product-id. La otra forma de sacarlo, del final de la URL
// del producto, devuelve el product.template, que es OTRO numero: medido el 2026-09-15,
// de 42 productos el id de la URL no servia en 22. Si una fila no tiene data-product-id,
// se informa y no se toca: adivinarlo es peor que no hacer nada.
const LEER_CARRITO = `(function(){
  try {
    var filas = [], sin_id = [];
    var inputs = document.querySelectorAll('input[name^="quantity"], input.js_quantity, .js_quantity');
    if (!inputs.length) return JSON.stringify({ ok: true, vacio: true, filas: [], sin_id: [] });
    inputs.forEach(function(qi){
      var row = qi.closest('tr, .o_cart_product, li');
      if (!row) return;
      var nm = row.querySelector('.td-product_name, h6, a[href*="/shop/"]');
      var nombre = String((nm && nm.textContent) || '').replace(/[^ -~]+/g, ' ').replace(/  +/g, ' ').trim();
      var pid = row.getAttribute('data-product-id') || qi.getAttribute('data-product-id') || '';
      // El precio de la linea. Sin esto el chequeo no ve el error que importa: el
      // 2026-09-14 el carrito de Consciencia Vegana llego a 8 millones y el lector lo dio
      // por bueno, porque leia nombres y cantidades y ningun precio.
      var precios = [];
      var pdiv = row.querySelector('[name="website_sale_cart_line_price"]');
      if (pdiv) {
        String(pdiv.textContent || '').replace(/[0-9][0-9.]*,[0-9][0-9]/g, function(t){
          var n = parseFloat(t.replace(/\\./g, '').replace(',', '.'));
          if (!isNaN(n)) precios.push(n);
          return t;
        });
      }
      // data-max es el stock que el proveedor dice que tiene. Sirve para saber ANTES de
      // pedir que no va a alcanzar, en vez de enterarse cuando la linea queda en cero.
      var max = qi.getAttribute('data-max');
      var reg = { pid: String(pid), cant: Number(qi.value) || 0, nombre: nombre.slice(0, 60),
        subtotal: precios.length ? precios[0] : null, unitario: precios.length > 1 ? precios[1] : null,
        hay_max: max != null ? Number(max) : null };
      if (pid) filas.push(reg); else sin_id.push(reg);
    });
    return JSON.stringify({ ok: true, filas: filas, sin_id: sin_id });
  } catch(e){ return JSON.stringify({ ok: false, motivo: String(e) }); }
})()`;

function pedir(pid, campo, cant) {
  return `(async function(){
    try {
      var r = await fetch('/shop/cart/update_json', {
        method:'POST', credentials:'include',
        headers:{'Content-Type':'application/json'},
        body: JSON.stringify({ jsonrpc:'2.0', method:'call', params:{ product_id: ${Number(pid)}, ${campo}: ${Number(cant)} } })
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

async function evaluar(pws, id, expr) {
  const r = await cmd(pws, id, "Runtime.evaluate", { expression: expr, returnByValue: true, awaitPromise: true });
  const v = r.result && r.result.result && r.result.result.value;
  return v ? JSON.parse(v) : { ok: false, motivo: "sin respuesta" };
}

// Odoo avisa en texto cuanto hay cuando no alcanza: "solo hay 4.0 unidades disponibles".
function cuantoHay(aviso) {
  const m = String(aviso || "").match(/solo hay +([0-9]+(?:[.,][0-9]+)?)/i);
  return m ? Math.floor(parseFloat(m[1].replace(",", "."))) : null;
}

// Si la lista todavia no existe, se escribe con lo que hay en el carrito y se sale. Ese es
// el punto de partida honesto cuando el carrito ya tiene trabajo hecho a mano: se parte de
// lo que esta, se le agrega lo que falta, y recien ahi se reconcilia.
const ARRANCAR = !fs.existsSync(ARCHIVO);

(async () => {
  const deseado = ARRANCAR ? [] : JSON.parse(fs.readFileSync(ARCHIVO, "utf8"));

  // Validar la lista ANTES de abrir el navegador. Una lista con el mismo id dos veces
  // no converge nunca: cada corrida lo deja como diga la ultima fila y la siguiente
  // vuelve a encontrar diferencia.
  const vistos = new Map(); const malas = [];
  for (const d of deseado) {
    // La lista puede venir del resolver (que lo llama product_id) o escrita a mano (pid).
    const pid = String(d.pid || d.product_id || "").trim();
    if (!pid) { malas.push(`sin pid: ${String(d.nombre || "?").slice(0, 50)}`); continue; }
    if (vistos.has(pid)) { malas.push(`pid ${pid} repetido: ${String(d.nombre || "").slice(0, 44)}`); continue; }
    vistos.set(pid, d);
  }
  if (malas.length) {
    console.log("\n  LA LISTA ESTA MAL, no se toca nada:");
    malas.forEach((m) => console.log("     " + m));
    process.exit(1);
  }

  const v = await get("/json/version");
  const bws = new WebSocket(v.webSocketDebuggerUrl);
  await new Promise((r) => (bws.onopen = r));
  const t = await cmd(bws, 1, "Target.createTarget", { url: `${BASE}/shop/cart` });
  const tid = t.result.targetId;
  await sleep(14000);
  const tabs = await get("/json");
  const pws = new WebSocket(tabs.find((x) => x.id === tid).webSocketDebuggerUrl);
  await new Promise((r) => (pws.onopen = r));
  let id = 10;

  async function salir(codigo) {
    try { pws.close(); } catch (e) {}
    try { await cmd(bws, 99999, "Target.closeTarget", { targetId: tid }); } catch (e) {}
    try { bws.close(); } catch (e) {}
    process.exit(codigo || 0);
  }

  async function leer() {
    await cmd(pws, id++, "Page.enable", {});
    await cmd(pws, id++, "Page.navigate", { url: `${BASE}/shop/cart` });
    await sleep(12000);
    return await evaluar(pws, id++, LEER_CARRITO);
  }

  const carro = await leer();
  if (!carro.ok) { console.log(`\n  No pude leer el carrito: ${carro.motivo}`); await salir(1); }
  const enCarro = new Map();
  (carro.filas || []).forEach((f) => enCarro.set(String(f.pid), f));

  // Mirar la plata, no solo los nombres. Un carrito puede tener todas las lineas que dice
  // la lista y estar mal igual: alcanza con que una linea sea una caja cargada como si
  // fueran unidades sueltas. Eso se ve en el precio y en ningun otro lado.
  const plata = (c) => {
    const f = (c.filas || []).filter((x) => x.subtotal != null);
    if (!f.length) return;
    const total = f.reduce((a, x) => a + x.subtotal, 0);
    console.log(`\n  TOTAL $ ${total.toLocaleString("es-AR", { maximumFractionDigits: 0 })}   (${f.length} lineas con precio)`);
    if (total > 1000000) console.log("  OJO: arriba de un millon. En Pepino puede ser real; en los demas casi seguro esta mal.");
    console.log("  Las 8 lineas mas caras, que es donde aparecen las cajas cargadas como unidades:");
    [...f].sort((a, b) => b.subtotal - a.subtotal).slice(0, 8).forEach((x) =>
      console.log(`     $ ${String(Math.round(x.subtotal)).padStart(9)}  x${String(x.cant).padEnd(4)} ${x.nombre.slice(0, 46)}`));
  };

  console.log(`\n=== CARRITO: ${(carro.filas || []).length} lineas con id ===`);
  plata(carro);

  if (ARRANCAR) {
    const lista = (carro.filas || []).map((f) => ({ pid: f.pid, cant: f.cant, nombre: f.nombre, de: "carrito" }));
    fs.writeFileSync(ARCHIVO, JSON.stringify(lista, null, 1), "utf8");
    console.log(`\n  Escrita la lista con lo que hay: ${ARCHIVO} (${lista.length} lineas).`);
    console.log("  Agregarle lo que falta y volver a correr.\n");
    await salir(0);
  }

  if ((carro.sin_id || []).length) {
    console.log(`  OJO: ${carro.sin_id.length} lineas sin id, no se pueden comparar:`);
    carro.sin_id.forEach((f) => console.log(`     x${String(f.cant).padEnd(4)} ${f.nombre}`));
  }

  // El plan. Se compara contra 'aceptado' si existe: esa es la cantidad que el proveedor
  // dejo poner de verdad, y volver a pedir la otra es pelear contra el stock para siempre.
  const plan = [];
  for (const d of deseado) {
    const pid = String(d.pid || d.product_id);
    const meta = d.aceptado != null ? Number(d.aceptado) : Number(d.cant);
    const hay = enCarro.has(pid) ? Number(enCarro.get(pid).cant) : 0;
    if (hay === meta) continue;
    plan.push({ pid, meta, hay, nombre: d.nombre || (enCarro.get(pid) || {}).nombre || "",
      pedido_original: Number(d.cant) });
  }

  const sobran = (carro.filas || []).filter((f) => !vistos.has(String(f.pid)));

  console.log(`\n=== DIFERENCIAS: ${plan.length} ===`);
  plan.forEach((p) => console.log(`   ${p.pid.padEnd(7)} hay ${String(p.hay).padStart(3)} -> tiene que haber ${String(p.meta).padStart(3)}   ${p.nombre.slice(0, 44)}`));
  if (!plan.length) console.log("   ninguna. El carrito ya dice lo mismo que la lista.");
  if (sobran.length) {
    console.log(`\n  EN EL CARRITO PERO NO EN LA LISTA (${sobran.length}), no se tocan:`);
    sobran.forEach((f) => console.log(`     ${String(f.pid).padEnd(7)} x${String(f.cant).padEnd(4)} ${f.nombre.slice(0, 48)}`));
  }

  if (!plan.length) { console.log("\n  Nada que hacer.\n"); await salir(0); }
  if (!CONFIRMAR) { console.log("\n  MODO ESPEJO: no se toco nada. Para hacerlo de verdad, --confirmar\n"); await salir(0); }

  console.log("\n=== APLICANDO ===");
  const forzados = [], fallaron = [];
  let ok = 0;
  for (const p of plan) {
    // Si la linea no existe todavia, sumar desde cero es lo mismo que fijar, y es el
    // camino que Odoo siempre acepta. Si ya existe, se fija: sumar la dejaria al doble.
    const campo = p.hay === 0 ? "add_qty" : "set_qty";
    let r = await evaluar(pws, id++, pedir(p.pid, campo, p.meta));
    await sleep(700);

    // No hay tanto. Se lleva lo que hay, como haria un empleado, y se anota.
    const hay = cuantoHay(r.aviso);
    if (hay != null && Number(r.quantity) !== p.meta && hay >= 1 && hay < p.meta) {
      r = await evaluar(pws, id++, pedir(p.pid, "set_qty", hay));
      await sleep(700);
    }

    const quedo = Number(r.quantity) || 0;
    if (r.ok && quedo === p.meta) {
      ok++;
      console.log(`   OK      ${p.pid.padEnd(7)} quedo x${quedo}  ${p.nombre.slice(0, 42)}`);
    } else if (r.ok && (r.aviso || quedo > 0)) {
      // El proveedor contesto y mando otra cantidad: no le alcanza el stock (puede ser
      // cero), o impone un minimo de compra. En los dos casos la cantidad la decide el,
      // asi que se anota y no se vuelve a pelear: si no, cada corrida lo reintenta y la
      // lista nunca termina de dar igual al carrito, que es el chequeo que avisa si algo
      // quedo mal. Esto NO se guarda como que el producto no existe: el mes que viene
      // puede volver a haber (C-015).
      forzados.push({ ...p, quedo, aviso: String(r.aviso).slice(0, 110) });
      const etiqueta = quedo > 0 ? "FORZADO" : "NO HAY ";
      console.log(`   ${etiqueta} ${p.pid.padEnd(7)} pedi ${p.meta}, quedo x${quedo}  ${p.nombre.slice(0, 34)}`);
      console.log(`                   ${String(r.aviso).slice(0, 78)}`);
    } else {
      fallaron.push({ ...p, quedo, aviso: String(r.aviso || r.motivo || "sin respuesta").slice(0, 110) });
      console.log(`   FALLO   ${p.pid.padEnd(7)} quedo x${quedo} (queria ${p.meta})  ${String(r.aviso || r.motivo || "").slice(0, 46)}`);
    }
  }

  console.log(`\n  iguales al pedido ${ok} | los mando el proveedor ${forzados.length} | fallaron ${fallaron.length}`);

  // Se escribe la lista de vuelta con lo que el proveedor dejo poner, para que la proxima
  // corrida no vuelva a pedir algo que ya se sabe que no se puede.
  if (forzados.length) {
    const porPid = new Map(forzados.map((f) => [f.pid, f]));
    const nueva = deseado.map((d) => {
      const f = porPid.get(String(d.pid || d.product_id));
      return f ? { ...d, aceptado: f.quedo, forzado_por_proveedor: f.aviso } : d;
    });
    fs.writeFileSync(ARCHIVO, JSON.stringify(nueva, null, 1), "utf8");
    const menos = forzados.filter((f) => f.quedo > 0);
    const nada = forzados.filter((f) => !f.quedo);
    if (menos.length) {
      console.log("\n  ENTRARON DE A MENOS (va al informe de Tati, le cambia lo que recibe):");
      menos.forEach((f) => console.log(`     pedi ${f.meta}, entraron ${f.quedo}   ${f.nombre.slice(0, 44)}`));
    }
    if (nada.length) {
      console.log("\n  NO HAY NADA (va al informe de Tati, hay que conseguirlo en otro lado):");
      nada.forEach((f) => console.log(`     pedi ${f.meta}, no entro nada   ${f.nombre.slice(0, 44)}`));
    }
    console.log(`  Anotado en ${ARCHIVO} como 'aceptado'.`);
  }
  if (fallaron.length) {
    console.log("\n  NO ENTRARON:");
    fallaron.forEach((f) => console.log(`     ${f.pid.padEnd(7)} ${f.nombre.slice(0, 40)}  ${f.aviso}`));
  }

  // Como quedo de verdad, releyendo. La respuesta del POST dice que hizo cada pedido;
  // esto dice como quedo el carrito entero.
  const fin = await leer();
  if (fin.ok) {
    console.log(`\n=== COMO QUEDO: ${(fin.filas || []).length} lineas ===`);
    plata(fin);
  }
  console.log("\n  La compra la confirma Tati.\n");
  await salir(0);
})();
