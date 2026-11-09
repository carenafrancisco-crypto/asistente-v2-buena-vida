// El comando unico. De un pedido a un carrito cargado, sin nadie mirando.
//
//   node armar.js todos          arma los cuatro carritos
//   node armar.js cv-sj          arma uno solo
//   node armar.js todos --ensayo muestra lo que haria y no toca nada
//
// Los carritos estan en carritos.json. Agregar una distribuidora es agregar una entrada.
//
// TODOS los carritos arrancan igual (prepararPedido): buscan solos el Excel mas nuevo de esa
// sucursal en el escritorio, frenan si es viejo, ya se cargo o es de otra sucursal, lo suben al
// asistente y sacan de ahi la lista de lo que tiene que haber.
//
// Despues, los Odoo (Pepino, Consciencia):
//   resolver-id-odoo.js  el id que quiere el carrito (con cache, la 2a vez es gratis)
//   reconciliar.js       sin tocar: si el carrito tiene cosas que no estan en el pedido, frena
//   reconciliar.js       deja el carrito igual a la lista
//   reconciliar.js       otra vez, tiene que dar CERO diferencias
// Y Almacen, Zucchi, Bensor y CV Natural usan su propio cargador (carrito-almacen.js o
// carrito-woo.js). Esos cargadores SUMAN, por eso solo cargan sobre un carrito vacio.
//
// Al final abrir-carritos.js los deja abiertos para que Tati los mire, y cuanto tardo cada
// paso se imprime.
//
// NO APRIETA COMPRAR. Ese endpoint no esta escrito en ningun archivo del proyecto.

const { spawnSync } = require("child_process");
const fs = require("fs");
const path = require("path");

const AQUI = __dirname;
const CONF = JSON.parse(fs.readFileSync(path.join(AQUI, "carritos.json"), "utf8")).carritos;
const LISTAS = path.join(AQUI, "listas");
const CACHES = path.join(AQUI, "..", "datos");

const ESCRITORIO = path.join(process.env.USERPROFILE || "C:\\Users\\Usuario", "Desktop");
const BACKEND = process.env.BV_BACKEND || "http://127.0.0.1:8765";
// Un pedido mas viejo que esto casi seguro ya se compro. No se carga sin que alguien mire.
const DIAS_MAXIMO = 7;

const cual = process.argv[2] || "todos";
const ENSAYO = process.argv.includes("--ensayo");

function correr(cmd, args, etiqueta) {
  const t0 = Date.now();
  const r = spawnSync(cmd, args, { cwd: AQUI, encoding: "utf8", shell: false });
  const seg = (Date.now() - t0) / 1000;
  const salida = (r.stdout || "") + (r.stderr || "");
  return { seg, salida, codigo: r.status, etiqueta };
}

function py() {
  // En Windows el ejecutable a veces es 'python' y a veces 'py'.
  const prueba = spawnSync("python", ["--version"], { encoding: "utf8" });
  return prueba.status === 0 ? "python" : "py";
}

// Marca de que este carrito ya se termino. Despues de comprar, Odoo deja el carrito
// vacio, y volver a correr esto lo cargaria entero otra vez: seria un segundo pedido.
function marcaDe(clave) { return path.join(LISTAS, `${clave}.hecho`); }

