// Recuadro "lo que hizo el piloto" en la pagina del carrito del proveedor.
// El informe lo escribe resumen-carrito.js en el localStorage de ESTE sitio, en ESTE Chrome:
// cada Chrome de pedidos es una sucursal, asi que el informe de El Trebol nunca aparece en
// el de San Jorge. Esto solo muestra: no toca el carrito ni ningun boton.
(function () {
  var CLAVE = "buenavida.resumen";
  if (!/carrito|\/cart/i.test(location.pathname + location.search)) return;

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
          (i.motivo ? '<div class="m">' + esc(i.motivo) + "</div>" : "") + "</li>";
      }).join("") + "</ul></details>";
  }

  function pintar() {
    if (vacio() && !lineasAhora()) { host.style.display = "none"; return; }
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
      ".pildora{font:600 14px system-ui,Segoe UI,Arial,sans-serif;background:#2e7d32;color:#fff;border:0;border-radius:20px;padding:8px 14px;cursor:pointer;box-shadow:0 4px 14px rgba(0,0,0,.25)}" +
      "</style>";

    var noEntraron = (inf.no_entraron || []).length + (inf.para_revisar || []).length;
    if (!abierto) {
      raiz.innerHTML = css + '<button class="pildora">Resumen del piloto: cargue ' + inf.cargados.length +
        (noEntraron ? " - faltan " + noEntraron : "") + "</button>";
      raiz.querySelector("button").onclick = function () { abierto = true; guardar(); pintar(); };
      return;
    }

    var ahora = lineasAhora(), uni = unidadesAhora();
    var alertas = "";
    // Firma = lineas + unidades. Si no coincide, el carrito no es el que arme (lo toco Tati, o
    // en las cuentas compartidas es el pedido de la otra sucursal): las listas quedan cerradas.
    var cambio = ahora && inf.carrito && inf.carrito.lineas != null &&
      (ahora !== inf.carrito.lineas || (inf.carrito.unidades != null && uni !== inf.carrito.unidades));
    if (cambio) {
      alertas += '<div class="alerta"><b>El carrito cambio desde que lo arme</b>: tenia ' + inf.carrito.lineas +
        " productos y ahora tiene " + ahora + ". Si lo tocaste vos, esta bien. Si no, este resumen puede ser de otro pedido.</div>";
    }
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
      (inf.lineas_pedido ? " de <b>" + inf.lineas_pedido + "</b> lineas del pedido" : "") +
      (inf.carrito && inf.carrito.total != null ? '<br>Total al armarlo: <b>' + plata(inf.carrito.total) + "</b>" : "") + "</div>" +
      alertas +
      lista("Notas del piloto", (inf.notas || []).map(function (n) { return { nombre: n }; }), "#1565c0", !cambio) +
      lista("No entraron al carrito", inf.no_entraron, "#c62828", !cambio) +
      lista("No los cargue (los tenes que ver vos)", inf.para_revisar, "#c62828", !cambio) +
      lista("Cargados, pero mira la cantidad", inf.dudas, "#b26a00", false) +
      lista("Cargados bien", inf.cargados, "#2e7d32", false) +
      '<div class="chico" style="margin-top:8px">El piloto no compra. Comprar lo haces vos.</div>' +
      "</div></div>";
    raiz.querySelector(".cab button").onclick = function () { abierto = false; guardar(); pintar(); };
  }
  function guardar() {
    try { sessionStorage.setItem(CLAVE + ".cerrado", abierto ? "0" : "1"); } catch (e) {}
  }

  pintar();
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
