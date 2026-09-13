// Loguea una sucursal en la web de un proveedor, usando las credenciales del .env.
//
//   node login-proveedor.js conscienciav sj
//   node login-proveedor.js pepino et
//   node login-proveedor.js --todos
//
// Requiere el Chrome de pedidos abierto (abrir-chrome-pedidos.bat).
// Nunca imprime contraseñas. Verifica la cuenta despues de entrar.

const fs = require("fs");
const http = require("http");
const path = require("path");

const PUERTOS = { sj: 9223, et: 9222 };
const NOMBRE_SUC = { sj: "SAN JORGE", et: "EL TREBOL" };

const PROVEEDORES = {
  conscienciav: {
    nombre: "CONSCIENCIA VEGANA",
    login: "https://conscienciav.adhoc.ar/web/login",
    verificar: "https://conscienciav.adhoc.ar/my/account",
  },
  pepino: {
    nombre: "PEPINO",
    login: "https://distribuidorapepino.com.ar/web/login",
    verificar: "https://distribuidorapepino.com.ar/my/account",
  },
};

function leerEnv() {
  const p = path.join(__dirname, "..", ".env");
  if (!fs.existsSync(p)) throw new Error("No encontre el archivo .env");
  const env = {};
  for (const linea of fs.readFileSync(p, "utf8").split(/\r?\n/)) {
    const t = linea.trim();
    if (!t || t.startsWith("#")) continue;
    const i = t.indexOf("=");
    if (i > 0) env[t.slice(0, i).trim()] = t.slice(i + 1).trim();
  }
  return env;
}

const get = (port, ruta) =>
  new Promise((res, rej) => {
    http
      .get(`http://127.0.0.1:${port}${ruta}`, (r) => {
        let d = "";
        r.on("data", (c) => (d += c));
        r.on("end", () => { try { res(JSON.parse(d)); } catch (e) { res(d); } });
      })
      .on("error", rej);
  });

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function cmd(ws, id, method, params) {
  return new Promise((res) => {
    const h = (m) => {
      const r = JSON.parse(m.data);
      if (r.id === id) { ws.removeEventListener("message", h); res(r); }
    };
    ws.addEventListener("message", h);
    ws.send(JSON.stringify({ id, method, params }));
  });
}

// Se arma como expresion JS que corre DENTRO de la pagina. El usuario y la clave
// viajan por el canal de debug local, nunca se escriben en consola ni en disco.
function exprLogin(user, pass) {
  const esc = (s) => JSON.stringify(String(s));
  return `(function () {
    var u = document.querySelector("input[name=login]");
    var p = document.querySelector("input[name=password]");
    if (!u || !p) return JSON.stringify({ ok: false, motivo: "no encontre el formulario" });
    var set = function (el, val) {
      var d = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value");
      d.set.call(el, val);
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
    };
    set(u, ${esc(user)});
    set(p, ${esc(pass)});
    var f = u.form || document.querySelector("form");
    if (!f) return JSON.stringify({ ok: false, motivo: "no encontre el form" });
    var b = f.querySelector("button[type=submit], input[type=submit], .btn-primary");
    if (b) b.click(); else f.submit();
    return JSON.stringify({ ok: true });
  })()`;
}

const EXPR_ESTADO = `JSON.stringify({
  url: location.href,
  mail: (document.querySelector("input[name=email]") || {}).value || "",
  error: ((document.querySelector(".alert-danger, .alert-error, .o_notification_content") || {}).innerText || "").trim().slice(0, 120)
})`;

async function enPestania(port, url, fn) {
  const v = await get(port, "/json/version");
  const bws = new WebSocket(v.webSocketDebuggerUrl);
  await new Promise((r) => (bws.onopen = r));
  const t = await cmd(bws, 1, "Target.createTarget", { url });
  const tid = t.result.targetId;
  await sleep(7000);
  let salida = null;
  const tabs = await get(port, "/json");
  const tab = tabs.find((x) => x.id === tid);
  if (tab && tab.webSocketDebuggerUrl) {
    const pws = new WebSocket(tab.webSocketDebuggerUrl);
    await new Promise((r) => (pws.onopen = r));
    salida = await fn(pws, port, tid);
    pws.close();
  }
  await cmd(bws, 9, "Target.closeTarget", { targetId: tid });
  bws.close();
  return salida;
}

