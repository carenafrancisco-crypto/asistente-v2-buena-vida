// Loguea una sucursal en la web de un proveedor, con las credenciales del .env.
//
//   node login-proveedor.js almacen_del_celiaco sj
//   node login-proveedor.js --todos
//   node login-proveedor.js --verificar          (solo mira, no loguea)
//
// Requiere el Chrome de la sucursal abierto (HACER PEDIDO.bat o abrir-chrome-pedidos.bat).
// Nunca imprime contraseñas. Verifica el resultado leyendo la pagina.

const fs = require("fs");
const http = require("http");
const path = require("path");

const PUERTOS = { sj: 9223, et: 9222 };
const NOMBRE_SUC = { sj: "SAN JORGE", et: "EL TREBOL" };
const CFG = JSON.parse(fs.readFileSync(path.join(__dirname, "proveedores-login.json"), "utf8")).proveedores;

function leerEnv() {
  const p = path.join(__dirname, "..", ".env");
  const env = {};
  for (const linea of fs.readFileSync(p, "utf8").split(/\r?\n/)) {
    const t = linea.trim();
    if (!t || t.startsWith("#")) continue;
    const i = t.indexOf("=");
    if (i > 0) env[t.slice(0, i).trim()] = t.slice(i + 1).trim();
  }
  return env;
}

