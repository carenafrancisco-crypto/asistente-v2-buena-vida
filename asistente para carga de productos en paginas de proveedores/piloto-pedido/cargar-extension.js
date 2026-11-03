// Instala el recuadro del resumen (carpeta extension-resumen) en el Chrome de pedidos.
//
//   node cargar-extension.js <puerto>
//
// Chrome 137+ ignora --load-extension, y lo que se carga por el canal de control se borra al
// cerrar Chrome. Por eso esto se corre cada vez que se abre el Chrome de pedidos (lo llama
// abrir-chrome-pedidos.bat) y tambien resumen-carrito.js. Correrlo dos veces no hace nada malo.
// Lo que ya se escribio en el resumen de cada sitio no se pierde al cerrar Chrome.

const http = require("http");
const path = require("path");

const PORT = Number(process.argv[2]);
if (!PORT) { console.log("  Uso: node cargar-extension.js <puerto>"); process.exit(1); }

http.get(`http://127.0.0.1:${PORT}/json/version`, (r) => {
  let d = ""; r.on("data", (x) => (d += x)); r.on("end", () => {
    const ws = new WebSocket(JSON.parse(d).webSocketDebuggerUrl);
    ws.onopen = () => ws.send(JSON.stringify({ id: 1, method: "Extensions.loadUnpacked",
      params: { path: path.join(__dirname, "extension-resumen") } }));
    ws.onmessage = (m) => {
      const res = JSON.parse(m.data);
      if (res.error) { console.log(`  No pude instalar el recuadro del resumen: ${res.error.message}`); process.exit(1); }
      console.log("  Recuadro del resumen instalado.");
      process.exit(0);
    };
  });
}).on("error", () => { console.log(`  El Chrome del puerto ${PORT} no esta abierto.`); process.exit(1); });
