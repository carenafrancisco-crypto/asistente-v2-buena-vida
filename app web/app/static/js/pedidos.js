// Pedidos en camino: generado -> "Lo mande" -> "Llego" (marcando lo que no vino).
(function () {
  const SUC = { "san-jorge": "San Jorge", "el-trebol": "El Trebol" };
  const $ = (id) => document.getElementById(id);
  let sucursal = "";

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  const fecha = (s) => (s ? `${s.slice(8, 10)}/${s.slice(5, 7)} ${s.slice(11, 16)}` : "");
  function dias(s) {
    const d = Math.floor((Date.now() - new Date(s.replace(" ", "T")).getTime()) / 86400000);
    return d <= 0 ? "hoy" : d === 1 ? "hace 1 dia" : `hace ${d} dias`;
  }
  const cant = (i) => (i.es_frac ? `${(Math.round(i.cantidad * 10) / 10).toString().replace(".", ",")} kg` : String(+i.cantidad.toFixed(2)));

  async function load() {
    try {
      const r = await fetch("/api/pedidos" + (sucursal ? "?sucursal=" + sucursal : ""));
      if (!r.ok) throw new Error(r.status);
      render(await r.json());
    } catch (e) {
      $("ped-lista").replaceChildren(el("div", "hint-row", "No se pudo leer la lista. Recarga la pagina."));
    }
  }

  async function post(url, body) {
    const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
    if (r.status === 401) { window.location.href = "/login?next=/pedidos"; return null; }
    if (!r.ok) { $("ped-status").textContent = "No se pudo guardar. Proba de nuevo."; return null; }
    return r.json();
  }

  function card(p, tipo) {
    const c = el("section", "ped-card " + tipo);
    const head = el("div", "ped-head");
    const tit = el("div", "ped-tit");
    tit.append(el("b", "", p.proveedor), el("span", "", ` ${SUC[p.sucursal] || p.sucursal}`));
    const info = tipo === "generado" ? `generado ${fecha(p.creado)}`
      : tipo === "mandado" ? `mandado ${dias(p.mandado)} (${fecha(p.mandado)})`
      : `llego ${fecha(p.llego)}`;
    const faltaron = p.items.filter((i) => i.falto).length;
    head.append(tit, el("small", "", `${p.items.length} productos - ${info}${faltaron ? ` - faltaron ${faltaron}` : ""}`));
    c.append(head);

    const lista = el("div", "ped-items");
    lista.hidden = tipo !== "mandado";
    for (const i of p.items) {
      const row = el(tipo === "mandado" ? "label" : "div", "ped-item" + (i.falto ? " falto" : ""));
      if (tipo === "mandado") {
        const chk = el("input"); chk.type = "checkbox"; chk.value = i.id; chk.className = "no-vino";
        row.append(chk);
      }
      row.append(el("span", "n", i.producto), el("span", "q", cant(i)));
      lista.append(row);
    }

    const acc = el("div", "ped-acc");
    const ver = el("button", "btn ghost sm", lista.hidden ? "Ver productos" : "Ocultar");
    ver.type = "button";
    ver.onclick = () => { lista.hidden = !lista.hidden; ver.textContent = lista.hidden ? "Ver productos" : "Ocultar"; };
    acc.append(ver);
    if (tipo === "generado") {
      const b = el("button", "btn primary", "Lo mande"); b.type = "button";
      b.onclick = async () => { b.disabled = true; if (await post(`/api/pedidos/${p.id}/mandado`)) load(); else b.disabled = false; };
      const no = el("button", "btn ghost sm", "No lo mande"); no.type = "button";
      no.onclick = async () => { no.disabled = true; if (await post(`/api/pedidos/${p.id}/descartar`)) load(); else no.disabled = false; };
      acc.append(no, b);
    } else if (tipo === "mandado") {
      lista.prepend(el("div", "ped-hint", "Cuando llegue, tilda lo que NO vino y toca Llego."));
      const b = el("button", "btn primary", "Llego"); b.type = "button";
      b.onclick = async () => {
        b.disabled = true;
        const faltaron = [...lista.querySelectorAll(".no-vino:checked")].map((x) => +x.value);
        const r = await post(`/api/pedidos/${p.id}/llego`, { faltaron });
        if (!r) { b.disabled = false; return; }
        const n = (r.pendientes || []).length;
        $("ped-status").textContent = faltaron.length
          ? `Guardado. ${n ? `${n} van a Pendientes para pedirselos al segundo proveedor.` : "No tienen segundo proveedor: quedan anotados para el proximo pedido."}`
          : "Guardado: llego todo.";
        load();
      };
      acc.append(b);
    }
    c.append(lista, acc);
    return c;
  }

  function seccion(titulo, ayuda, pedidos, tipo) {
    const s = el("div", "ped-sec");
    s.append(el("h2", "", `${titulo} (${pedidos.length})`));
    if (ayuda) s.append(el("p", "ped-ayuda", ayuda));
    if (!pedidos.length) s.append(el("div", "pend-vacio", "Nada por aca."));
    const g = el("div", "ped-grid");
    for (const p of pedidos) g.append(card(p, tipo));
    s.append(g);
    return s;
  }

  function render(d) {
    $("ped-lista").replaceChildren(
      seccion("Generados, falta mandarlos", "Toca Lo mande cuando lo mandaste. Si no lo vas a mandar, No lo mande.", d.generados, "generado"),
      seccion("En camino", "", d.mandados, "mandado"),
      seccion("Llegaron (ultimas 2 semanas)", "", d.llegados, "llego"),
    );
  }

  for (const b of document.querySelectorAll("#ped-suc button")) {
    b.addEventListener("click", () => {
      document.querySelectorAll("#ped-suc button").forEach((x) => x.classList.toggle("on", x === b));
      sucursal = b.dataset.val;
      load();
    });
  }
  load();
})();
