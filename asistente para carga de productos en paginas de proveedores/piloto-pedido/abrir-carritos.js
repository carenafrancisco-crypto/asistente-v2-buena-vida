// Abre la pagina del carrito de cada proveedor y DEJA LA PESTAÑA ABIERTA, para que Tati
// pueda mirarlo. Los scripts de carga cierran su pestaña al terminar (si no, se acumulan),
// asi que despues de una corrida el Chrome queda en blanco y parece que no se cargo nada.
//
//   node abrir-carritos.js <puerto> <urlBase> [mas urls...]
const http = require("http");
const PORT = Number(process.argv[2]);
const URLS = process.argv.slice(3);
const get = (p) => new Promise((res, rej) => {
  http.get(`http://127.0.0.1:${PORT}${p}`, (r) => {
    let d = ""; r.on("data", (c) => (d += c));
    r.on("end", () => { try { res(JSON.parse(d)); } catch (e) { res(d); } });
  }).on("error", rej);
});
function cmd(ws, id, method, params) {
  return new Promise((res) => {
    const h = (m) => { const r = JSON.parse(m.data); if (r.id === id) { ws.removeEventListener("message", h); res(r); } };
    ws.addEventListener("message", h); ws.send(JSON.stringify({ id, method, params }));
  });
}
(async () => {
  const v = await get("/json/version");
  const ws = new WebSocket(v.webSocketDebuggerUrl);
  await new Promise((r) => (ws.onopen = r));
  let id = 1;
  // El recuadro del resumen: si Chrome se abrio sin los .bat, aca se instala igual.
  await cmd(ws, id++, "Extensions.loadUnpacked", { path: require("path").join(__dirname, "extension-resumen") });
  for (const base of URLS) {
    // Si ya viene con la pagina del carrito (Woo, Almacen) se abre tal cual.
    const url = /^https?:\/\/[^/]+\/./.test(base) ? base : base.replace(/\/$/, "") + "/shop/cart";
    await cmd(ws, id++, "Target.createTarget", { url });
    console.log("   abierto: " + url);
  }
  ws.close();
  process.exit(0);
})();
