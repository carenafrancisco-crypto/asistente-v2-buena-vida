const assert = require("assert");
const path = require("path");

const shared = require(path.join(__dirname, "..", "extension_chrome_buena_vida", "bv-shared.js"));

const entries = [
  { idx: 1, item: { producto: "Sin candidato" }, propuesta: null, candidatos_locales_top5: [] },
  { idx: 2, item: { producto: "Baja 67" }, propuesta: { nombre: "Producto B", confianza: 0.67, motivo: "Parecido parcial" } },
  { idx: 3, item: { producto: "Media 80" }, propuesta: { nombre: "Producto C", confianza: 0.80, motivo: "Buen candidato" } },
  { idx: 4, item: { producto: "Sin match IA" }, propuesta: { nombre: "sin_match", confianza: 0, motivo: "La variedad no existe" } },
  { idx: 5, item: { producto: "Baja 79" }, propuesta: { nombre: "Producto E", confianza: 0.79, motivo: "Casi coincide" } },
];

assert.deepStrictEqual(shared.sortBatchEntries(entries).map((entry) => entry.idx), [3, 5, 2, 1, 4]);
assert.strictEqual(shared.batchTier(entries[0]), "sin_match");
assert.strictEqual(shared.batchTier(entries[1]), "baja");
assert.strictEqual(shared.batchTier(entries[2]), "media");
assert.strictEqual(shared.batchNoMatchReason(entries[0]), "No habia ningun producto parecido en el catalogo del proveedor.");
assert.strictEqual(shared.batchNoMatchReason(entries[3]), "La variedad no existe");

console.log("bv-shared ok");
