// Recuadro "lo que hizo el piloto" en la pagina del carrito del proveedor.
// El informe lo escribe resumen-carrito.js en el localStorage de ESTE sitio, en ESTE Chrome:
// cada Chrome de pedidos es una sucursal, asi que el informe de El Trebol nunca aparece en
// el de San Jorge. Esto solo muestra: no toca el carrito ni ningun boton.
(function () {
  var CLAVE = "buenavida.resumen";
  // Almacen del Celiaco no tiene pagina de carrito (es una ventana adentro de la tienda): ahi va en toda la tienda.
  var almacen = /almacendelceliaco/i.test(location.hostname);
  if (!almacen && !/carrito|\/cart/i.test(location.pathname + location.search)) return;

  var inf;
  try { inf = JSON.parse(localStorage.getItem(CLAVE) || "null"); } catch (e) { inf = null; }
  if (!inf || !inf.fecha) return;

  var host = document.createElement("div");
  host.id = "bv-resumen-piloto";
  host.style.cssText = "position:fixed;left:12px;bottom:12px;z-index:2147483646;";
  var raiz = host.attachShadow({ mode: "open" });
  document.documentElement.appendChild(host);

  var abierto = true;
  try { abierto = sessionStorage.getItem(CLAVE + ".cerrado") !== "1"; } catch (e) {}

  // Tati lo puede arrastrar a donde quiera; la posicion queda guardada para este sitio.
  var POS = CLAVE + ".pos";
  function ubicar(left, top) {
    var w = host.offsetWidth || 360, h = host.offsetHeight || 60;
    left = Math.max(0, Math.min(left, window.innerWidth - w));
    top = Math.max(0, Math.min(top, window.innerHeight - h));
    host.style.left = left + "px"; host.style.top = top + "px"; host.style.bottom = "auto";
  }
  function restaurarPos() {
    var p = null;
    try { p = JSON.parse(localStorage.getItem(POS) || "null"); } catch (e) {}
    if (p) ubicar(p.left, p.top);
  }
  // Devuelve una funcion que dice si el ultimo click fue en realidad un arrastre.
  function arrastrable(manija) {
    var movio = false;
    manija.style.cursor = "move";
    manija.addEventListener("pointerdown", function (ev) {
      if (ev.button !== 0) return;
      var r = host.getBoundingClientRect(), dx = ev.clientX - r.left, dy = ev.clientY - r.top;
      var x0 = ev.clientX, y0 = ev.clientY;
      movio = false;
      function mover(e) {
        if (!movio && Math.abs(e.clientX - x0) + Math.abs(e.clientY - y0) < 5) return;
        movio = true;
        ubicar(e.clientX - dx, e.clientY - dy);
      }
      function soltar() {
        window.removeEventListener("pointermove", mover);
        window.removeEventListener("pointerup", soltar);
        if (movio) {
          try { localStorage.setItem(POS, JSON.stringify({ left: parseInt(host.style.left, 10), top: parseInt(host.style.top, 10) })); } catch (e) {}
        }
      }
      window.addEventListener("pointermove", mover);
      window.addEventListener("pointerup", soltar);
    });
    return function () { return movio; };
  }
  window.addEventListener("resize", function () {
    if (host.style.top) ubicar(parseInt(host.style.left, 10), parseInt(host.style.top, 10));
  });

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"]/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c];
    });
  }
  function plata(n) {
    return n == null ? "?" : "$ " + Math.round(n).toLocaleString("es-AR");
  }
  function fecha(iso) {
    var d = new Date(iso);
    return d.toLocaleDateString("es-AR", { weekday: "long", day: "numeric", month: "numeric" }) +
      " a las " + d.toLocaleTimeString("es-AR", { hour: "2-digit", minute: "2-digit" });
  }
  // Lineas que se ven ahora en el carrito (WooCommerce clasico, de bloques y Odoo).
  function cantidades() {
    return document.querySelectorAll(
      'form.woocommerce-cart-form input.qty, .wc-block-cart-items input[type="number"], input.js_quantity, .js_cart_lines .js_quantity'
    );
  }
  function lineasAhora() { return cantidades().length; }
  function unidadesAhora() {
    var s = 0;
    cantidades().forEach(function (i) { s += Number(i.value) || 0; });
    return s;
  }
  function vacio() {
    return /(carrito|cesta) (est[aá] )?vac[ií]o|no hay productos en (el|tu|su) carrito|your cart is (currently )?empty/i
      .test(document.body ? document.body.innerText : "");
  }

  function lista(titulo, items, color, abiertoPorDefecto) {
    if (!items || !items.length) return "";
    return '<details' + (abiertoPorDefecto ? " open" : "") + '><summary style="color:' + color + '">' +
      esc(titulo) + " (" + items.length + ")</summary><ul>" +
      items.map(function (i) {
        var nombre = i.url ? '<a href="' + esc(i.url) + '" target="_blank">' + esc(i.nombre) + "</a>" : esc(i.nombre);
        return "<li>" + nombre + (i.cant != null ? " <b>x" + esc(i.cant) + "</b>" : "") +
          (i.motivo ? '<div class="m">' + esc(i.motivo) + "</div>" : "") +
          (i.otros ? '<div class="m otros">' + esc(i.otros) + "</div>" : "") + "</li>";
      }).join("") + "</ul></details>";
  }

  function pintar() {
    if (!almacen && vacio() && !lineasAhora()) { host.style.display = "none"; return; }
    host.style.display = "";
    var css = "<style>" +
      ":host{all:initial}" +
      ".caja{font:14px/1.35 system-ui,Segoe UI,Arial,sans-serif;color:#1d2a1f;background:#fff;border:2px solid #2e7d32;" +
      "border-radius:10px;box-shadow:0 6px 24px rgba(0,0,0,.25);width:360px;max-width:calc(100vw - 24px);max-height:70vh;display:flex;flex-direction:column}" +
      ".cab{background:#2e7d32;color:#fff;padding:8px 10px;border-radius:7px 7px 0 0;display:flex;justify-content:space-between;align-items:center;gap:8px}" +
      ".cab b{font-size:15px}.cab button{background:#fff;color:#2e7d32;border:0;border-radius:5px;padding:3px 8px;font:inherit;cursor:pointer}" +
      ".cuerpo{padding:8px 12px;overflow:auto}" +
      ".num{font-size:20px;font-weight:700}.ok{color:#2e7d32}.mal{color:#c62828}.ojo{color:#b26a00}" +
      "details{margin:6px 0}summary{cursor:pointer;font-weight:600}ul{margin:4px 0 0 0;padding-left:18px}li{margin:3px 0}" +
      ".m{font-size:12px;color:#555}a{color:#1565c0}.chico{font-size:12px;color:#555}.alerta{background:#fff3e0;border:1px solid #ffb74d;border-radius:6px;padding:6px 8px;margin:6px 0}" +
      ".otros{color:#1565c0}.compre{display:block;width:100%;margin-top:8px;background:#2e7d32;color:#fff;border:0;border-radius:6px;padding:8px;font:600 14px system-ui,Segoe UI,Arial,sans-serif;cursor:pointer}" +
      ".compre[disabled]{background:#9e9e9e;cursor:default}.hecho{background:#e8f5e9;border:1px solid #81c784;border-radius:6px;padding:6px 8px;margin-top:8px}" +
      ".pildora{font:600 14px system-ui,Segoe UI,Arial,sans-serif;background:#2e7d32;color:#fff;border:0;border-radius:20px;padding:8px 14px;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.25)}" +
      "</style>";

    // Lo que le toca a Tati, en una sola lista: lo que no entro y lo que el piloto no cargo.
    var falta = (inf.no_entraron || []).concat(inf.para_revisar || []);
    var dudas = inf.dudas || [];
    // Las "dudas" estan cargadas: no se repiten en "cargados bien".
    var bien = (inf.cargados || []).filter(function (c) {
      return !dudas.some(function (d) { return d.nombre === c.nombre; });
    });
    if (!abierto) {
      raiz.innerHTML = css + '<button class="pildora">Resumen del piloto: cargue ' + inf.cargados.length +
        (falta.length ? " - faltan " + falta.length : "") + "</button>";
      var fueArrastre = arrastrable(raiz.querySelector("button"));
      raiz.querySelector("button").onclick = function () { if (fueArrastre()) return; abierto = true; guardar(); pintar(); };
      return;
    }

    var alertas = "";
    if (inf.carrito && inf.carrito.total != null && inf.tope && inf.carrito.total > inf.tope) {
      alertas += '<div class="alerta"><b>Ojo: el total pasa ' + plata(inf.tope) + ".</b> Puede haber algo cargado de mas.</div>";
    }
    if (inf.sucursal) {
      alertas += '<div class="alerta">Este carrito es de <b>' + esc(inf.sucursal) + "</b>." +
        (inf.cuenta_compartida ? " Al comprar, escribi <b>" + esc(inf.sucursal) + "</b> en observaciones." : "") + "</div>";
    }

    raiz.innerHTML = css + '<div class="caja"><div class="cab"><b>Lo que hizo el piloto</b><button>Achicar</button></div><div class="cuerpo">' +
      '<div class="chico">' + esc(inf.proveedor || "") + " - armado el " + esc(fecha(inf.fecha)) + "</div>" +
      '<div style="margin:6px 0"><span class="num ok">' + inf.cargados.length + "</span> cargados" +
      (inf.lineas_pedido ? " de <b>" + inf.lineas_pedido + "</b> productos del pedido" : "") +
      (dudas.length ? ' <span class="ojo">(' + dudas.length + " con cantidad para revisar)</span>" : "") +
      (falta.length ? '<br><span class="mal"><b>' + falta.length + "</b> faltan resolver</span>" : "") +
      (inf.carrito && inf.carrito.total != null ? '<br>Total al armarlo: <b>' + plata(inf.carrito.total) + "</b>" : "") + "</div>" +
      alertas +
      lista("Falta resolver", falta, "#c62828", true) +
      lista("Cargados, pero mira la cantidad", dudas, "#b26a00", true) +
      lista("Notas del piloto", (inf.notas || []).map(function (n) { return { nombre: n }; }), "#1565c0", false) +
      lista("Cargados bien", bien, "#2e7d32", false) +
      (inf.comprado
        ? '<div class="hecho">Marcado como comprado el ' + esc(fecha(inf.comprado)) + "</div>"
        : '<button class="compre">Ya lo compre</button><div class="chico" id="aviso"></div>') +
      '<div class="chico" style="margin-top:8px">El piloto no compra. Comprar lo haces vos.</div>' +
      "</div></div>";
    raiz.querySelector(".cab button").onclick = function () { abierto = false; guardar(); pintar(); };
    raiz.querySelector(".cab button").addEventListener("pointerdown", function (e) { e.stopPropagation(); });
    var compre = raiz.querySelector(".compre");
    if (compre) compre.onclick = function () {
      // Lo anota el asistente (puerto 8765, en esta misma PC). No toca la pagina del proveedor.
      compre.disabled = true;
      var ahora = new Date().toISOString();
      chrome.runtime.sendMessage({
        tipo: "comprado", clave: inf.clave || "", proveedor: inf.proveedor || "", sucursal: inf.sucursal || "",
        armado_en: inf.fecha, total_al_armar: inf.carrito ? inf.carrito.total : null, comprado_en: ahora,
      }, function (r) {
        if (r && r.ok) {
          inf.comprado = ahora;
          try { localStorage.setItem(CLAVE, JSON.stringify(inf)); } catch (e) {}
          pintar();
        } else {
          compre.disabled = false;
          raiz.querySelector("#aviso").textContent = "No pude anotarlo: el asistente esta apagado. Prendelo y apreta de nuevo.";
        }
      });
    };
    arrastrable(raiz.querySelector(".cab"));
  }
  function guardar() {
    try { sessionStorage.setItem(CLAVE + ".cerrado", abierto ? "0" : "1"); } catch (e) {}
  }

  pintar();
  restaurarPos();
  // El carrito de bloques de WooCommerce se dibuja despues de cargar la pagina, y al borrar
  // una linea la pagina cambia sin recargar: se vuelve a pintar cuando cambia la cuenta.
  var ultima = lineasAhora() + "/" + unidadesAhora(), espera = null;
  new MutationObserver(function (muts) {
    if (muts.every(function (m) { return host.contains(m.target) || m.target === host; })) return;
    clearTimeout(espera);
    espera = setTimeout(function () {
      var n = lineasAhora() + "/" + unidadesAhora();
      if (n !== ultima) { ultima = n; pintar(); }
    }, 800);
  }).observe(document.body, { childList: true, subtree: true });
})();
