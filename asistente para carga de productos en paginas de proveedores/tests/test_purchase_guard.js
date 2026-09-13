// El asistente NUNCA debe poder apretar un boton de compra. Este test lee los patrones
// REALES del content script (no una copia), asi que si alguien los debilita, falla aca.
const assert = require("assert");
const fs = require("fs");
const path = require("path");

const SRC = path.join(__dirname, "..", "extension_chrome_buena_vida", "web-unified-content.js");
const src = fs.readFileSync(SRC, "utf8");

function extractRegex(name) {
  const line = src.split("\n").find((l) => l.includes(`const ${name} = /`));
  assert.ok(line, `No encontre ${name} en web-unified-content.js`);
  const body = line.slice(line.indexOf("/") + 1, line.lastIndexOf("/"));
  const flags = line.slice(line.lastIndexOf("/") + 1).replace(/[^a-z]/g, "");
  return new RegExp(body, flags);
}

const PURCHASE_TEXT_RE = extractRegex("PURCHASE_TEXT_RE");
const PURCHASE_HREF_RE = extractRegex("PURCHASE_HREF_RE");

// mismo normalizado que usa el content script antes de aplicar el patron
const normalizeText = (v) =>
  String(v || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().trim();

const DEBEN_BLOQUEARSE = [
  "Comprar", "COMPRAR", "Comprar ahora", "comprar productos",
  "Finalizar compra", "Finalizar pedido", "FINALIZAR",
  "Checkout", "Pagar", "Ir a pagar", "Proceder al pago",
  "Confirmar pedido", "Confirmar compra", "Realizar pedido",
  "Procesar pedido", "Enviar pedido", "Agregar al carrito y pagar",
];

const DEBEN_PASAR = [
  "Agregar al carrito", "Añadir al carrito", "AGREGAR", "Añadir",
  "Sumar", "+ Agregar", "Agregar al carro", "Add to cart",
];

for (const label of DEBEN_BLOQUEARSE) {
  assert.ok(
    PURCHASE_TEXT_RE.test(normalizeText(label)),
    `RIESGO DE COMPRA: "${label}" NO fue bloqueado por PURCHASE_TEXT_RE`
  );
}

for (const label of DEBEN_PASAR) {
  assert.ok(
    !PURCHASE_TEXT_RE.test(normalizeText(label)),
    `FALSO POSITIVO: "${label}" fue bloqueado y es un boton de agregar valido`
  );
}

const HREFS_BLOQUEADOS = [
  "/checkout", "/shop/payment", "/pago", "/confirmar-pedido",
  "/finalizar", "/order/confirm", "https://x.com/checkout?step=2",
];
const HREFS_OK = ["/shop/cart", "/producto/123", "/index.php?cod=11515", "/shop?search=chia"];

for (const href of HREFS_BLOQUEADOS) {
  assert.ok(PURCHASE_HREF_RE.test(href), `RIESGO DE COMPRA: href "${href}" NO fue bloqueado`);
}
for (const href of HREFS_OK) {
  assert.ok(!PURCHASE_HREF_RE.test(href), `FALSO POSITIVO: href "${href}" fue bloqueado`);
}

// "comprar" no puede volver a la lista de fragmentos del fallback por texto
const addButtonFn = src.slice(src.indexOf("function genericFindAddButton"));
const fragmentsLine = addButtonFn.split("\n").find((l) => l.includes('"agregar"') && l.includes("["));
assert.ok(fragmentsLine, "No encontre la lista de fragmentos de genericFindAddButton");
assert.ok(
  !/"comprar"/.test(fragmentsLine),
  'RIESGO DE COMPRA: "comprar" volvio a la lista de fragmentos de genericFindAddButton'
);

console.log(`purchase-guard ok (${DEBEN_BLOQUEARSE.length} bloqueados, ${DEBEN_PASAR.length} permitidos, ${HREFS_BLOQUEADOS.length} hrefs bloqueados)`);
