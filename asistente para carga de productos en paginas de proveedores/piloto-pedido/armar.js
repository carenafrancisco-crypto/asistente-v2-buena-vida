// El comando unico. De un pedido a un carrito cargado, sin nadie mirando.
//
//   node armar.js todos          arma los cuatro carritos
//   node armar.js cv-sj          arma uno solo
//   node armar.js todos --ensayo muestra lo que haria y no toca nada
//
// Los carritos estan en carritos.json. Agregar una distribuidora es agregar una entrada.
//
// Los pasos, en orden, y cuanto tarda cada uno se imprime al final:
//   1. preparar-pedido.py   la lista de lo que tiene que haber, sacada DEL PEDIDO
//   2. resolver-id-odoo.js  el id que quiere el carrito (con cache, la 2a vez es gratis)
//   3. reconciliar.js       deja el carrito igual a la lista
//   4. reconciliar.js       otra vez, tiene que dar CERO diferencias
//   5. abrir-carritos.js    deja los carritos abiertos para que Tati los mire
//
// NO APRIETA COMPRAR. Ese endpoint no esta escrito en ningun archivo del proyecto.

const { spawnSync } = require("child_process");
const fs = require("fs");
const path = require("path");

const AQUI = __dirname;
const CONF = JSON.parse(fs.readFileSync(path.join(AQUI, "carritos.json"), "utf8")).carritos;
const LISTAS = path.join(AQUI, "listas");
const CACHES = path.join(AQUI, "..", "datos");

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

  const lista = path.join(LISTAS, `${clave}.json`);
  const resuelta = path.join(LISTAS, `${clave}-ids.json`);
  const cache = path.join(CACHES, `ids_carrito_${c.proveedor}.json`);
  const tiempos = [];

  const p1 = correr(PY, ["preparar-pedido.py", c.pedido, lista], "1. leer el pedido");
  process.stdout.write(p1.salida);
  tiempos.push(p1);
  if (p1.codigo !== 0) return { clave, tiempos, error: "no pude leer el pedido" };

  const p2 = correr("node", ["resolver-id-odoo.js", String(c.puerto), c.url, lista, resuelta, cache],
    "2. buscar los id del carrito");
  process.stdout.write(p2.salida);
  tiempos.push(p2);
  if (p2.codigo !== 0) return { clave, tiempos, error: "no pude resolver los id" };

  if (ENSAYO) {
    const p3 = correr("node", ["reconciliar.js", String(c.puerto), c.url, resuelta], "3. ENSAYO, no toca nada");
    process.stdout.write(p3.salida);
    tiempos.push(p3);
    return { clave, tiempos };
  }

  if (fs.existsSync(marcaDe(clave))) {
    console.log(`\n  FRENO: este carrito ya se armo (${fs.readFileSync(marcaDe(clave), "utf8").trim()}).`);
    console.log("  Si ya se compro, el carrito esta vacio y volver a cargarlo seria un segundo pedido.");
    console.log(`  Para armarlo de nuevo a proposito, borrar: ${marcaDe(clave)}\n`);
    return { clave, tiempos, error: "ya estaba armado" };
  }

  const p3 = correr("node", ["reconciliar.js", String(c.puerto), c.url, resuelta, "--confirmar"], "3. cargar el carrito");
  process.stdout.write(p3.salida);
  tiempos.push(p3);

  const p4 = correr("node", ["reconciliar.js", String(c.puerto), c.url, resuelta], "4. chequear que quedo igual");
  const convergio = /DIFERENCIAS: 0/.test(p4.salida);
  process.stdout.write(p4.salida.split("\n").filter((l) => /DIFERENCIAS|TOTAL|CARRITO:|ninguna/.test(l)).join("\n") + "\n");
  tiempos.push(p4);

  if (convergio) {
    fs.writeFileSync(marcaDe(clave), new Date().toISOString(), "utf8");
    console.log("  El carrito dice exactamente lo que dice la lista.");
  } else {
    console.log("  OJO: quedaron diferencias. Mirar arriba antes de comprar.");
  }
  return { clave, tiempos, convergio };
}

(async () => {
  if (!fs.existsSync(LISTAS)) fs.mkdirSync(LISTAS);
  const PY = py();
  const claves = cual === "todos" ? Object.keys(CONF) : [cual];
  const t0 = Date.now();
  const hechos = [];
  for (const k of claves) {
    const r = armarUno(k, PY);
    if (r) hechos.push(r);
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
    const r = correr("node", ["abrir-carritos.js"], "abrir");
    process.stdout.write(r.salida);
  }
  console.log("\n  La compra la confirma Tati. Este programa no aprieta comprar.\n");
})();