function armarUno(clave, PY) {
  const c = CONF[clave];
  if (!c) { console.log(`  No conozco el carrito "${clave}". Los que hay: ${Object.keys(CONF).join(", ")}`); return null; }
  console.log(`\n${"=".repeat(64)}\n  ${c.nombre}\n${"=".repeat(64)}`);
  if (c.tipo === "almacen" || c.tipo === "woo") return armarOtro(clave, c, PY);

  const tiempos = [];
  const prep = prepararPedido(clave, c, PY, tiempos);
  if (prep.error) return { clave, tiempos, error: prep.error };
  const { ex, lista } = prep;
  if (!JSON.parse(fs.readFileSync(lista, "utf8")).length) return { clave, tiempos, error: "ningun producto se puede cargar solo" };
  const resuelta = path.join(LISTAS, `${clave}-ids.json`);
  const cache = path.join(CACHES, `ids_carrito_${c.proveedor}.json`);

  const p2 = correr("node", ["resolver-id-odoo.js", String(c.puerto), c.url, lista, resuelta, cache],
    "2. buscar los id del carrito");
  process.stdout.write(p2.salida);
  tiempos.push(p2);
  if (p2.codigo !== 0) return { clave, tiempos, error: "no pude resolver los id" };

  // Sin tocar nada: si hay lineas que no estan en este pedido, puede ser otro pedido sin comprar.
  const mira = correr("node", ["reconciliar.js", String(c.puerto), c.url, resuelta], ENSAYO ? "3. ENSAYO, no toca nada" : "3. mirar el carrito");
  tiempos.push(mira);
  if (ENSAYO) {
    process.stdout.write(mira.salida);
    return { clave, tiempos };
  }
  if (mira.codigo !== 0) {
    process.stdout.write(mira.salida);
    return { clave, tiempos, error: "no pude leer el carrito (sesion vencida?)" };
  }
  if (/EN EL CARRITO PERO NO EN LA LISTA/.test(mira.salida)) {
    process.stdout.write(mira.salida);
    console.log("\n  FRENO: el carrito tiene cosas que no estan en este pedido. Puede ser otro pedido sin comprar.");
    console.log("  No toque nada. Hay que preguntarle a Tati si lo compro o si se borra.");
    return { clave, tiempos, error: "el carrito ya tenia cosas: preguntarle a Tati" };
  }
  // Cuenta compartida: aunque todas las lineas esten en este pedido, pueden ser de la otra
  // sucursal. Fijar cantidades pisaria su pedido, asi que solo se arma sobre un carrito vacio.
  const lineasAntes = Number((mira.salida.match(/=== CARRITO: (\d+) lineas/) || [])[1] || 0);
  if (c.cuenta_compartida && lineasAntes > 0) {
    console.log(`\n  FRENO: ${c.nombre.split(" - ")[0]} usa una sola cuenta para las dos sucursales y el carrito tiene ${lineasAntes} productos.`);
    console.log("  Puede ser el pedido de la otra sucursal. No toque nada: que Tati lo compre o lo borre.");
    return { clave, tiempos, error: "el carrito ya tenia cosas: preguntarle a Tati" };
  }

  const p3 = correr("node", ["reconciliar.js", String(c.puerto), c.url, resuelta, "--confirmar"], "3. cargar el carrito");
  process.stdout.write(p3.salida);
  tiempos.push(p3);

  const p4 = correr("node", ["reconciliar.js", String(c.puerto), c.url, resuelta], "4. chequear que quedo igual");
  const convergio = /DIFERENCIAS: 0/.test(p4.salida);
  process.stdout.write(p4.salida.split("\n").filter((l) => /DIFERENCIAS|TOTAL|CARRITO:|ninguna/.test(l)).join("\n") + "\n");
  tiempos.push(p4);

  if (convergio) {
    fs.writeFileSync(marcaDe(clave), ex.ruta, "utf8");
    console.log("  El carrito dice exactamente lo que dice la lista.");
  } else {
    console.log("  OJO: quedaron diferencias. Mirar arriba antes de comprar.");
  }
  // cargo: para que "todos" no arme despues la otra sucursal de una cuenta compartida.
  return { clave, tiempos, convergio, cargo: true };
}

// El Excel mas nuevo de este proveedor en las carpetas de la sucursal del escritorio.
// La fecha sale del nombre de la carpeta ("Pedido semanal - Semana 4 - 2026-10-24 10.30").
function buscarExcel(c) {
  let mejor = null;
  for (const tipo of ["PEDIDOS GENERADOS", "PEDIDOS EXTRAORDINARIOS"]) {
    const raiz = path.join(ESCRITORIO, `${tipo} ${c.sucursal}`);
    if (!fs.existsSync(raiz)) continue;
    for (const sub of fs.readdirSync(raiz)) {
      const m = sub.match(/(\d{4})-(\d{2})-(\d{2}) (\d{2})\.(\d{2})$/);
      const ruta = path.join(raiz, sub, c.excel);
      if (!m || !fs.existsSync(ruta)) continue;
      const fecha = new Date(+m[1], +m[2] - 1, +m[3], +m[4], +m[5]);
      if (!mejor || fecha > mejor.fecha) mejor = { ruta, fecha, carpeta: `${tipo} ${c.sucursal}\\${sub}` };
    }
  }
  return mejor;
}

