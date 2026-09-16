// Resuelve el ID que necesita el carrito de Odoo (product.product) a partir del ID que
// aparece en la URL del producto (product.template). NO son el mismo numero: a veces
// coinciden por casualidad y a veces no, y mandar el de la URL carga OTRO producto.
//
//   node resolver-id-odoo.js <puerto> <urlBase> <items.json> <salida.json>
//
// Abre la ficha de cada producto y lee input[name="product_id"], que es lo que manda el
// formulario de agregar al carrito. Ademas devuelve el nombre real de la ficha, para poder
// comparar contra el nombre guardado en la equivalencia y detectar equivalencias podridas.
//
// NO toca el carrito. Solo lee fichas.

const http = require("http");
const fs = require("fs");

const PORT = Number(process.argv[2]);
const BASE = process.argv[3];
const ENTRADA = process.argv[4];
const SALIDA = process.argv[5] || "resueltos.json";
// Archivo donde se recuerda que product_id le corresponde a cada producto. Resolver uno
// tarda un segundo y medio: 240 productos por carrito, cuatro carritos, son 24 minutos de
// espera pura, y la respuesta es la misma todas las semanas. Con la cache la segunda
// corrida no espera nada.
const CACHE = process.argv[6] || "";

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

// La ficha se busca por la URL guardada en la equivalencia, no por el id.
// En Consciencia Vegana el id guardado NO es el numero que va en la URL: armar
// '/shop/<id>' daba 404 en 127 de 296 productos. La URL guardada si es real, aunque
// viene con basura de la navegacion (?page=12, ?search=..., #attribute_values=103).
function ruta_ficha(tid, url) {
  const limpia = String(url || "").split("#")[0].split("?")[0].trim();
  const m = limpia.match(/\/shop\/[^/]+$/);
  return m ? m[0] : "/shop/" + Number(tid);
}

function ficha(tid, url) {
  return `(async function(){
    try {
      var r = await fetch(${JSON.stringify(ruta_ficha(tid, url))}, { credentials:'include', redirect:'follow' });
      var t = await r.text();
      if (t.indexOf('403') >= 0 && t.length < 4000) return JSON.stringify({ prohibido: true });
      var doc = new DOMParser().parseFromString(t, 'text/html');
      var pid = doc.querySelector('input[name="product_id"]');
      var tpl = doc.querySelector('input[name="product_template_id"]');
      var h1 = doc.querySelector('h1');
      var variantes = doc.querySelectorAll('input[name^="ptal-"], select[name^="ptal-"]').length;
      return JSON.stringify({
        product_id: pid ? pid.value : null,
        template_id: tpl ? tpl.value : null,
        nombre: h1 ? h1.textContent.replace(/[\\r\\n\\t]+/g,' ').trim().slice(0,70) : null,
        tiene_variantes: variantes > 0,
        url: r.url
      });
    } catch(e){ return JSON.stringify({ error: String(e) }); }
  })()`;
}

// Los acentos se sacan ANTES de tirar los simbolos: si no, "Pará" queda en "par" y deja
// de parecerse a "Para". El proveedor escribe el mismo producto con y sin acento.
const norm = (s) => String(s || "")
  .normalize("NFD").replace(/[̀-ͯ]/g, "")
  .toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
// Comparar solo los primeros N caracteres no alcanza. Los tres aceites Ebenezer
// (2LT / 1LT / 500ML) comparten los primeros 34 caracteres: con una ventana corta
// se confunden entre si, que es justo donde esta la diferencia de precio.
// Se exige el nombre completo, o que uno contenga al otro (los nombres guardados
// vienen truncados a 44 caracteres de pantallas viejas, leccion L-005).
// El tamaño escrito en el nombre ("x200g", "x 1kg", "x320g"), normalizado para poder
// compararlo. Devuelve "" si el nombre no dice tamaño.
function tamanoDe(nombre) {
  const m = norm(nombre).match(/(\d+(?:[.,]\d+)?)\s*(kg|kgs|g|gr|grs|ml|cc|lt|lts|l)\b/);
  if (!m) return "";
  let valor = parseFloat(m[1].replace(",", "."));
  let u = m[2];
  if (u === "g" || u === "gr" || u === "grs") { valor /= 1000; u = "kg"; }
  if (u === "ml" || u === "cc") { valor /= 1000; u = "l"; }
  if (u === "kgs") u = "kg";
  if (u === "lt" || u === "lts") u = "l";
  return `${valor}${u}`;
}

