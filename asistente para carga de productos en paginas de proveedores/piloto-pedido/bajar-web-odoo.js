// Baja la lista completa de productos de una tienda Odoo, la parte publica, sin entrar a la cuenta.
//
//   node bajar-web-odoo.js <urlBase> <salida.json>
//   node bajar-web-odoo.js https://distribuidoraqtv.com.ar listas/qtv-web.json
//
// Es el web.json que usan candidatos-proveedor.py y aprender-proveedor.py. Solo lee: no toca
// ningun carrito ni guarda nada en datos/. El id es el de la URL (product.template): el del
// carrito lo saca despues resolver-id-odoo.js.
//
// Si una pagina falla no se guarda nada: una lista a medias haria creer que el proveedor no
// vende lo que falta (asi quedo el catalogo de QTV, con 233 productos).

const fs = require("fs");

const BASE = String(process.argv[2] || "").replace(/\/$/, "");
const SALIDA = process.argv[3];
if (!BASE || !SALIDA) { console.log("  Uso: node bajar-web-odoo.js <urlBase> <salida.json>"); process.exit(2); }

const PAUSA_MS = 700;
const MAX_PAGINAS = 1000;
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function sinEntidades(s) {
  return String(s || "")
    .replace(/&#(\d+);/g, (_, n) => String.fromCharCode(Number(n)))
    .replace(/&amp;/g, "&").replace(/&quot;/g, '"').replace(/&#39;|&#039;/g, "'");
}

function leerProductos(html) {
  const out = [];
  const re = /<a\b[^>]*itemprop="name"[^>]*>/g;
  let m;
  while ((m = re.exec(html))) {
    const href = (m[0].match(/href="([^"]+)"/) || [])[1] || "";
    const nombre = (m[0].match(/content="([^"]*)"/) || [])[1] || "";
    const id = (href.split("?")[0].match(/-(\d+)$/) || [])[1];
    if (id && nombre) out.push({ id, nombre: sinEntidades(nombre).trim(), url: BASE + href.split("?")[0] });
  }
  return out;
}

async function bajar(url) {
  for (let intento = 1; ; intento++) {
    try {
      const r = await fetch(url, { headers: { "User-Agent": "Mozilla/5.0" }, signal: AbortSignal.timeout(45000) });
      if (!r.ok) throw new Error("status " + r.status);
      return await r.text();
    } catch (e) {
      if (intento >= 3) throw e;
      await sleep(3000 * intento);
    }
  }
}

(async () => {
  const productos = new Map();
  let pagina = 1;
  for (; pagina <= MAX_PAGINAS; pagina++) {
    const html = await bajar(pagina === 1 ? `${BASE}/shop` : `${BASE}/shop/page/${pagina}`);
    const antes = productos.size;
    leerProductos(html).forEach((p) => productos.set(p.id, p));
    if (productos.size === antes) break; // pagina vacia o repetida: se termino la tienda
    if (pagina % 25 === 0) console.log(`  pagina ${pagina}: ${productos.size} productos`);
    await sleep(PAUSA_MS);
  }
  const lista = [...productos.values()];
  if (!lista.length) { console.log("  No encontre ningun producto. No guardo nada."); process.exit(1); }
  fs.writeFileSync(SALIDA, JSON.stringify(lista, null, 1), "utf8");
  console.log(`  ${BASE}: ${lista.length} productos en ${pagina - 1} paginas -> ${SALIDA}`);
})().catch((e) => {
  console.log(`  Fallo la bajada (${e.message}). No guardo nada: una lista a medias es peor que ninguna.`);
  process.exit(1);
});
