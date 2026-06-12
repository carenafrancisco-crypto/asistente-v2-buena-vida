const assert = require("assert");
const path = require("path");

const shared = require(path.join(
  __dirname,
  "..",
  "extension_chrome_buena_vida",
  "pepino-shared.js"
));

function testRequestedQuantity() {
  const parsed = shared.requestedQuantity("3,5 kg");
  assert.deepStrictEqual(parsed, { value: 3.5, unit: "kg", text: "3,5 kg" });
}

function testPackageSizeWithPackMultiplier() {
  const pkg = shared.packageSizeFromTitle("Maca Organica x 500gr x 3u");
  assert.ok(pkg);
  assert.strictEqual(pkg.family, "peso");
  assert.strictEqual(pkg.value, 1.5);
  assert.strictEqual(pkg.multiplier, 3);
}

function testQuantityForSingleUnits() {
  const result = shared.quantityForProviderInput({
    requestedText: "5",
    currentTitle: "Aceite de Oliva Extra Virgen 1L x 1u",
  });
  assert.strictEqual(result.ok, true);
  assert.strictEqual(result.value, "5");
  assert.strictEqual(result.requiresConfirmation, false);
}

function testQuantityForPackUnits() {
  const result = shared.quantityForProviderInput({
    requestedText: "3",
    currentTitle: "Maca Organica x 500gr x 3u",
  });
  assert.strictEqual(result.ok, true);
  assert.strictEqual(result.value, "1");
  assert.strictEqual(result.requiresConfirmation, false);
}

function testQuantityForInexactWeight() {
  const result = shared.quantityForProviderInput({
    requestedText: "3.5 kg",
    currentTitle: "Arandanos Rojos Deshidratados x 3kg",
  });
  assert.strictEqual(result.ok, true);
  assert.strictEqual(result.value, "1");
  assert.strictEqual(result.requiresConfirmation, true);
}

function testQuantityForExactWeight() {
  const result = shared.quantityForProviderInput({
    requestedText: "1 kg",
    currentTitle: "Datiles Deglet Nour con Carozo x 1kg",
  });
  assert.strictEqual(result.ok, true);
  assert.strictEqual(result.value, "1");
  assert.strictEqual(result.requiresConfirmation, false);
}

function run() {
  testRequestedQuantity();
  testPackageSizeWithPackMultiplier();
  testQuantityForSingleUnits();
  testQuantityForPackUnits();
  testQuantityForInexactWeight();
  testQuantityForExactWeight();
  console.log("pepino-shared ok");
}

run();