const get = (port, ruta) => new Promise((res, rej) => {
  http.get(`http://127.0.0.1:${port}${ruta}`, (r) => {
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

const esc = (s) => JSON.stringify(String(s));

// Setea un input como si lo hubiera tipeado una persona, para que el framework se entere.
const SETTER = `function(el,val){var d=Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype,"value");d.set.call(el,val);el.dispatchEvent(new Event("input",{bubbles:true}));el.dispatchEvent(new Event("change",{bubbles:true}));}`;

function exprOdoo(user, pass) {
  return `(function(){var set=${SETTER};
    var u=document.querySelector("input[name=login]"),p=document.querySelector("input[name=password]");
    if(!u||!p) return JSON.stringify({ok:false,motivo:"no encontre el formulario de login"});
    set(u,${esc(user)}); set(p,${esc(pass)});
    var f=u.form||document.querySelector("form");
    var b=f&&f.querySelector("button[type=submit], input[type=submit], .btn-primary");
    if(b) b.click(); else if(f) f.submit(); else return JSON.stringify({ok:false,motivo:"no encontre el boton"});
    return JSON.stringify({ok:true});})()`;
}

// WooCommerce: campos username/password. Ojo, la pagina de cuenta puede tener tambien el
// formulario de REGISTRO (email+password): hay que agarrar el que tiene username.
function exprWoo(user, pass) {
  return `(function(){var set=${SETTER};
    var u=document.querySelector("form input[name=username]");
    if(!u) return JSON.stringify({ok:false,motivo:"no encontre el formulario de acceso"});
    var f=u.form||u.closest("form");
    var p=f&&f.querySelector("input[name=password]");
    if(!p) return JSON.stringify({ok:false,motivo:"no encontre el campo de contrasena"});
    set(u,${esc(user)}); set(p,${esc(pass)});
    var b=f.querySelector("button[name=login], button[type=submit], input[type=submit]");
    if(b) b.click(); else f.submit();
    return JSON.stringify({ok:true});})()`;
}

function exprModalCuit(cuit, modal, campo, botonTexto) {
  return `(function(){var set=${SETTER};
    var m=document.querySelector(${esc(modal)});
    if(!m) return JSON.stringify({ok:false,motivo:"no encontre la ventana de ingreso"});
    var i=m.querySelector("input[name="+${esc(campo)}+"]")||m.querySelector("input[type=text]");
    if(!i) return JSON.stringify({ok:false,motivo:"no encontre el campo del CUIT"});
    set(i,${esc(cuit)});
    var bs=Array.from(m.querySelectorAll("button, input[type=submit], a"));
    var b=bs.find(function(x){return ((x.innerText||x.value||"").trim().toLowerCase()===${esc(botonTexto)}.toLowerCase());});
    if(!b) return JSON.stringify({ok:false,motivo:"no encontre el boton de ingresar"});
    b.click();
    return JSON.stringify({ok:true});})()`;
}

const EXPR_ESTADO = `JSON.stringify({
  url: location.href,
  mail: (document.querySelector("input[name=email]")||{}).value || "",
  texto: (document.body.innerText||"").replace(/\\s+/g," ").slice(0,400),
  error: ((document.querySelector(".alert-danger, .alert-error, .o_notification_content")||{}).innerText||"").trim().slice(0,140)
})`;

async function enPestania(port, url, fn) {
  const v = await get(port, "/json/version");
  const bws = new WebSocket(v.webSocketDebuggerUrl);
  await new Promise((r) => (bws.onopen = r));
  const t = await cmd(bws, 1, "Target.createTarget", { url });
  const tid = t.result.targetId;
  await sleep(9000);
  let out = null;
  const tabs = await get(port, "/json");
  const tab = tabs.find((x) => x.id === tid);
  if (tab && tab.webSocketDebuggerUrl) {
    const pws = new WebSocket(tab.webSocketDebuggerUrl);
    await new Promise((r) => (pws.onopen = r));
    out = await fn(pws, port, tid);
    pws.close();
  }
  await cmd(bws, 9, "Target.closeTarget", { targetId: tid });
  bws.close();
  return out;
}

function logueado(cfg, st) {
  if (!st) return false;
  if (cfg.señal_logueado) return String(st.texto || "").toUpperCase().includes(cfg.señal_logueado.toUpperCase());
  return !/\/web\/login|\/login|\/signin/i.test(st.url || "");
}

async function loguear(pid, suc, env, soloVerificar) {
  const cfg = CFG[pid];
  if (!cfg) { console.log(`  proveedor desconocido: ${pid}`); return; }
  const et = `${cfg.nombre} / ${NOMBRE_SUC[suc]}`.padEnd(38);
  const compartida = cfg.cuenta_compartida ? " [cuenta compartida]" : "";
  const port = PUERTOS[suc];
  try { await get(port, "/json/version"); }
  catch (e) { console.log(`  ${et}Chrome de ${NOMBRE_SUC[suc]} cerrado (puerto ${port})`); return; }

  if (!soloVerificar) {
    const u = env[`BV_LOGIN_${cfg.env_prefijo}_${suc.toUpperCase()}_USER`];
    const p = env[`BV_LOGIN_${cfg.env_prefijo}_${suc.toUpperCase()}_PASS`];
    if (!u) { console.log(`  ${et}sin credenciales en .env${compartida}`); return; }

    let expr;
    if (cfg.tipo_login === "odoo") expr = exprOdoo(u, p);
    else if (cfg.tipo_login === "woocommerce") expr = exprWoo(u, p);
    else if (cfg.tipo_login === "modal_cuit") expr = exprModalCuit(u, cfg.modal, cfg.campo, cfg.boton_texto);
    else { console.log(`  ${et}tipo de login todavia sin mapear (${cfg.tipo_login})`); return; }

    const r = await enPestania(port, cfg.url_login, async (pws) => {
      const e1 = await cmd(pws, 2, "Runtime.evaluate", { expression: expr, returnByValue: true });
      const v1 = e1.result && e1.result.result && e1.result.result.value;
      const paso = v1 ? JSON.parse(v1) : { ok: false, motivo: "sin respuesta" };
      if (!paso.ok) return paso;
      await sleep(8000);
      const e2 = await cmd(pws, 3, "Runtime.evaluate", { expression: EXPR_ESTADO, returnByValue: true });
      const v2 = e2.result && e2.result.result && e2.result.result.value;
      return { ok: true, estado: v2 ? JSON.parse(v2) : null };
    });
    if (r && !r.ok) { console.log(`  ${et}FALLO  ${r.motivo}${compartida}`); return; }
    if (r && r.estado && !logueado(cfg, r.estado) && r.estado.error) {
      console.log(`  ${et}FALLO  ${r.estado.error}${compartida}`); return;
    }
  }

  const st = await enPestania(port, cfg.url_verificar, async (pws) => {
    const e = await cmd(pws, 2, "Runtime.evaluate", { expression: EXPR_ESTADO, returnByValue: true });
    const v = e.result && e.result.result && e.result.result.value;
    return v ? JSON.parse(v) : null;
  });
  if (!st) { console.log(`  ${et}sin lectura${compartida}`); return; }
  const ok = logueado(cfg, st);
  const quien = st.mail || (cfg.señal_logueado && ok ? cfg.señal_logueado : "");
  console.log(`  ${et}${ok ? "OK   " + quien : "SIN SESION  " + (st.error || st.url.slice(0, 46))}${compartida}`);
}

(async () => {
  const env = leerEnv();
  const args = process.argv.slice(2);
  const soloVerificar = args.includes("--verificar");
  const lista = args.filter((a) => !a.startsWith("--"));
  const pares = [];
  if (lista.length >= 2) pares.push([lista[0], lista[1].toLowerCase()]);
  else {
    for (const pid of Object.keys(CFG)) {
      for (const suc of ["sj", "et"]) {
        const cfg = CFG[pid];
        if (cfg.cuenta_compartida && suc === "et") continue; // la cuenta es la misma
        if (!env[`BV_LOGIN_${cfg.env_prefijo}_${suc.toUpperCase()}_USER`]) continue;
        pares.push([pid, suc]);
      }
    }
  }
  console.log(soloVerificar ? "\n=== VERIFICACION ===" : "\n=== LOGIN + VERIFICACION ===");
  for (const [pid, suc] of pares) await loguear(pid, suc, env, soloVerificar);
  console.log("");
  process.exit(0);
})();