async function loguear(prov, suc, env) {
  const cfg = PROVEEDORES[prov];
  const etiqueta = `${cfg.nombre} / ${NOMBRE_SUC[suc]}`;
  const user = env[`BV_LOGIN_${prov.toUpperCase()}_${suc.toUpperCase()}_USER`];
  const pass = env[`BV_LOGIN_${prov.toUpperCase()}_${suc.toUpperCase()}_PASS`];
  if (!user || !pass) { console.log(`  ${etiqueta.padEnd(34)} sin credenciales en .env, salteado`); return; }

  const port = PUERTOS[suc];
  try { await get(port, "/json/version"); }
  catch (e) { console.log(`  ${etiqueta.padEnd(34)} el Chrome de ${NOMBRE_SUC[suc]} no esta abierto (puerto ${port})`); return; }

  const r = await enPestania(port, cfg.login, async (pws, p, tid) => {
    const env1 = await cmd(pws, 2, "Runtime.evaluate", { expression: exprLogin(user, pass), returnByValue: true });
    const v1 = env1.result && env1.result.result && env1.result.result.value;
    const paso1 = v1 ? JSON.parse(v1) : { ok: false, motivo: "sin respuesta" };
    if (!paso1.ok) return paso1;
    await sleep(8000);
    const tabs = await get(p, "/json");
    const tab = tabs.find((x) => x.id === tid);
    const env2 = await cmd(pws, 3, "Runtime.evaluate", { expression: EXPR_ESTADO, returnByValue: true });
    const v2 = env2.result && env2.result.result && env2.result.result.value;
    const st = v2 ? JSON.parse(v2) : { url: tab ? tab.url : "?" };
    return { ok: !/\/web\/login|\/login/i.test(st.url), ...st };
  });

  if (!r) { console.log(`  ${etiqueta.padEnd(34)} no pude abrir la pestaña`); return; }
  if (r.ok) console.log(`  ${etiqueta.padEnd(34)} OK`);
  else console.log(`  ${etiqueta.padEnd(34)} FALLO  ${r.error || r.motivo || r.url || ""}`);
}

async function verificar(prov, suc) {
  const cfg = PROVEEDORES[prov];
  const etiqueta = `${cfg.nombre} / ${NOMBRE_SUC[suc]}`;
  const port = PUERTOS[suc];
  try { await get(port, "/json/version"); } catch (e) { console.log(`  ${etiqueta.padEnd(34)} Chrome cerrado`); return; }
  const r = await enPestania(port, cfg.verificar, async (pws) => {
    const e = await cmd(pws, 2, "Runtime.evaluate", { expression: EXPR_ESTADO, returnByValue: true });
    const v = e.result && e.result.result && e.result.result.value;
    return v ? JSON.parse(v) : null;
  });
  if (!r) { console.log(`  ${etiqueta.padEnd(34)} sin lectura`); return; }
  const dentro = !/\/web\/login|\/login/i.test(r.url);
  console.log(`  ${etiqueta.padEnd(34)} ${dentro ? "SESION OK   " + (r.mail || "") : "SIN SESION"}`);
}

(async () => {
  const env = leerEnv();
  const args = process.argv.slice(2);
  const pares = [];
  if (args[0] === "--todos" || args.length === 0) {
    for (const prov of Object.keys(PROVEEDORES)) for (const suc of ["sj", "et"]) pares.push([prov, suc]);
  } else {
    const prov = String(args[0] || "").toLowerCase();
    const suc = String(args[1] || "").toLowerCase();
    if (!PROVEEDORES[prov]) { console.log(`Proveedor desconocido: ${prov}. Conocidos: ${Object.keys(PROVEEDORES).join(", ")}`); process.exit(1); }
    if (!PUERTOS[suc]) { console.log(`Sucursal desconocida: ${suc}. Usa sj o et.`); process.exit(1); }
    pares.push([prov, suc]);
  }
  console.log("\n=== LOGIN ===");
  for (const [prov, suc] of pares) await loguear(prov, suc, env);
  console.log("\n=== VERIFICACION ===");
  for (const [prov, suc] of pares) await verificar(prov, suc);
  console.log("");
  process.exit(0);
})();