// El arranque de TODOS los carritos: del Excel del escritorio a la lista de lo que tiene que haber.
function prepararPedido(clave, c, PY, tiempos) {
  const ex = buscarExcel(c);
  if (!ex) {
    console.log(`  No hay ningun "${c.excel}" en las carpetas de ${c.sucursal} del escritorio. Nada que armar.`);
    return { error: "no hay pedido para esta sucursal" };
  }
  const dias = (Date.now() - ex.fecha) / 86400000;
  console.log(`  pedido: ${ex.carpeta}  (de hace ${dias.toFixed(0)} dias)`);
  if (dias > DIAS_MAXIMO) {
    console.log(`  FRENO: tiene mas de ${DIAS_MAXIMO} dias, casi seguro ya se compro. No lo cargo solo.`);
    return { error: "el pedido es viejo" };
  }
  if (!ENSAYO && fs.existsSync(marcaDe(clave)) && fs.readFileSync(marcaDe(clave), "utf8").trim() === ex.ruta) {
    console.log("\n  FRENO: este pedido ya se cargo en el carrito. Volver a cargarlo seria un segundo pedido.");
    console.log(`  Para armarlo de nuevo a proposito, borrar: ${marcaDe(clave)}\n`);
    return { error: "ya estaba armado" };
  }

  // La primera fila dice para que sucursal es. Si no coincide con la carpeta, no se elige.
  const fila = spawnSync(PY, ["-I", "-c",
    "import sys,openpyxl;ws=openpyxl.load_workbook(sys.argv[1],read_only=True).active;print(next(ws.iter_rows(values_only=True))[0])",
    ex.ruta], { encoding: "utf8" });
  if (!String(fila.stdout || "").toUpperCase().includes(c.sucursal)) {
    console.log(`  FRENO: el Excel dice "${String(fila.stdout || fila.stderr).trim()}" y esta en la carpeta de ${c.sucursal}.`);
    return { error: "el Excel es de otra sucursal" };
  }

  // Se sube con la sucursal en el nombre, asi preparar-pedido.py encuentra ESTE y no el de la otra.
  const nombre = c.excel.replace(/\.xlsx$/i, ` (${c.sucursal}).xlsx`);
  const p0 = correr("curl", ["-s", "-m", "180", "--data-binary", `@${ex.ruta}`,
    "-H", "Content-Type: application/octet-stream",
    `${BACKEND}/api/parse-xlsx?filename=${encodeURIComponent(nombre)}`], "0. subir el pedido al asistente");
  tiempos.push(p0);
  if (p0.codigo !== 0 || !/"ok":\s*true/.test(p0.salida)) {
    console.log(`  No pude subir el pedido al asistente. Esta prendido? (${BACKEND})`);
    console.log("  " + p0.salida.slice(0, 200));
    return { error: "no pude subir el pedido" };
  }

  const lista = path.join(LISTAS, `${clave}.json`);
  const p1 = correr(PY, ["preparar-pedido.py", c.pedido, lista], "1. leer el pedido");
  process.stdout.write(p1.salida);
  tiempos.push(p1);
  if (p1.codigo !== 0) return { error: "no pude leer el pedido" };
  return { ex, lista };
}

