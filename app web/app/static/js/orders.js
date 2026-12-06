(function () {
  const controls = document.getElementById("controls");
  const MODE = controls.dataset.mode || "weekly";
  const $ = (id) => document.getElementById(id);
  const results = $("results");
  const supSel = $("supplier-select"); // solo en el pedido a un proveedor

  let state = [];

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
      const seg = controls.querySelector(`.seg[data-group="${group}"]`);
      if (!seg || !val) continue;
      const btn = seg.querySelector(`button[data-val="${val}"]`);
      if (!btn) continue;
      seg.querySelectorAll("button").forEach((x) => x.classList.remove("on"));
      btn.classList.add("on");
    }
  }
  controls.querySelectorAll(".seg").forEach((seg) => {
    seg.querySelectorAll("button").forEach((b) => {
      b.addEventListener("click", () => {
        seg.querySelectorAll("button").forEach((x) => x.classList.remove("on"));
        b.classList.add("on");
        saveSel();
      });
    });
  });
  function segVal(group) {
    const b = controls.querySelector(`.seg[data-group="${group}"] button.on`);
    return b ? b.dataset.val : null;
  }
  restoreSel();

  async function loadSuppliers() {
    try {
      const res = await fetch("/api/orders/suppliers");
      if (!res.ok) throw new Error("HTTP " + res.status);
      const data = await res.json();
      supSel.innerHTML = '<option value="">Elegi un proveedor</option>';
      for (const p of data.suppliers) {
        const o = document.createElement("option"); o.value = p; o.textContent = p; supSel.appendChild(o);
      }
      const saved = savedSel();
      if (saved && saved.supplier && data.suppliers.includes(saved.supplier)) supSel.value = saved.supplier;
    } catch (e) {
      supSel.innerHTML = '<option value="">No se pudieron cargar los proveedores</option>';
    }
  }
  if (supSel) { supSel.addEventListener("change", saveSel); loadSuppliers(); }

  async function load() {
    const location = segVal("location");
    const week = segVal("week");
    const threshold = segVal("threshold");
    const supplier = supSel ? supSel.value : "";
    if (supSel && !supplier) {
      results.innerHTML = '<div class="empty">Elegi un proveedor de la lista.</div>';
      return;
    }
    results.innerHTML = '<div class="hint-row"><span class="spin"></span> Cargando productos...</div>';
    $("status").textContent = "";
    $("btn-gen").disabled = true;
    $("btn-top").disabled = true;
    try {
      let url = `/api/orders/review?mode=${MODE}&location=${location}&week=${week || 0}&threshold=${threshold}`;
      if (supSel) url += `&supplier=${encodeURIComponent(supplier)}`;
      const res = await fetch(url);
      if (!res.ok) throw new Error("HTTP " + res.status);
      const data = await res.json();
      render(data);
    } catch (e) {
      results.innerHTML = `<div class="empty">No se pudieron cargar los productos.<br>${e.message}</div>`;
    }
  }

  function render(data) {
    state = data.items.map((it, i) => ({
      id: i,
      origSupplier: it.supplier, supplier: it.supplier,
      altSupplier: it.alt_supplier || "", bothAvailable: !!it.both_available,
      product: it.product, sku: it.sku,
      stockReal: it.stock_real, stockRealStr: it.stock_real_str,
      esFrac: !!it.es_frac, step: it.step || (it.es_frac ? 0.5 : 1.0),
      qty: it.final_qty, origQty: it.original_qty, unitCost: it.unit_cost || 0,
      metodo: it.metodo || "", checked: true,
    }));

    results.innerHTML = "";
    const a = data.alertas;
    if (a && a.total > 0) results.appendChild(alertBar(a));

    if (state.length === 0) {
      results.appendChild(el(`<div class="empty">No hay productos para pedir con estos parametros.</div>`));
      $("status").textContent = "";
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

  function el(html) { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstChild; }

  function alertBar(a) {
    const box = el(`<div class="alert-bar"></div>`);
    box.appendChild(el(`<strong>${a.total} productos con datos incompletos</strong>`));
    box.appendChild(el(`<span>no entran a ningun pedido.</span>`));
    const chips = el(`<span class="chips"></span>`);
    chips.appendChild(el(`<span class="chip">Sin proveedor: ${a.sin_proveedor.length}</span>`));
    chips.appendChild(el(`<span class="chip">Prov. no registrado: ${a.prov_no_reg.length}</span>`));
    chips.appendChild(el(`<span class="chip">Sin stock ideal: ${a.sin_stock_ideal.length}</span>`));
    box.appendChild(chips);
    const btn = el(`<button class="link-btn">ver detalle</button>`);
    const detail = el(`<div class="alert-detail" hidden></div>`);
    if (a.sin_proveedor.length) detail.appendChild(el(`<div><b>Sin proveedor</b><div class="box">${a.sin_proveedor.join(", ")}</div></div>`));
    if (a.prov_no_reg.length) detail.appendChild(el(`<div><b>Proveedor no registrado</b><div class="box">${a.prov_no_reg.map((x) => x.join(" -> ")).join("; ")}</div></div>`));
    if (a.sin_stock_ideal.length) detail.appendChild(el(`<div><b>Sin stock ideal</b><div class="box">${a.sin_stock_ideal.join(", ")}</div></div>`));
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
    const real = el(`<div class="p-real"></div>`); real.textContent = s.stockRealStr;

    const qty = el(`<div class="p-qty"></div>`);
    const minus = el(`<button class="qbtn minus">-</button>`);
    const qin = el(`<input class="qin" type="text" inputmode="decimal" title="Toca para escribir la cantidad">`);
    const plus = el(`<button class="qbtn plus">+</button>`);
    function paint() { qin.value = fmtQty(s.qty, s.esFrac); qin.classList.toggle("changed", Math.abs(s.qty - s.origQty) > 0.01); }
    minus.addEventListener("click", () => { s.qty = Math.max(0, Math.round((s.qty - s.step) * 100) / 100); paint(); refresh(); });
    plus.addEventListener("click", () => { s.qty = Math.round((s.qty + s.step) * 100) / 100; paint(); refresh(); });
    qin.addEventListener("focus", () => { qin.value = String(s.qty); qin.select(); });
    qin.addEventListener("keydown", (e) => { if (e.key === "Enter") qin.blur(); });
    qin.addEventListener("blur", () => {
      const v = parseFloat(qin.value.replace(",", "."));
      if (!isNaN(v) && v >= 0) s.qty = Math.round(v * 100) / 100;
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
    const provChk = el(`<input type="checkbox" class="prov-check">`); provChk.checked = true;
    okwrap.appendChild(provChk);
    const caret = el(`<span class="caret">+</span>`);
    const name = el(`<span class="name"></span>`); name.textContent = g.key;
    const method = g.metodo ? el(`<span class="method">${g.metodo}</span>`) : null;
    const count = el(`<span class="count">${g.items.length} productos</span>`);
    head.append(okwrap, caret, name); if (method) head.appendChild(method); head.appendChild(count);

    const body = el(`<div class="ocard-body" hidden></div>`);
    body.appendChild(el(`<div class="prow head"><div class="p-ok">OK</div><div class="p-name">Producto</div><div class="p-real">Stock</div><div class="p-qty">A pedir</div><div class="p-prov">Proveedor</div></div>`));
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
    if (top.length) { h += `<div class="sub">Top proveedores</div>`; for (const [p, c] of top) h += `<div class="r small"><span>${p}</span><strong>${money(c)}</strong></div>`; }
    $("modal-sum").innerHTML = h;
    $("modal").hidden = false;
  }

  async function doGenerate() {
    const sel = selected();
    const payload = {
      mode: MODE, location: segVal("location"), week: segVal("week") || "",
      supplier: supSel ? supSel.value : "",
      items: sel.map((s) => ({ supplier: s.supplier, product: s.product, stock_real: s.stockReal, es_frac: s.esFrac, qty: s.qty })),
    };
    const btn = $("modal-gen"); btn.disabled = true; btn.textContent = "Generando...";
    try {
      const res = await fetch("/orders/export", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
      if (!res.ok) throw new Error("HTTP " + res.status);
      const cd = res.headers.get("Content-Disposition") || "";
      const m = cd.match(/filename="?([^"]+)"?/);
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a"); link.href = url; link.download = m ? m[1] : "pedidos.zip";
      document.body.appendChild(link); link.click(); link.remove(); URL.revokeObjectURL(url);
      $("modal").hidden = true;
    } catch (e) { alert("Error al generar: " + e.message); }
    finally { btn.disabled = false; btn.textContent = "Confirmar y generar"; }
  }

  $("search-input").addEventListener("input", applyFilter);
  $("search-clear").addEventListener("click", () => { $("search-input").value = ""; applyFilter(); });
  $("btn-load").addEventListener("click", load);
  $("btn-gen").addEventListener("click", openConfirm);
  $("modal-cancel").addEventListener("click", () => { $("modal").hidden = true; });
  $("modal-gen").addEventListener("click", doGenerate);
  $("btn-top").addEventListener("click", () => {
    const top = topSuppliers();
    let h = top.length ? "" : `<div class="r"><span>Nada tildado</span></div>`;
    for (const [p, c] of top) h += `<div class="r"><span>${p}</span><strong>${money(c)}</strong></div>`;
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
