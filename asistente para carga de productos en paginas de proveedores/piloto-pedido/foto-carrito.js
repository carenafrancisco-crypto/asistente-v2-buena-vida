// Saca una foto del carrito para poder MIRARLO, no solo parsearlo.
//
//   node foto-carrito.js <puerto> <urlBase> <salida.png> [alto]
//
// Existe porque el 2026-09-14 el carrito de Consciencia Vegana El Trebol quedo en 8
// millones de pesos y el codigo no lo noto: leia nombres y cantidades pero nunca miro
// los precios ni el total. Una foto muestra lo que el parser no busca.

const http = require("http");
const fs = require("fs");

const PORT = Number(process.argv[2]);
const BASE = process.argv[3];
const SALIDA = process.argv[4] || "carrito.png";
const ALTO = Number(process.argv[5] || 4000);
// desde que pixel vertical recortar, para poder leer partes de un carrito largo
const DESDE = Number(process.argv[6] || 0);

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

(async () => {
  const v = await get("/json/version");
  const bws = new WebSocket(v.webSocketDebuggerUrl);
  await new Promise((r) => (bws.onopen = r));
  const t = await cmd(bws, 1, "Target.createTarget", { url: `${BASE}/shop/cart` });
  const tid = t.result.targetId;
  await sleep(11000);
  const tabs = await get("/json");
  const pws = new WebSocket(tabs.find((x) => x.id === tid).webSocketDebuggerUrl);
  await new Promise((r) => (pws.onopen = r));
  let id = 10;

  // Ventana alta para que entre todo el carrito en una sola foto.
  await cmd(pws, id++, "Emulation.setDeviceMetricsOverride",
    { width: 1400, height: ALTO, deviceScaleFactor: 1, mobile: false });
  await sleep(2500);
  // Se recorta con clip en vez de scrollear. El 2026-09-15 window.scrollTo no movia nada
  // y las tres fotos del carrito de Pepino salieron identicas: se miraron 22 lineas de 68
  // creyendo que se habian mirado todas.
  const r = await cmd(pws, id++, "Page.captureScreenshot", {
    format: "png",
    captureBeyondViewport: true,
    clip: { x: 0, y: DESDE, width: 1400, height: ALTO, scale: 2 },
  });
  const datos = r.result && r.result.data;
  if (!datos) { console.log("no pude sacar la foto"); process.exit(1); }
  fs.writeFileSync(SALIDA, Buffer.from(datos, "base64"));
  console.log(`  foto guardada: ${SALIDA} (${(fs.statSync(SALIDA).size / 1024).toFixed(0)} KB)`);

  try { pws.close(); } catch (e) {}
  await cmd(bws, 99999, "Target.closeTarget", { targetId: tid });
  process.exit(0);
})();