// Almacen, Zucchi, Bensor y CV Natural: los carga su propio cargador.
function armarOtro(clave, c, PY) {
  const tiempos = [];
  const prep = prepararPedido(clave, c, PY, tiempos);
  if (prep.error) return { clave, tiempos, error: prep.error };
  const { ex, lista } = prep;

  // Cada cargador quiere el id con otro nombre: Almacen el codigo, WooCommerce el numero.
  const carga = path.join(LISTAS, `${clave}-carga.json`);
  const items = JSON.parse(fs.readFileSync(lista, "utf8")).map((x) => c.tipo === "almacen"
    ? { cod: String(x.product_id), cant: x.cant, nombre: x.nombre }
    : { id: Number(x.product_id), cant: x.cant, nombre: x.nombre });
  fs.writeFileSync(carga, JSON.stringify(items, null, 1), "utf8");
  if (!items.length) return { clave, tiempos, error: "ningun producto se puede cargar solo" };

  const args = c.tipo === "almacen"
    ? ["carrito-almacen.js", String(c.puerto), "cargar", carga]
    : ["carrito-woo.js", String(c.puerto), c.url, "cargar", carga];
  if (!ENSAYO) args.push("--confirmar");
  const p2 = correr("node", args, ENSAYO ? "2. ENSAYO, no toca nada" : "2. cargar el carrito");
  process.stdout.write(p2.salida);
  tiempos.push(p2);
  if (ENSAYO) return { clave, tiempos };
  if (p2.codigo === 2) return { clave, tiempos, error: "el carrito ya tenia cosas: preguntarle a Tati" };
  if (p2.codigo !== 0) return { clave, tiempos, error: "no pude entrar al carrito (sesion vencida?)" };

  const fallaron = Number((p2.salida.match(/fallaron (\d+)/) || [])[1]);
  const quedo = Number((p2.salida.match(/quedo con (\d+) productos/) || [])[1]);
  const convergio = fallaron === 0 && (c.tipo === "almacen" || quedo === items.length);
  fs.writeFileSync(marcaDe(clave), ex.ruta, "utf8");
  if (convergio) console.log("  Entraron todos los productos de la lista.");
  else console.log("  OJO: no entro todo lo de la lista. Mirar arriba antes de comprar.");
  if (c.cuenta_compartida) {
    console.log(`\n  ESTE CARRITO ES DE ${c.sucursal}. ${c.nombre.split(" - ")[0]} usa una sola cuenta para las dos`);
    console.log("  sucursales: compralo antes de armar el de la otra, porque se mezclarian.");
    console.log(`  Al finalizar la compra, escribi "${c.sucursal}" en observaciones.`);
  }
  return { clave, tiempos, convergio, cargo: true };
}

(async () => {
  if (!fs.existsSync(LISTAS)) fs.mkdirSync(LISTAS);
  const PY = py();
  const claves = cual === "todos" ? Object.keys(CONF) : [cual];
  const t0 = Date.now();
  const hechos = [];
  const compartidasCargadas = new Set();
  for (const k of claves) {
    const c = CONF[k];
    if (c && c.cuenta_compartida && compartidasCargadas.has(c.url)) {
      console.log(`\n  SALTEO ${c.nombre}: comparte cuenta con la otra sucursal, que ya se cargo en esta corrida.`);
      console.log("  Se arma despues de que Tati compre el otro.");
      continue;
    }
    const r = armarUno(k, PY);
    if (r) hechos.push(r);
    if (r && r.cargo && c.cuenta_compartida) compartidasCargadas.add(c.url);
  }

  console.log(`\n${"=".repeat(64)}\n  CUANTO TARDO CADA COSA\n${"=".repeat(64)}`);
  for (const h of hechos) {
    const total = h.tiempos.reduce((a, t) => a + t.seg, 0);
    console.log(`\n  ${CONF[h.clave].nombre}  ->  ${total.toFixed(0)} segundos${h.error ? "   (" + h.error + ")" : ""}`);
    h.tiempos.forEach((t) => console.log(`       ${t.seg.toFixed(0).padStart(5)}s  ${t.etiqueta}`));
  }
  const total = (Date.now() - t0) / 1000;
  console.log(`\n  TOTAL: ${Math.floor(total / 60)} minutos ${Math.round(total % 60)} segundos`);
  console.log(`  Tati, a mano, tarda 2 horas. ${total < 7200 ? "Esto tardo menos." : "Esto tardo MAS: no sirve."}`);

  if (!ENSAYO) {
    console.log("\n  Abriendo los carritos para que los mires...");
    // Antes se llamaba sin puerto ni direccion y no abria nada.
    const porPuerto = {};
    for (const h of hechos) {
      const c = CONF[h.clave];
      if (h.error && !h.cargo) continue;
      const pagina = c.tipo === "woo" ? "/carrito/" : c.tipo === "almacen" ? "/index.php" : "/shop/cart";
      (porPuerto[c.puerto] = porPuerto[c.puerto] || []).push(c.url.replace(/\/$/, "") + pagina);
    }
    for (const [puerto, urls] of Object.entries(porPuerto)) {
      const r = correr("node", ["abrir-carritos.js", puerto, ...urls], "abrir");
      process.stdout.write(r.salida);
    }
    // El recuadro con lo que se cargo, lo que no y por que, en la misma pagina del carrito.
    for (const h of hechos) {
      if (h.error && !h.cargo) continue;
      const r = correr("node", ["resumen-carrito.js", h.clave], "resumen");
      process.stdout.write(r.salida);
    }
  }
  console.log("\n  La compra la confirma Tati. Este programa no aprieta comprar.\n");
})();