// LIMITE CONOCIDO: "Harina de arroz" y "Harina de arroz integral" pasan como iguales.
// No se arregla con una regla de texto (leccion L-002: se probo y rompio 76 casos para
// arreglar 9). Aca no hace daño porque la ficha se abre por la URL guardada en la
// equivalencia: el producto es el correcto por construccion, esto solo detecta que la
// equivalencia apunte a cualquier cosa. Si la equivalencia ya estaba mal, se arregla ahi.
//
// Compara identidad ignorando los tamaños y las palabras de relleno que el proveedor
// agrega o saca ("Postre", "x 1u"). El tamaño se compara aparte, en tamanoDe().
function parecidoSinTamano(a, b) {
  const limpiar = (s) => new Set(
    norm(s).split(" ").filter((w) => w.length > 2 && !/^\d/.test(w) && !/^(x\d|postre|unidad|unidades|caja|pack)$/.test(w))
  );
  const A = limpiar(a), B = limpiar(b);
  if (!A.size || !B.size) return false;
  let comunes = 0;
  for (const w of A) if (B.has(w)) comunes++;
  // alcanza con que compartan la mayoria de las palabras del mas corto
  return comunes >= Math.ceil(Math.min(A.size, B.size) * 0.6);
}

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
  const items = JSON.parse(fs.readFileSync(ENTRADA, "utf8"));
  const v = await get("/json/version");
  const bws = new WebSocket(v.webSocketDebuggerUrl);
  await new Promise((r) => (bws.onopen = r));
  const t = await cmd(bws, 1, "Target.createTarget", { url: `${BASE}/shop` });
  const tid = t.result.targetId;
  await sleep(9000);
  const tabs = await get("/json");
  const pws = new WebSocket(tabs.find((x) => x.id === tid).webSocketDebuggerUrl);
  await new Promise((r) => (pws.onopen = r));

  // La cache guarda tambien el nombre que tenia el producto cuando se resolvio. Si el
  // nombre cambio, el id puede haber dejado de corresponder: se vuelve a resolver ese solo.
  // Sin ese chequeo una cache vieja carga OTRO producto sin avisar.
  let cache = {};
  if (CACHE && fs.existsSync(CACHE)) {
    try { cache = JSON.parse(fs.readFileSync(CACHE, "utf8")); } catch (e) { cache = {}; }
  }

  const listos = [], problemas = [];
  let id = 10, distintos = 0, deCache = 0;
  for (const it of items) {
    const guardado = cache[String(it.product_id)];
    if (guardado && guardado.nombre === it.nombre) {
      deCache++;
      if (String(guardado.product_id) !== String(it.product_id)) distintos++;
      listos.push({ product_id: guardado.product_id, cant: it.cant, nombre: it.nombre, bv: it.bv,
        url: it.url, template_id: it.product_id, cambio_id: String(guardado.product_id) !== String(it.product_id),
        tiene_variantes: guardado.tiene_variantes, de_cache: true });
      continue;
    }
    const r = await cmd(pws, id++, "Runtime.evaluate", { expression: ficha(it.product_id, it.url), returnByValue: true, awaitPromise: true });
    const val = r.result && r.result.result && r.result.result.value;
    const o = val ? JSON.parse(val) : { error: "sin respuesta" };
    await sleep(350);

    if (o.prohibido) { problemas.push({ ...it, motivo: "la ficha da 403: el producto no esta disponible para esta cuenta" }); continue; }
    if (!o.product_id) { problemas.push({ ...it, motivo: "no encontre el product_id en la ficha: " + (o.error || o.nombre || "?") }); continue; }

    const cambio = String(o.product_id) !== String(it.product_id);
    if (cambio) distintos++;
    // La ficha se abrio por la URL guardada en la equivalencia, asi que el producto es el
    // correcto por construccion. El chequeo de nombre es una red de seguridad, no la fuente
    // de verdad: si es demasiado estricto, rebota productos buenos.
    //
    // El 2026-09-14 rebotaron 52 asi, casi todos por un cambio de nombre del proveedor:
    //   "CHEESECAKE KETO x200g - Vento"  ->  "Postre CHEESECAKE KETO x200g - Vento"
    //   "Yogur de coco NEUTRO - QU S.A." ->  "Yogur de coco NEUTRO - Coco Iogo"  (cambio de marca)
    //   "Semillas de Chia x 1kg x 1u"    ->  "Semillas de Chia x 1kg"
    // Son el mismo producto. Pero uno SI era otro: "Espinaca x1kg" paso a ser "x400g".
    // Por eso ahora se separan las dos cosas: si cambio el TAMAÑO se avisa y va a revision;
    // si solo cambio como lo escriben, se acepta y se anota el nombre nuevo.
    const tamGuardado = tamanoDe(it.nombre);
    const tamFicha = tamanoDe(o.nombre);
    if (tamGuardado && tamFicha && tamGuardado !== tamFicha) {
      problemas.push({ ...it, product_id_real: o.product_id, nombre_real: o.nombre,
        motivo: `cambio el TAMAÑO: estaba guardado como ${tamGuardado} y la ficha dice ${tamFicha}` });
      continue;
    }
    if (!parecidoSinTamano(o.nombre, it.nombre)) {
      problemas.push({ ...it, product_id_real: o.product_id, nombre_real: o.nombre,
        motivo: "el nombre de la ficha no coincide con el guardado en la equivalencia" });
      continue;
    }
    // bv y url se arrastran: sin el nombre de Buena Vida no se puede cruzar lo cargado
    // contra el pedido, y el 2026-09-14 el chequeo de cantidades dio 0 errores cuando
    // en realidad habia 17 (entre ellas 150 bolsas de 25kg de harina de almendras).
    listos.push({ product_id: o.product_id, cant: it.cant, nombre: o.nombre, bv: it.bv, url: it.url,
      template_id: it.product_id, cambio_id: cambio, tiene_variantes: o.tiene_variantes });
    cache[String(it.product_id)] = { product_id: o.product_id, nombre: it.nombre,
      tiene_variantes: o.tiene_variantes, visto: new Date().toISOString().slice(0, 10) };
  }

  fs.writeFileSync(SALIDA, JSON.stringify(listos, null, 1), "utf8");
  fs.writeFileSync(SALIDA.replace(/\.json$/, "_problemas.json"), JSON.stringify(problemas, null, 1), "utf8");
  if (CACHE) fs.writeFileSync(CACHE, JSON.stringify(cache, null, 1), "utf8");
  console.log(`\n  resueltos      : ${listos.length}   (${deCache} ya estaban sabidos, ${listos.length - deCache} preguntados)`);
  console.log(`  el ID cambiaba : ${distintos}   <- estos se hubieran cargado mal`);
  console.log(`  con problemas  : ${problemas.length}`);
  if (distintos) {
    console.log("\n  ejemplos donde el ID de la URL NO servia:");
    listos.filter((x) => x.cambio_id).slice(0, 8).forEach((x) =>
      console.log(`     url dice ${String(x.template_id).padEnd(6)} -> carrito quiere ${String(x.product_id).padEnd(6)}  ${x.nombre.slice(0, 44)}`));
  }
  if (problemas.length) {
    console.log("\n  problemas:");
    problemas.slice(0, 10).forEach((x) => console.log(`     ${String(x.product_id).padEnd(6)} ${String(x.nombre).slice(0, 38).padEnd(40)} ${x.motivo.slice(0, 46)}`));
  }
  pws.close();
  await cmd(bws, 999, "Target.closeTarget", { targetId: tid });
  bws.close();
  process.exit(0);
})();
