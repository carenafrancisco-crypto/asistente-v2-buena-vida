// Las dos guardas de los cargadores de carrito, leidas del codigo real.
//
// 1. mismoNombre: comparar solo los primeros 22 o 28 caracteres confundia productos.
//    Los tres aceites Ebenezer (2LT / 1LT / 500ML) comparten los primeros 34, y asi se
//    piso una equivalencia confirmada por Tati (leccion L-007).
// 2. FRENO de carrito ocupado: antes era un console.log y seguia cargando igual. En
//    Babka, QTV, Zucchi y Bensor las dos sucursales comparten cuenta, o sea que
//    comparten carrito: cargar arriba mezcla dos pedidos sin vuelta atras.
const assert = require("assert");
const fs = require("fs");
const path = require("path");

const DIR = path.join(__dirname, "..", "piloto-pedido");
const CARGADORES = ["carrito-odoo.js", "carrito-woo.js", "carrito-almacen.js"];
const CON_MISMONOMBRE = ["carrito-odoo.js", "carrito-woo.js", "resolver-id-odoo.js", "resolver-id-woo.js"];

// --- 1. mismoNombre ---
function cargarMismoNombre(archivo) {
  const src = fs.readFileSync(path.join(DIR, archivo), "utf8");
  const iNorm = src.indexOf("const norm = ");
  assert.ok(iNorm >= 0, `${archivo}: no encontre norm()`);
  const iFn = src.indexOf("function mismoNombre(", iNorm);
  assert.ok(iFn >= 0, `${archivo}: no encontre mismoNombre()`);
  const fin = src.indexOf("\n}", iFn) + 2;
  const mod = {};
  // norm() puede depender de sinEntidades(), definida justo antes.
  const iEnt = src.indexOf("const sinEntidades = ");
  const inicio = iEnt >= 0 && iEnt < iNorm ? iEnt : iNorm;
  new Function("mod", src.slice(inicio, fin) + "\nmod.f = mismoNombre;")(mod);
  return mod.f;
}

const EBENEZER = [
  "Aceite de Girasol Alto Oleico Ebenezer x 2LT",
  "Aceite de Girasol Alto Oleico Ebenezer x 1LT",
  "Aceite de Girasol Alto Oleico Ebenezer x 500ML",
];

for (const archivo of CON_MISMONOMBRE) {
  const mismoNombre = cargarMismoNombre(archivo);

  for (let i = 0; i < EBENEZER.length; i++) {
    for (let j = 0; j < EBENEZER.length; j++) {
      const esperado = i === j;
      assert.strictEqual(
        mismoNombre(EBENEZER[i], EBENEZER[j]), esperado,
        `${archivo}: "${EBENEZER[i]}" vs "${EBENEZER[j]}" deberia dar ${esperado}`
      );
    }
  }

  // el nombre guardado viene truncado a 44 caracteres de pantallas viejas (L-005):
  // tiene que seguir reconociendose contra el nombre completo del proveedor
  assert.ok(
    mismoNombre("Aceite de Girasol Alto Oleico Ebenezer x 2LT", "Aceite de Girasol Alto Oleico Ebenezer x 2LT bidon"),
    `${archivo}: un nombre truncado tiene que matchear con el completo`
  );
  assert.ok(mismoNombre("MIXCROC X 45 G", "Mixcroc x 45g"), `${archivo}: mayusculas y espacios no deberian importar`);
  assert.ok(!mismoNombre("", "Mixcroc x 45g"), `${archivo}: un nombre vacio no matchea con nada`);
  assert.ok(!mismoNombre("Mixcroc x 45g", ""), `${archivo}: un nombre vacio no matchea con nada`);

  // nadie puede volver a comparar por ventana corta
  const src = fs.readFileSync(path.join(DIR, archivo), "utf8");
  assert.ok(
    !/slice\(0,\s*(2[0-9]|3[0-4])\)\s*===/.test(src),
    `${archivo}: volvio la comparacion por prefijo corto, que confunde los Ebenezer`
  );
}

// --- 2. FRENO de carrito ocupado ---
for (const archivo of CARGADORES) {
  const src = fs.readFileSync(path.join(DIR, archivo), "utf8");
  assert.ok(
    src.includes('const IGUAL_CARGAR = process.argv.includes("--igual-cargar");'),
    `${archivo}: falta la bandera --igual-cargar`
  );
  const i = src.indexOf("IGUAL_CARGAR) {");
  assert.ok(i >= 0, `${archivo}: el carrito ocupado no frena`);
  const bloque = src.slice(i, src.indexOf("\n  }", i));
  assert.ok(
    /await salir\(2\)/.test(bloque),
    `${archivo}: el carrito ocupado avisa pero no frena (tiene que salir con codigo 2)`
  );
  // el freno va despues del modo espejo: sin --confirmar no se escribe nada
  assert.ok(src.indexOf("MODO ESPEJO") < i, `${archivo}: el freno no puede tapar el modo espejo`);
}

console.log(`OK test_carrito_guardas: ${CON_MISMONOMBRE.length} archivos con mismoNombre, ${CARGADORES.length} con freno de carrito`);
