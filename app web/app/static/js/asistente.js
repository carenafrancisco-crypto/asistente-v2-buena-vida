// Lo que preparo el asistente: resumen del lunes, un renglon por proveedor (abre /orders ya cargado) y notas de Tati.
(function () {
  const $ = (id) => document.getElementById(id);
  const up = (t) => String(t || "").trim().toUpperCase();
  let sucursal = "san-jorge";
  let proveedores = {}; // nombre en mayusculas -> nombre exacto de la lista de /orders (si no coincide, no se carga solo)

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  const fecha = (s) => (s ? `${s.slice(8, 10)}/${s.slice(5, 7)} ${s.slice(11, 16)}` : "");
  const cant = (i) => (i.es_frac ? `${(Math.round(i.cantidad * 10) / 10).toString().replace(".", ",")} kg` : String(+i.cantidad.toFixed(2)));

  async function cargarProveedores() {
    try {
      const r = await fetch("/api/orders/suppliers");
      if (!r.ok) return;
      for (const p of (await r.json()).suppliers) proveedores[up(p)] = p;
    } catch (e) {}
  }

  async function load() {
    $("as-status").textContent = "";
    try {
      const r = await fetch("/api/pedidos/asistente?sucursal=" + sucursal);
      if (!r.ok) throw new Error(r.status);
      render(await r.json());
    } catch (e) {
      $("as-lista").replaceChildren(el("div", "hint-row", "No se pudo leer. Recarga la pagina."));
    }
  }

  // Caja para que Tati le escriba al asistente. Vacia y Guardar = se borra.
  function cajaNota(proveedor, nota) {
    const box = el("div", "as-nota");
    const ta = el("textarea");
    ta.maxLength = 1000; ta.rows = 2;
    ta.placeholder = proveedor ? "Algo para que el asistente tenga en cuenta con este proveedor (opcional)" : "Algo para el asistente en general (opcional)";
    ta.value = nota ? nota.texto : "";
    const pie = el("div", "as-nota-pie");
    const info = el("small", "", nota ? `Guardado ${fecha(nota.actualizado)}` : "");
    const b = el("button", "btn ghost sm", "Guardar"); b.type = "button";
    b.onclick = async () => {
      b.disabled = true;
      let r;
      try {
        r = await fetch("/api/pedidos/notas", { method: "POST", headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ sucursal, proveedor, texto: ta.value }) });
      } catch (e) { info.textContent = "Sin conexion. Proba de nuevo."; b.disabled = false; return; }
      b.disabled = false;
      if (r.status === 401) { window.location.href = "/login?next=/asistente"; return; }
      if (!r.ok) { info.textContent = "No se pudo guardar. Proba de nuevo."; return; }
      const n = (await r.json()).nota;
      info.textContent = n.texto ? `Guardado ${fecha(n.actualizado)}. El asistente lo lee el lunes.` : "Borrado.";
    };
    pie.append(info, b);
    box.append(ta, pie);
    return box;
  }

  function card(p, nota) {
    const hecho = p.estado !== "borrador";
    const c = el("section", "ped-card " + (hecho ? "mandado" : "generado"));
    const head = el("div", "ped-head");
    const tit = el("div", "ped-tit");
    tit.append(el("b", "", p.proveedor));
    const pide = p.items.filter((i) => i.cantidad > 0).length;
    const cero = p.items.length - pide;
    head.append(tit, el("small", "", `${pide} ${pide === 1 ? "producto" : "productos"} para pedir${cero ? `, ${cero} que no pediria` : ""}`
      + ` - preparado ${fecha(p.creado)}${p.stock_fecha ? ` con el stock del ${fecha(p.stock_fecha).slice(0, 5)}` : ""}`));
    c.append(head);
    c.append(el("div", "as-estado" + (hecho ? " ok" : ""), hecho ? "Ya lo generaste." : "Sin revisar todavia."));
    if (p.nota) c.append(el("div", "ped-hint", "El asistente: " + p.nota));

    const lista = el("div", "ped-items"); lista.hidden = true;
    for (const i of p.items) {
      const row = el("div", "ped-item");
      const n = el("span", "n", i.producto);
      if (i.motivo) n.append(el("small", "as-motivo", i.motivo));
      if (i.duda) n.append(el("small", "as-duda", "Pregunta: " + i.duda));
      row.append(n, el("span", "q", i.cantidad > 0 ? cant(i) : "no"));
      lista.append(row);
    }
    const acc = el("div", "ped-acc");
    const ver = el("button", "btn ghost sm", "Ver productos"); ver.type = "button";
    ver.onclick = () => { lista.hidden = !lista.hidden; ver.textContent = lista.hidden ? "Ver productos" : "Ocultar"; };
    acc.append(ver);
    if (!hecho) {
      const a = el("a", "btn primary", "Abrir y revisar");
      a.href = "/orders?mode=supplier&location=" + encodeURIComponent(sucursal)
        + "&supplier=" + encodeURIComponent(proveedores[up(p.proveedor)] || p.proveedor);
      acc.append(a);
    }
    c.append(lista, acc, cajaNota(up(p.proveedor), nota));
    return c;
  }

  function render(d) {
    const notas = {};
    for (const n of d.notas) notas[n.proveedor] = n;
    const r = d.resumen;
    const partes = [];

    const res = el("div", "piloto-bar");
    if (r) {
      res.append(el("b", "", `Resumen del asistente (${fecha(r.creado)})`));
      if (r.texto) for (const linea of r.texto.split("\n")) if (linea.trim()) res.append(el("p", "as-p", linea));
    } else if (!d.preparados.length) {
      res.append(el("b", "", "Esta semana el asistente todavia no preparo nada para esta sucursal."));
    } else {
      res.append(el("b", "", "El asistente preparo estos pedidos."));
    }
    partes.push(res);

    const preguntas = [...(r ? r.preguntas : [])];
    for (const p of d.preparados) {
      if (p.estado !== "borrador") continue;
      for (const i of p.items) if (i.duda) preguntas.push(`${p.proveedor} - ${i.producto}: ${i.duda}`);
    }
    if (preguntas.length) {
      const s = el("div", "ped-sec");
      s.append(el("h2", "", `Preguntas para vos (${preguntas.length})`));
      s.append(el("p", "ped-ayuda", "Contestalas en la caja de cada proveedor, o cambiando la cantidad al revisar el pedido."));
      const ul = el("ul", "as-preg");
      for (const q of preguntas) ul.append(el("li", "", q));
      s.append(ul);
      partes.push(s);
    }

    const s = el("div", "ped-sec");
    s.append(el("h2", "", `Pedidos preparados (${d.preparados.length})`));
    if (!d.preparados.length) s.append(el("div", "pend-vacio", "Nada por aca."));
    const g = el("div", "ped-grid");
    const conCard = new Set();
    for (const p of d.preparados) { g.append(card(p, notas[up(p.proveedor)])); conCard.add(up(p.proveedor)); }
    s.append(g);
    partes.push(s);

    const salteados = (r ? r.salteados : []).filter((x) => !conCard.has(up(x.proveedor)));
    if (salteados.length) {
      const s2 = el("div", "ped-sec");
      s2.append(el("h2", "", `No los preparo (${salteados.length})`));
      const g2 = el("div", "ped-grid");
      for (const x of salteados) {
        const c = el("section", "ped-card");
        const tit = el("div", "ped-tit");
        tit.append(el("b", "", x.proveedor));
        c.append(tit, el("div", "ped-hint", x.porque || ""), cajaNota(up(x.proveedor), notas[up(x.proveedor)]));
        conCard.add(up(x.proveedor));
        g2.append(c);
      }
      s2.append(g2);
      partes.push(s2);
    }

    const s3 = el("div", "ped-sec");
    s3.append(el("h2", "", "Para el asistente en general"));
    s3.append(cajaNota("", notas[""]));
    // Notas de proveedores que esta semana no aparecen: se ven igual para poder cambiarlas o borrarlas.
    for (const n of d.notas) {
      if (!n.proveedor || conCard.has(n.proveedor)) continue;
      s3.append(el("b", "as-otra", n.proveedor), cajaNota(n.proveedor, n));
    }
    partes.push(s3);

    $("as-lista").replaceChildren(...partes);
  }

  for (const b of document.querySelectorAll("#as-suc button")) {
    b.addEventListener("click", () => {
      document.querySelectorAll("#as-suc button").forEach((x) => x.classList.toggle("on", x === b));
      sucursal = b.dataset.val;
      load();
    });
  }
  cargarProveedores().then(load);
})();
