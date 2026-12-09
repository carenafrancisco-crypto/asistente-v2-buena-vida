(function () {
  const controls = document.getElementById("controls");
  const MODE = controls.dataset.mode || "weekly";
  const $ = (id) => document.getElementById(id);
  const esc = (t) => String(t).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;", "'": "&#39;" })[c]);
  const results = $("results");
  const supSel = $("supplier-select"); // solo en el pedido a un proveedor

  let state = [];
  let loadVersion = 0;
  let baseline = null;
  let draftWritable = true;
  let draftDirty = false;
  let draftWarning = "";
  let pilotoIds = "";  // ids del borrador del piloto que esta puesto en la revision ("" = no esta)
  const draftStatus = $("draft-status");
  function draftKey(context) {
    return "buenaVida.draft.v1." + JSON.stringify([
      controls.dataset.draftUser, controls.dataset.draftPeriod, MODE,
      context.location, context.week, context.supplier, context.threshold,
    ]);
  }
  function saveDraft() {
    if (!loaded || !baseline || !draftWritable) return false;
    try {
      // Sin cambios no se guarda nada: si no, cada carga guarda y al otro dia (stock nuevo) salta el aviso.
      const edited = $("opt-stock").checked
        || state.some((s) => !s.checked || s.qty !== s.origQty || s.supplier !== s.origSupplier);
      if (!edited) {
        localStorage.removeItem(draftKey(loaded));
        draftDirty = false;
        draftStatus.textContent = "";
        $("draft-reset").hidden = true;
        return true;
      }
      localStorage.setItem(draftKey(loaded), JSON.stringify({ baseline, state, stock: $("opt-stock").checked, piloto: pilotoIds }));
      draftDirty = false;
      draftStatus.textContent = draftWarning + "Revision guardada en este navegador.";
      $("draft-reset").hidden = false;
      return true;
    } catch (e) {
      draftDirty = true;
      draftStatus.textContent = "No se pudo guardar la revision en este navegador. Mantenela abierta y proba de nuevo al editar.";
      return false;
    }
  }
  // Devuelve null si no habia revision guardada; si habia, de que borrador del piloto salio ("" = de ninguno).
  function restoreDraft() {
    draftWritable = true;
    draftWarning = "";
    try {
      const raw = localStorage.getItem(draftKey(loaded));
      if (!raw) return null;
      const draft = JSON.parse(raw);
      if (!Array.isArray(draft.state) || !Array.isArray(draft.baseline)
          || draft.state.some(s => !Number.isFinite(s.qty) || s.qty < 0 || typeof s.checked !== "boolean")) throw new Error("Invalid draft");
      const identity = s => JSON.stringify([s.sku, s.product, s.origSupplier]);
      const saved = new Map();
      for (const row of draft.state) {
        const key = identity(row);
        if (!saved.has(key)) saved.set(key, []);
        saved.get(key).push(row);
      }
      if (JSON.stringify(draft.baseline) !== JSON.stringify(baseline)) {
        draftWarning = "Los datos cambiaron. Revisa cantidades, productos y proveedores antes de generar. ";
        window.alert("La planilla o el stock cambiaron desde tu revision. Recuperamos las decisiones de los productos que siguen disponibles. Los nuevos usan la sugerencia actual. Revisa el pedido antes de generar.");
      }
      for (const row of state) {
        const previous = saved.get(identity(row))?.shift();
        if (!previous) continue;
        row.qty = previous.qty;
        row.checked = previous.checked;
        if (previous.supplier === row.origSupplier || (row.bothAvailable && previous.supplier === row.altSupplier)) row.supplier = previous.supplier;
      }
      $("opt-stock").checked = !!draft.stock;
      return draft.piloto || "";
    } catch (e) {
      draftWritable = false;
      draftStatus.textContent = "No se pudo recuperar la revision guardada. Se conserva intacta. Para descartarla, usa Empezar de nuevo.";
      $("draft-reset").hidden = false;
      return "";
    }
  }
  window.addEventListener("beforeunload", e => {
    if (draftDirty) { e.preventDefault(); e.returnValue = ""; }
  });
  window.addEventListener("storage", e => {
    if (loaded && (e.key === draftKey(loaded) || e.key === null)) {
      draftWritable = false;
      draftDirty = true;
      draftStatus.textContent = "Otra pestana cambio esta revision. Recarga para recuperar esa version antes de seguir editando.";
    }
  });

  const money = (n) => "$" + Math.round(n).toLocaleString("es-AR");
  function fmtQty(v, frac) {
    if (frac) return (Math.round(v * 10) / 10).toFixed(1).replace(/\.0$/, "") + " kg";
    let s = (Math.round(v * 100) / 100).toFixed(2).replace(/0+$/, "").replace(/\.$/, "");
    return s === "" || s === "-0" ? "0" : s;
  }

  // Segmented controls + recordar ultima seleccion
  const SEL_KEY = "buenaVida.orders." + MODE + ".seleccion";
  function saveSel() {
    try {
      localStorage.setItem(SEL_KEY, JSON.stringify({
        location: segVal("location"), week: segVal("week"), threshold: segVal("threshold"),
        supplier: supSel ? supSel.value : null,
      }));
    } catch (e) { /* localStorage bloqueado: seguimos sin recordar */ }
  }
  function savedSel() {
    try { return JSON.parse(localStorage.getItem(SEL_KEY)); } catch (e) { return null; }
  }
  function restoreSel() {
    const saved = savedSel();
    if (!saved) return;
    for (const [group, val] of Object.entries(saved)) {
      if (group === "week") continue;  // la semana arranca siempre en la de hoy, como en la compu
      const seg = controls.querySelector(`.seg[data-group="${group}"]`);
      if (!seg || !val) continue;
      const btn = seg.querySelector(`button[data-val="${val}"]`);
      if (!btn) continue;
      seg.querySelectorAll("button").forEach((x) => x.classList.remove("on"));
      btn.classList.add("on");
    }
  }
  // Lo que se uso para cargar la lista: Generar usa esto, nunca lo que este marcado despues.
  let loaded = null;
  function changeOk() {
    if (!loaded || !draftDirty) return true;
    return window.confirm("La revision tiene cambios sin guardar. Cambiar la lista puede perderlos. Continuar?");
  }
  controls.querySelectorAll(".seg").forEach((seg) => {
    seg.querySelectorAll("button").forEach((b) => {
      b.addEventListener("click", () => {
        if (b.classList.contains("on") || !changeOk()) return;
        seg.querySelectorAll("button").forEach((x) => x.classList.remove("on"));
        b.classList.add("on");
        saveSel();
        if (loaded) load();
      });
    });
  });
  function segVal(group) {
    const b = controls.querySelector(`.seg[data-group="${group}"] button.on`);
    return b ? b.dataset.val : null;
  }
  restoreSel();
  // Viene del recuadro "proveedor puntual" del extraordinario: sucursal y proveedor por URL.
  const urlParams = new URLSearchParams(window.location.search);
  const urlLoc = urlParams.get("location");
  const urlLocBtn = urlLoc && controls.querySelector(`.seg[data-group="location"] button[data-val="${urlLoc}"]`);
  if (urlLocBtn) {
    controls.querySelectorAll('.seg[data-group="location"] button').forEach((x) => x.classList.remove("on"));
    urlLocBtn.classList.add("on");
  }

  async function loadSuppliers(sel, preferred) {
    try {
      const res = await fetch("/api/orders/suppliers");
      if (!res.ok) throw new Error("HTTP " + res.status);
      const data = await res.json();
      sel.innerHTML = '<option value="">Elegi un proveedor</option>';
      for (const p of data.suppliers) {
        const o = document.createElement("option"); o.value = p; o.textContent = p; sel.appendChild(o);
      }
      if (preferred && data.suppliers.includes(preferred)) sel.value = preferred;
    } catch (e) {
      sel.innerHTML = '<option value="">No se pudieron cargar los proveedores</option>';
    }
  }
  if (supSel) {
    let prevSup = "";
    supSel.addEventListener("focus", () => { prevSup = supSel.value; });
    supSel.addEventListener("change", () => {
      if (!changeOk()) { supSel.value = prevSup; return; }
      saveSel();
      if (loaded) load();
    });
    const urlSup = urlParams.get("supplier");
    const saved = savedSel();
    loadSuppliers(supSel, urlSup || (saved && saved.supplier)).then(() => {
      if (urlSup && supSel.value === urlSup) { saveSel(); load(); }
    });
  }

  const puntSel = $("puntual-select"); // solo en el extraordinario
  if (puntSel) {
    loadSuppliers(puntSel, null);
    $("btn-puntual").addEventListener("click", () => {
      if (!puntSel.value) { puntSel.focus(); return; }
      window.location.href = "/orders?mode=supplier&location=" + encodeURIComponent(segVal("location"))
        + "&supplier=" + encodeURIComponent(puntSel.value);
    });
  }

  async function load() {
    const requestVersion = ++loadVersion;
    const location = segVal("location");
    const week = segVal("week");
    const threshold = segVal("threshold");
    const supplier = supSel ? supSel.value : "";
    if (supSel && !supplier) {
      loaded = null; state = []; baseline = null;
      $("btn-gen").disabled = true;
      $("btn-top").disabled = true;
      results.innerHTML = '<div class="empty">Elegi un proveedor de la lista.</div>';
      return;
    }
    const version = requestVersion;
    loaded = null; state = []; baseline = null;
    draftStatus.textContent = "";
    $("draft-reset").hidden = true;
    results.innerHTML = '<div class="hint-row"><span class="spin"></span> Cargando productos...</div>';
    $("status").textContent = "";
    $("btn-gen").disabled = true;
    $("btn-top").disabled = true;
    // Lo que preparo el piloto el lunes, de esta sucursal: en el semanal el de esta semana, por proveedor el de
    // ese proveedor (Tati arma de a un proveedor). Si falla, sin borrador.
    const up = (t) => String(t || "").trim().toUpperCase();
    const borrP = fetch("/api/pedidos/borradores?sucursal=" + encodeURIComponent(location))
      .then((r) => (r.ok ? r.json() : {}))
      .then((d) => (d.pedidos || []).filter((p) => (supSel ? up(p.proveedor) === up(supplier) : p.semana === String(week || ""))))
      .catch(() => []);
    try {
      let url = `/api/orders/review?mode=${MODE}&location=${location}&week=${week || 0}&threshold=${threshold}`;
      if (supSel) url += `&supplier=${encodeURIComponent(supplier)}`;
      const res = await fetch(url);
      if (!res.ok) throw new Error("HTTP " + res.status);
      const data = await res.json();
      const borr = await borrP;
      if (version !== loadVersion) return;
      loaded = { location, week: week || "", supplier, threshold };
      draftDirty = false;
      render(data, borr);
    } catch (e) {
      if (version !== loadVersion) return;
      results.innerHTML = '<div class="empty">No se pudo leer la planilla. Proba de nuevo en un minuto.</div>';
    }
  }

  function render(data, borr = []) {
    state = data.items.map((it, i) => ({
      id: i,
      origSupplier: it.supplier, supplier: it.supplier,
      altSupplier: it.alt_supplier || "", bothAvailable: !!it.both_available, secondSupplier: it.second_supplier || "",
      product: it.product, sku: it.sku,
      stockReal: it.stock_real, stockRealStr: it.stock_real_str, stockIdeal: it.stock_ideal,
      esFrac: !!it.es_frac, step: it.step || (it.es_frac ? 0.5 : 1.0),
      qty: it.final_qty, origQty: it.original_qty, unitCost: it.unit_cost || 0,
      metodo: it.metodo || "", checked: true,
    }));

    baseline = JSON.parse(JSON.stringify(state));
    pilotoIds = "";
    const guardada = restoreDraft();
    results.innerHTML = "";
    if (borr.length) results.appendChild(pilotoBar(borr, guardada));
    const a = data.alertas;
    if (a && (a.total > 0 || (a.sin_dux || []).length)) results.appendChild(alertBar(a));
    faltoBar(loaded.location);

    if (state.length === 0) {
      results.appendChild(el(`<div class="empty">No hay nada para pedir en esta sucursal y semana.</div>`));
      $("status").textContent = "";
      saveDraft();
      return;
    }

    // group by supplier, preserve order
    const groups = []; const gi = {};
    for (const s of state) {
      if (!(s.origSupplier in gi)) { gi[s.origSupplier] = groups.length; groups.push({ key: s.origSupplier, metodo: s.metodo, items: [] }); }
      groups[gi[s.origSupplier]].items.push(s);
    }
    for (const g of groups) results.appendChild(cardNode(g));
    if (groups.length === 1) {  // un solo proveedor: abierto de entrada
      results.querySelector(".ocard-body").removeAttribute("hidden");
      results.querySelector(".caret").textContent = "-";
    }

    $("search-row").hidden = false;
    $("edit-note").hidden = false;
    $("search-input").value = "";
    applyFilter();

    $("btn-gen").disabled = false;
    $("btn-top").disabled = false;
    $("status").textContent = `${state.length} productos - ${groups.length} proveedores`;
    refresh();
  }

  function normTxt(s) { return s.toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, ""); }
  function applyFilter() {
    const q = normTxt($("search-input").value.trim());
    let shown = 0;
    results.querySelectorAll(".ocard").forEach((card) => {
      let any = 0;
      card.querySelectorAll(".prow:not(.head)").forEach((row) => {
        const name = row.querySelector(".p-name").textContent;
        const match = !q || normTxt(name).includes(q);
        row.toggleAttribute("hidden", !match);
        if (match) any++;
      });
      card.toggleAttribute("hidden", any === 0);
      if (q && any) {
        card.querySelector(".ocard-body").removeAttribute("hidden");
        card.querySelector(".caret").textContent = "-";
      }
      shown += any;
    });
    $("search-count").textContent = q ? `${shown} coinciden` : "";
    $("search-clear").hidden = !q;
  }

  // Aviso "falto la vez pasada": solo informa, no suma cantidades (la cuenta ya lo vuelve a pedir si no esta).
  async function faltoBar(location) {
    try {
      const r = await fetch("/api/pedidos/faltaron?sucursal=" + encodeURIComponent(location));
      if (!r.ok) return;
      const items = (await r.json()).items;
      if (!items.length || !loaded || loaded.location !== location) return;
      const bar = el(`<div class="falto-bar"><strong>Falto la vez pasada:</strong> <span></span><small>Es un aviso: la cantidad la decidis vos.</small></div>`);
      bar.querySelector("span").textContent = items.map((i) => `${i.producto} (${i.proveedor})`).join(", ");
      results.prepend(bar);
    } catch (e) { /* sin aviso */ }
  }

  // El piloto dejo el pedido preparado: cantidades y el porque de cada cosa. Tati cambia lo que quiera y genera.
  // Lo que el piloto no nombra queda como lo calcula la app. Si Tati ya tenia su revision guardada, manda la de ella.
  function pilotoBar(borr, guardada) {
    const ids = borr.map((p) => p.id).join(",");
    const noKey = "buenaVida.pilotoNo." + ids;
    let no = false;
    try { no = !!localStorage.getItem(noKey); } catch (e) {}
    const aplicar = !no && (guardada === null || guardada === ids);  // esta puesto lo del piloto
    const poner = !no && guardada === null;  // si la revision guardada ya salio del piloto, trae los cambios de Tati
    const up = (t) => String(t || "").trim().toUpperCase();
    const dudas = [];
    for (const p of borr) {
      if (p.nota) dudas.push(`${p.proveedor}: ${p.nota}`);
      for (const it of p.items) {
        const filas = state.filter((s) => (it.sku ? s.sku === it.sku : s.product === it.producto));
        const row = filas.find((s) => up(s.origSupplier) === up(p.proveedor)) || filas[0];
        if (!row) {
          dudas.push(`${it.producto} (${p.proveedor}) no esta en la lista de la app`
            + (it.cantidad > 0 ? `: el asistente pediria ${fmtQty(it.cantidad, !!it.es_frac)}` : "")
            + (it.motivo ? `. ${it.motivo}` : "") + (it.duda ? `. ${it.duda}` : ""));
          continue;
        }
        row.motivo = it.motivo || "";
        row.duda = it.duda || "";
        if (it.duda) dudas.push(`${row.product} (${p.proveedor}): ${it.duda}`);
        if (poner) { row.qty = it.cantidad; row.checked = it.cantidad > 0; }
      }
    }
    if (aplicar) pilotoIds = ids;
    const f = (t) => (t ? `${t.slice(8, 10)}/${t.slice(5, 7)} ${t.slice(11, 16)}` : "");
    const bar = el(`<div class="piloto-bar"><strong></strong><span></span><ul></ul><div class="piloto-acc"></div></div>`);
    bar.querySelector("strong").textContent = `El asistente preparo este pedido el ${f(borr[0].creado)}`
      + (borr[0].stock_fecha ? ` (stock del ${f(borr[0].stock_fecha)})` : "") + (borr.length > 1 ? ` - ${borr.length} proveedores.` : ".");
    bar.querySelector("span").textContent = aplicar
      ? " Las cantidades ya estan puestas y abajo de cada producto dice por que. Cambia lo que quieras y genera."
      : no ? " No lo estas usando: ves la cuenta de la app."
        : " Tenes tu propia revision guardada: abajo de cada producto dice que penso el asistente.";
    const ul = bar.querySelector("ul");
    if (dudas.length) {
      const li = el(`<li class="tit">Para que decidas vos:</li>`); ul.appendChild(li);
      for (const d of dudas) { const x = document.createElement("li"); x.textContent = d; ul.appendChild(x); }
    } else ul.remove();
    const btn = el(`<button class="link-btn"></button>`);
    btn.textContent = aplicar ? "No usarlo (volver a la cuenta de la app)" : "Usar lo que preparo el asistente";
    btn.addEventListener("click", () => {
      if (!window.confirm(aplicar ? "Volver a la cuenta de la app, sin lo del asistente?" : "Poner las cantidades del asistente? Se pierde tu revision guardada.")) return;
      try {
        if (aplicar) localStorage.setItem(noKey, "1"); else localStorage.removeItem(noKey);
        localStorage.removeItem(draftKey(loaded));
      } catch (e) {}
      draftDirty = false;
      load();
    });
    bar.querySelector(".piloto-acc").appendChild(btn);
    return bar;
  }

  // Despues de generar: queda guardado para "Pedidos en camino". Si falla, el pedido ya se bajo igual.
  async function guardarGenerado(sel, context) {
    try {
      const res = await fetch("/api/pedidos/generados", {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          mode: MODE, location: context.location, week: context.week, stock_fecha: controls.dataset.stock || "",
          items: sel.map((s) => ({ supplier: s.supplier, product: s.product, sku: s.sku || "", qty: s.qty,
            original_qty: s.origQty, alt_supplier: s.supplier === s.origSupplier ? (s.altSupplier || s.secondSupplier) : s.origSupplier,
            es_frac: s.esFrac, stock_real: s.stockReal, stock_ideal: s.stockIdeal })),
        }),
      });
      $("status").textContent = res.ok
        ? "Pedido guardado. Cuando lo mandes, toca \"Lo mande\" en Pedidos en camino."
        : "El pedido se bajo, pero no quedo guardado en Pedidos en camino.";
    } catch (e) {
      $("status").textContent = "El pedido se bajo, pero no quedo guardado en Pedidos en camino.";
    }
  }

  function el(html) { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstChild; }

  function alertBar(a) {
    const box = el(`<div class="alert-bar"></div>`);
    const sinDux = a.sin_dux || [];
    box.appendChild(el(`<strong>Hay productos que no entran al pedido</strong>`));
    box.appendChild(el(`<span>porque les falta algo en la planilla.</span>`));
    const chips = el(`<span class="chips"></span>`);
    if (a.sin_proveedor.length) chips.appendChild(el(`<span class="chip">No tienen proveedor: ${a.sin_proveedor.length}</span>`));
    if (a.prov_no_reg.length) chips.appendChild(el(`<span class="chip">Su proveedor no esta en la lista de proveedores: ${a.prov_no_reg.length}</span>`));
    if (a.sin_stock_ideal.length) chips.appendChild(el(`<span class="chip">Falta cuanto tener: ${a.sin_stock_ideal.length}</span>`));
    if (sinDux.length) chips.appendChild(el(`<span class="chip">Su codigo no esta en Dux: ${sinDux.length}</span>`));
    box.appendChild(chips);
    const btn = el(`<button class="link-btn">ver cuales</button>`);
    const detail = el(`<div class="alert-detail" hidden></div>`);
    const lista = (titulo, cosas) => { const d = el(`<div><b></b><div class="box"></div></div>`); d.querySelector("b").textContent = titulo; d.querySelector(".box").textContent = cosas; return d; };
    if (a.sin_proveedor.length) detail.appendChild(lista("No tienen proveedor", a.sin_proveedor.join(", ")));
    if (a.prov_no_reg.length) detail.appendChild(lista("Su proveedor no esta en la lista de proveedores", a.prov_no_reg.map((x) => x.join(" -> ")).join("; ")));
    if (a.sin_stock_ideal.length) detail.appendChild(lista("Falta cuanto tener", a.sin_stock_ideal.join(", ")));
    if (sinDux.length) detail.appendChild(lista("Su codigo no esta en Dux (puede estar mal escrito o el producto se dio de baja)", sinDux.join(", ")));
    btn.addEventListener("click", () => { detail.hidden = !detail.hidden; });
    box.appendChild(btn); box.appendChild(detail);
    return box;
  }

  function rowNode(s) {
    const row = el(`<div class="prow"></div>`);
    if (!s.checked) row.classList.add("off");
    const ok = el(`<div class="p-ok"></div>`);
    const chk = el(`<input type="checkbox" class="p-check">`); chk.checked = s.checked;
    chk.addEventListener("change", () => { s.checked = chk.checked; row.classList.toggle("off", !s.checked); syncProvHead(row); refresh(); });
    ok.appendChild(chk);

    const name = el(`<div class="p-name"></div>`);
    name.textContent = s.esFrac ? s.product.replace(/x\s*100\s*g/i, "").trim() : s.product;
    if (s.motivo || s.duda) {
      const why = el(`<small class="p-why"></small>`);
      why.textContent = "Asistente: " + [s.motivo, s.duda].filter(Boolean).join(". ");
      name.appendChild(why);
    }
    const real = el(`<div class="p-real"></div>`);
    real.textContent = s.stockIdeal != null ? `${s.stockRealStr} de ${fmtQty(s.stockIdeal, s.esFrac)}` : s.stockRealStr;

    const qty = el(`<div class="p-qty"></div>`);
    const minus = el(`<button class="qbtn minus">-</button>`);
    const qin = el(`<input class="qin" type="text" inputmode="decimal" title="Toca para escribir la cantidad">`);
    const plus = el(`<button class="qbtn plus">+</button>`);
    function paint() { qin.value = fmtQty(s.qty, s.esFrac); qin.classList.toggle("changed", Math.abs(s.qty - s.origQty) > 0.01); }
    minus.addEventListener("click", () => { s.qty = Math.max(0, Math.round((s.qty - s.step) * 100) / 100); paint(); refresh(); });
    plus.addEventListener("click", () => { s.qty = Math.round((s.qty + s.step) * 100) / 100; paint(); refresh(); });
    qin.addEventListener("focus", () => { qin.value = String(s.qty); qin.select(); });
    qin.addEventListener("keydown", (e) => { if (e.key === "Enter") qin.blur(); });
    qin.addEventListener("input", () => {
      const value = Number(qin.value.replace(",", "."));
      if (qin.value.trim() && Number.isFinite(value) && value >= 0) { s.qty = Math.round(value * 100) / 100; refresh(); }
    });
    qin.addEventListener("blur", () => {
      const v = parseFloat(qin.value.replace(",", "."));
      if (Number.isFinite(v) && v >= 0) s.qty = Math.round(v * 100) / 100;
      paint(); refresh();
    });
    paint(); qty.append(minus, qin, plus);

    const prov = el(`<div class="p-prov"></div>`);
    if (s.bothAvailable && s.altSupplier) {
      const lbl = el(`<span class="prov-lbl"></span>`); lbl.textContent = s.supplier;
      const tgl = el(`<button class="prov-toggle"></button>`); tgl.textContent = "> " + s.altSupplier.slice(0, 14);
      tgl.addEventListener("click", () => {
        s.supplier = (s.supplier === s.origSupplier) ? s.altSupplier : s.origSupplier;
        lbl.textContent = s.supplier; lbl.classList.toggle("changed", s.supplier !== s.origSupplier); refresh();
      });
      prov.append(lbl, tgl);
    } else { prov.classList.add("mut"); prov.textContent = s.supplier; }

    row.append(ok, name, real, qty, prov);
    row._s = s; // para que los botones masivos toquen solo filas visibles
    return row;
  }

  function cardNode(g) {
    const card = el(`<section class="ocard"></section>`);
    const head = el(`<div class="ocard-head"></div>`);
    const okwrap = el(`<div class="p-ok"></div>`);
    const provChk = el(`<input type="checkbox" class="prov-check">`); provChk.checked = g.items.some(s => s.checked);
    okwrap.appendChild(provChk);
    const caret = el(`<span class="caret">+</span>`);
    const name = el(`<span class="name"></span>`); name.textContent = g.key;
    const method = g.metodo ? el(`<span class="method">${g.metodo}</span>`) : null;
    const count = el(`<span class="count">${g.items.length} productos</span>`);
    head.append(okwrap, caret, name); if (method) head.appendChild(method); head.appendChild(count);

    const body = el(`<div class="ocard-body" hidden></div>`);
    body.appendChild(el(`<div class="prow head"><div class="p-ok">OK</div><div class="p-name">Producto</div><div class="p-real">Hay / ideal</div><div class="p-qty">A pedir</div><div class="p-prov">Proveedor</div></div>`));
    for (const s of g.items) body.appendChild(rowNode(s));
    const foot = el(`<div class="ocard-foot"></div>`);
    const bAll = el(`<button class="link-btn">Marcar todos</button>`);
    const bNone = el(`<button class="link-btn" style="color:var(--warn)">Desmarcar todos</button>`);
    bAll.addEventListener("click", (e) => { e.stopPropagation(); setAll(g, card, provChk, true); });
    bNone.addEventListener("click", (e) => { e.stopPropagation(); setAll(g, card, provChk, false); });
    foot.append(bAll, bNone); body.appendChild(foot);

    function toggle() { const h = body.hasAttribute("hidden"); if (h) { body.removeAttribute("hidden"); caret.textContent = "-"; } else { body.setAttribute("hidden", ""); caret.textContent = "+"; } }
    head.addEventListener("click", (e) => { if (e.target === provChk) return; toggle(); });
    provChk.addEventListener("click", (e) => e.stopPropagation());
    provChk.addEventListener("change", () => {
      setVisible(card, provChk.checked);
      refresh();
    });
    card._provChk = provChk;
    card.append(head, body);
    return card;
  }

  // Toca SOLO las filas visibles (respeta el filtro del buscador)
  function setVisible(card, val) {
    card.querySelectorAll(".prow:not(.head):not([hidden])").forEach((row) => {
      if (!row._s) return;
      row._s.checked = val;
      row.querySelector(".p-check").checked = val;
      row.classList.toggle("off", !val);
    });
    if (card._provChk) card._provChk.checked = val;
  }

  function setAll(g, card, provChk, val) {
    setVisible(card, val);
    refresh();
  }

  function syncProvHead(row) {
    const card = row.closest(".ocard"); if (!card || !card._provChk) return;
    const all = card.querySelectorAll(".p-check");
    const anyOn = Array.from(all).some((c) => c.checked);
    card._provChk.checked = anyOn;
  }

  function selected() { return state.filter((s) => s.checked && s.qty > 0); }
  function refresh() {
    draftDirty = true;
    saveDraft();
    const sel = selected();
    $("m-prod").textContent = sel.length;
    $("m-sup").textContent = new Set(sel.map((s) => s.supplier)).size;
    $("m-cost").textContent = money(sel.reduce((a, s) => a + s.qty * s.unitCost, 0));
  }
  function topSuppliers() {
    const by = {}; for (const s of selected()) by[s.supplier] = (by[s.supplier] || 0) + s.qty * s.unitCost;
    return Object.entries(by).sort((a, b) => b[1] - a[1]);
  }

  function openConfirm() {
    const sel = selected();
    if (!sel.length) { alert("No hay productos tildados."); return; }
    const sup = new Set(sel.map((s) => s.supplier));
    const cost = sel.reduce((a, s) => a + s.qty * s.unitCost, 0);
    const top = topSuppliers().slice(0, 5);
    let h = `<div class="r"><span>Proveedores</span><strong>${sup.size}</strong></div>`;
    h += `<div class="r"><span>Productos</span><strong>${sel.length}</strong></div>`;
    h += `<div class="r"><span>Costo estimado</span><strong>${cost > 0 ? money(cost) : "Sin datos"}</strong></div>`;
    if (top.length) { h += `<div class="sub">Top proveedores</div>`; for (const [p, c] of top) h += `<div class="r small"><span>${esc(p)}</span><strong>${money(c)}</strong></div>`; }
    $("modal-sum").innerHTML = h;
    $("modal").hidden = false;
  }

  async function doGenerate() {
    if (!loaded) return;
    const context = { ...loaded };
    const sel = selected().map(row => ({ ...row }));
    const payload = {
      mode: MODE, location: loaded.location, week: loaded.week,
      supplier: loaded.supplier,
      include_stock_real: $("opt-stock").checked,
      items: sel.map((s) => ({ supplier: s.supplier, product: s.product, sku: s.sku || "", stock_real: s.stockReal, es_frac: s.esFrac, qty: s.qty })),
    };
    const btn = $("modal-gen"); btn.disabled = true; btn.textContent = "Generando...";
    try {
      const res = await fetch("/orders/export", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      if (res.status === 401) { alert("Se cerro la sesion. Volve a entrar y genera de nuevo."); window.location.href = "/login?next=" + encodeURIComponent(window.location.pathname + window.location.search); return; }
      if (!res.ok) throw new Error("HTTP " + res.status);
      const cd = res.headers.get("Content-Disposition") || "";
      const m = cd.match(/filename="?([^"]+)"?/);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a"); link.href = url; link.download = m ? m[1] : "pedidos.zip";
      document.body.appendChild(link); link.click(); link.remove(); URL.revokeObjectURL(url);
      $("modal").hidden = true;
      // Ya generado: la revision no se recupera mas (y no se acumulan borradores viejos).
      try { localStorage.removeItem(draftKey(context)); } catch (e) {}
      if (loaded && draftKey(loaded) === draftKey(context)) {
        draftDirty = false; draftStatus.textContent = ""; $("draft-reset").hidden = true;
      }
      await guardarGenerado(sel, context);
      const aviso = res.headers.get("X-Planillas");
      if (aviso) $("status").textContent += " " + aviso;
    } catch (e) { alert("No se pudo armar el pedido. Proba de nuevo."); }
    finally { btn.disabled = false; btn.textContent = "Confirmar y generar"; }
  }

  $("search-input").addEventListener("input", applyFilter);
  $("search-clear").addEventListener("click", () => { $("search-input").value = ""; applyFilter(); });
  $("btn-load").addEventListener("click", () => { if (changeOk()) load(); });
  $("opt-stock").addEventListener("change", () => { draftDirty = true; saveDraft(); });
  $("draft-reset").addEventListener("click", () => {
    if (!loaded || !window.confirm("Descartar esta revision y volver a las sugerencias actuales?")) return;
    try {
      localStorage.removeItem(draftKey(loaded));
      draftDirty = false;
      load();
    } catch (e) { draftStatus.textContent = "No se pudo descartar la revision guardada."; }
  });
  $("btn-gen").addEventListener("click", openConfirm);
  $("modal-cancel").addEventListener("click", () => { $("modal").hidden = true; });
  $("modal-gen").addEventListener("click", doGenerate);
  $("btn-top").addEventListener("click", () => {
    const top = topSuppliers();
    let h = top.length ? "" : `<div class="r"><span>Nada tildado</span></div>`;
    for (const [p, c] of top) h += `<div class="r"><span>${esc(p)}</span><strong>${money(c)}</strong></div>`;
    $("top-sum").innerHTML = h; $("top-modal").hidden = false;
  });
  $("top-close").addEventListener("click", () => { $("top-modal").hidden = true; });

  // Cartel de stock: si esta viejo, se actualiza desde aca y despues se recarga el pedido.
  var banner = document.getElementById("stock-banner");
  if (banner) {
    var stockText = document.getElementById("stock-text");
    var stockBtn = document.getElementById("stock-update");
    function esperarActualizacion() {
      banner.className = "stock-banner old";
      stockText.textContent = "Se esta actualizando el stock de Dux. Tarda unos 8 minutos: cuando termine, el pedido se recarga solo.";
      if (stockBtn) stockBtn.hidden = true;
      fetch("/api/sync/status").then(function (r) { return r.json(); }).then(function (st) {
        if (st.running) { setTimeout(esperarActualizacion, 4000); return; }
        fetch("/api/sync/freshness").then(function (r) { return r.json(); }).then(function (f) {
          if (st.last_error || f.old) {
            stockText.textContent = "No se pudo actualizar el stock" + (st.last_error ? ": " + st.last_error : ".") + " Proba de nuevo o avisale a Francisco.";
            if (stockBtn) stockBtn.hidden = false;
          } else {
            banner.className = "stock-banner ok";
            stockText.textContent = "Listo: stock de Dux actualizado " + f.last_text + ".";
            load();
          }
        });
      }).catch(function () { setTimeout(esperarActualizacion, 6000); });
    }
    if (stockBtn) stockBtn.addEventListener("click", function () {
      stockBtn.disabled = true;
      fetch("/api/sync/run", { method: "POST" }).then(function () { stockBtn.disabled = false; esperarActualizacion(); });
    });
    if (/actualizando/i.test(stockText.textContent)) esperarActualizacion();
  }
})();
