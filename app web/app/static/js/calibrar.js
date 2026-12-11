// Calibrar frescos: una ficha por proveedor fresco (dias que se pide, hora limite, dias que llega, cuanto dura).
(function () {
  const $ = (id) => document.getElementById(id);
  const DIAS = ["Lu", "Ma", "Mi", "Ju", "Vi", "Sa", "Do"];  // 0 = lunes, como la base
  const NOMBRES = ["lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo"];
  let proveedores = [];

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  const fecha = (s) => (s ? `${s.slice(8, 10)}/${s.slice(5, 7)}` : "");
  const lista = (txt) => (txt ? txt.split(",").map(Number) : []);
  const diasTxt = (txt) => (txt ? lista(txt).map((d) => NOMBRES[d]).join(", ") : "falta");

  function botonesDias(txt) {
    const box = el("div", "cal-dias");
    const on = new Set(lista(txt));
    DIAS.forEach((d, i) => {
      const b = el("button", on.has(i) ? "on" : "", d);
      b.type = "button"; b.dataset.dia = i; b.title = NOMBRES[i];
      b.setAttribute("aria-pressed", on.has(i));
      b.onclick = () => { b.classList.toggle("on"); b.setAttribute("aria-pressed", b.classList.contains("on")); };
      box.append(b);
    });
    return box;
  }
  const elegidos = (box) => [...box.querySelectorAll("button.on")].map((b) => Number(b.dataset.dia));

  function campo(titulo, control) {
    const c = el("div", "cal-campo");
    c.append(el("label", "", titulo), control);
    return c;
  }

  function faltan(f) {
    const x = [];
    if (!f.dias_pide) x.push("que dias se pide");
    if (!f.hora_limite) x.push("hasta que hora");
    if (!f.dias_llega) x.push("que dias llega");
    if (!f.dura_dias) x.push("cuantos dias dura");
    return x;
  }

  async function mandar(url, body) {
    let r;
    try {
      r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    } catch (e) { return { error: "Sin conexion. Proba de nuevo." }; }
    if (r.status === 401) { window.location.href = "/login?next=/calibrar"; return { error: "" }; }
    if (!r.ok) {
      let msg = "No se pudo guardar. Proba de nuevo.";
      try { const d = await r.json(); if (typeof d.detail === "string") msg = d.detail; } catch (e) {}
      return { error: msg };
    }
    return r.json();
  }

  function card(f) {
    const c = el("section", "ped-card cal-card");
    const head = el("div", "ped-head");
    head.append(el("b", "", f.proveedor));
    const falta = faltan(f);
    head.append(el("small", falta.length ? "cal-falta" : "", falta.length ? "Falta: " + falta.join(", ") + "." : "Completa."));
    c.append(head);

    const pide = botonesDias(f.dias_pide);
    const hora = el("input"); hora.type = "time"; hora.value = f.hora_limite || "";
    const llega = botonesDias(f.dias_llega);
    const dura = el("input"); dura.type = "number"; dura.min = 1; dura.max = 90; dura.inputMode = "numeric";
    dura.value = f.dura_dias || ""; dura.placeholder = "falta";
    c.append(campo("Se pide", pide), campo("Hasta que hora", hora), campo("Llega", llega), campo("Cuantos dias dura", dura));

    const pie = el("div", "as-nota-pie");
    const info = el("small", "", `Ultimo cambio: ${f.por}, ${fecha(f.actualizado)}`);
    const acc = el("div", "ped-acc");
    const sacar = el("button", "link-btn", "Ya no es fresco"); sacar.type = "button";
    sacar.onclick = async () => {
      if (!window.confirm(`${f.proveedor} deja de ser fresco y vuelve a pedirse como siempre?`)) return;
      const d = await mandar("/api/frescos/sacar", { proveedor: f.proveedor });
      if (d.error !== undefined) { info.textContent = d.error; return; }
      load();
    };
    const guardar = el("button", "btn primary", "Guardar"); guardar.type = "button";
    guardar.onclick = async () => {
      const n = dura.value.trim();
      guardar.disabled = true;
      const d = await mandar("/api/frescos", {
        proveedor: f.proveedor, dias_pide: elegidos(pide), hora_limite: hora.value,
        dias_llega: elegidos(llega), dura_dias: n ? Number(n) : null,
      });
      guardar.disabled = false;
      if (d.error !== undefined) { info.textContent = d.error; return; }
      load(`${f.proveedor}: guardado.`);
    };
    acc.append(sacar, guardar);
    pie.append(info, acc);
    c.append(pie);
    return c;
  }

  function sumar(ya) {
    const s = el("div", "ped-sec");
    s.append(el("h2", "", "Sumar otro proveedor fresco"));
    const fila = el("div", "cal-sumar");
    const sel = el("select");
    sel.append(new Option("Elegi un proveedor", ""));
    for (const p of proveedores) if (!ya.has(p.toUpperCase())) sel.append(new Option(p, p));
    const b = el("button", "btn ghost", "Sumar"); b.type = "button";
    const info = el("small");
    b.onclick = async () => {
      if (!sel.value) return;
      const d = await mandar("/api/frescos", { proveedor: sel.value });
      if (d.error !== undefined) { info.textContent = d.error; return; }
      load(`${sel.value} sumado: completale los datos.`);
    };
    fila.append(sel, b, info);
    s.append(fila);
    return s;
  }

  function cambio(h) {
    const a = h.antes, d = h.despues;
    if (!d) return "dejo de ser fresco";
    if (!a) return "se sumo";
    const x = [];
    if (a.dias_pide !== d.dias_pide) x.push(`se pide: ${diasTxt(d.dias_pide)}`);
    if (a.hora_limite !== d.hora_limite) x.push(`hasta las ${d.hora_limite || "(falta)"}`);
    if (a.dias_llega !== d.dias_llega) x.push(`llega: ${diasTxt(d.dias_llega)}`);
    if (a.dura_dias !== d.dura_dias) x.push(`dura ${d.dura_dias || "(falta)"} dias`);
    return x.join("; ");
  }

  function historial(hs) {
    const s = el("details", "ped-sec cal-hist");
    s.append(el("summary", "", "Ultimos cambios"));
    const ul = el("ul", "as-preg");
    for (const h of hs) ul.append(el("li", "", `${fecha(h.cuando)} ${h.por} - ${h.proveedor}: ${cambio(h)}`));
    s.append(ul);
    return s;
  }

  async function load(aviso) {
    try {
      const r = await fetch("/api/frescos");
      if (!r.ok) throw new Error(r.status);
      const d = await r.json();
      const partes = [];
      if (aviso) partes.push(el("div", "as-estado ok", aviso));
      const g = el("div", "ped-grid");
      for (const f of d.fichas) g.append(card(f));
      if (!d.fichas.length) g.append(el("div", "pend-vacio", "No hay proveedores frescos cargados."));
      partes.push(g, sumar(new Set(d.fichas.map((f) => f.proveedor))));
      if (d.historial.length) partes.push(historial(d.historial));
      $("cal-lista").replaceChildren(...partes);
    } catch (e) {
      $("cal-lista").replaceChildren(el("div", "hint-row", "No se pudo leer. Recarga la pagina."));
    }
  }

  fetch("/api/orders/suppliers").then((r) => (r.ok ? r.json() : { suppliers: [] }))
    .then((d) => { proveedores = d.suppliers; }).catch(() => {}).finally(() => load());
})();
