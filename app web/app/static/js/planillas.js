// Unir nuestros productos con los renglones de la planilla del distribuidor. Solo se guarda lo que la persona elige.
(function () {
  const NOMBRE = { TAHONA: "Tahona", VITALIA: "Vitalia" };
  const $ = (id) => document.getElementById(id);
  let prov = "TAHONA";
  let datos = null;

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }
  const sinAcento = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const renglon = (p) => `${p.descripcion} ${p.presentacion || ""}`.trim();

  async function load() {
    $("pl-lista").replaceChildren(el("div", "hint-row", "Cargando..."));
    try {
      const r = await fetch("/api/planillas/" + prov);
      if (!r.ok) throw new Error(r.status);
      datos = await r.json();
      render();
    } catch (e) {
      $("pl-lista").replaceChildren(el("div", "hint-row", "No se pudo leer. Recarga la pagina."));
    }
  }

  async function post(url, body, esArchivo) {
    const opts = esArchivo ? { method: "POST", body } : { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
    const r = await fetch(url, opts);
    if (r.status === 401) { window.location.href = "/login?next=/planillas"; return null; }
    const d = await r.json().catch(() => ({}));
    if (!r.ok) { $("pl-status").textContent = d.detail || "No se pudo guardar. Proba de nuevo."; return null; }
    $("pl-status").textContent = "";
    return d;
  }

  function plantilla() {
    const box = $("pl-plantilla");
    const p = datos.plantilla;
    const txt = el("span");
    if (prov === "TAHONA") {
      txt.textContent = p.hay ? `Planilla de Tahona bajada el ${p.fecha}. Si cambiaron los precios, bajala de nuevo. ` : "Todavia no se bajo la planilla de Tahona. ";
      const b = el("button", "btn", "Bajar ahora");
      b.onclick = async () => { b.disabled = true; b.textContent = "Bajando..."; if (await post("/api/planillas/TAHONA/bajar", {})) load(); else { b.disabled = false; b.textContent = "Bajar ahora"; } };
      box.replaceChildren(txt, b);
      return;
    }
    txt.textContent = p.hay ? `Planilla de Vitalia subida el ${p.fecha}. Cuando te manden una nueva, subila aca. ` : "Subi la planilla que te mando Vitalia (el Excel). ";
    const input = el("input"); input.type = "file"; input.accept = ".xlsx"; input.hidden = true;
    const b = el("button", "btn primary", p.hay ? "Subir planilla nueva" : "Subir planilla");
    b.onclick = () => input.click();
    input.onchange = async () => {
      if (!input.files.length) return;
      const fd = new FormData(); fd.append("archivo", input.files[0]);
      b.disabled = true; b.textContent = "Subiendo...";
      if (await post("/api/planillas/VITALIA/plantilla", fd, true)) load(); else { b.disabled = false; b.textContent = "Subir planilla"; }
    };
    box.replaceChildren(txt, b, input);
  }

  function boton(texto, cls, fn) { const b = el("button", "btn " + (cls || ""), texto); b.onclick = fn; return b; }

  async function elegir(item, card, codigo, descripcion) {
    card.querySelectorAll("button").forEach((b) => (b.disabled = true));
    if (!(await post(`/api/planillas/${prov}/unir`, { sku: item.sku, codigo, descripcion }))) {
      card.querySelectorAll("button").forEach((b) => (b.disabled = false));
      return;
    }
    datos.faltan = datos.faltan.filter((f) => f.sku !== item.sku);
    datos.dudas = datos.dudas.filter((f) => f.sku !== item.sku);
    datos.unidos.push({ sku: item.sku, producto: item.producto, codigo, descripcion });
    card.remove();
    contador();
  }

  function cardFalta(item) {
    const c = el("section", "pl-card");
    c.appendChild(el("div", "pl-nuestro", item.producto));
    const opciones = el("div", "pl-ops");
    if (item.duda) c.appendChild(el("div", "pl-duda", "La IA duda: " + item.duda));
    if (item.duda && !item.codigo) c.appendChild(el("div", "pl-hint", `La IA cree que ${NOMBRE[prov]} no lo trae. Si es asi, toca "No esta en la planilla".`));
    if (item.candidatos.length) {
      c.appendChild(el("div", "pl-hint", "Es alguno de estos?"));
      for (const k of item.candidatos) {
        const b = boton((k.ia ? "La IA cree que es este: " : "") + renglon(k), "pl-cand" + (k.ia ? " ia" : ""), () => elegir(item, c, k.codigo, renglon(k)));
        if (k.motivo) b.title = k.motivo;
        opciones.appendChild(b);
      }
    } else if (!item.duda) {
      c.appendChild(el("div", "pl-hint", "La app no encontro uno parecido. Buscalo o marca que no esta."));
    }
    c.appendChild(opciones);
    const pie = el("div", "pl-pie");
    const buscar = el("input", "pl-buscar"); buscar.type = "search"; buscar.placeholder = "Buscar otro en la planilla";
    const res = el("div", "pl-ops");
    buscar.oninput = () => {
      const q = sinAcento(buscar.value).split(/\s+/).filter(Boolean);
      res.replaceChildren();
      if (!q.length) return;
      const hits = datos.productos.filter((p) => { const t = sinAcento(renglon(p) + " " + p.codigo); return q.every((w) => t.includes(w)); }).slice(0, 8);
      if (!hits.length) res.appendChild(el("div", "pl-hint", "No hay nada con eso."));
      for (const p of hits) res.appendChild(boton(renglon(p), "pl-cand", () => elegir(item, c, p.codigo, renglon(p))));
    };
    pie.append(buscar, boton("No esta en la planilla", "", () => elegir(item, c, "", "")));
    c.append(pie, res);
    return c;
  }

  function contador() {
    const n = datos.unidos.length;
    $("pl-status").textContent = n >= datos.total ? `Listo: los ${datos.total} productos estan confirmados.` : `Confirmados ${n} de ${datos.total}.`;
  }

  function render() {
    plantilla();
    contador();
    const lista = $("pl-lista");
    lista.replaceChildren();
    if (!datos.plantilla.hay) return;
    if (datos.propuestos.length) {
      const sec = el("div", "ped-sec pl-ia");
      sec.appendChild(el("h2", null, `La IA unio ${datos.propuestos.length} productos`));
      sec.appendChild(el("p", "ped-ayuda", "Esta segura de estos. Mira la lista y, si estan bien, confirmalos con un toque. Si alguno esta mal, toca Cambiar."));
      const ok = boton(`Estan bien: confirmar los ${datos.propuestos.length}`, "primary pl-ok", async () => {
        ok.disabled = true;
        if (await post(`/api/planillas/${prov}/confirmar`, {})) load(); else ok.disabled = false;
      });
      sec.appendChild(ok);
      const det = el("details");
      det.appendChild(el("summary", null, "Ver la lista"));
      for (const u of datos.propuestos) {
        const fila = el("div", "ped-item");
        fila.appendChild(el("span", "n", `${u.producto} = ${u.codigo ? u.descripcion || u.codigo : "no esta en la planilla"}`));
        fila.appendChild(boton("Cambiar", "", async () => { if (await post(`/api/planillas/${prov}/olvidar`, { sku: u.sku })) load(); }));
        det.appendChild(fila);
      }
      sec.appendChild(det);
      lista.appendChild(sec);
    }
    if (datos.dudas.length) {
      const sec = el("div", "ped-sec");
      sec.appendChild(el("h2", null, `La IA tiene dudas en ${datos.dudas.length}`));
      sec.appendChild(el("p", "ped-ayuda", "Toca el correcto. Si no estas segura, dejalo para despues: ese producto va en el Excel de siempre."));
      const grid = el("div", "ped-grid");
      for (const f of datos.dudas) grid.appendChild(cardFalta(f));
      sec.appendChild(grid);
      lista.appendChild(sec);
    }
    if (datos.faltan.length) {
      const sec = el("div", "ped-sec");
      sec.appendChild(el("h2", null, "Sin unir"));
      sec.appendChild(el("p", "ped-ayuda", "Toca el renglon de la planilla que es el mismo producto. Si no estas segura, dejalo para despues."));
      const grid = el("div", "ped-grid");
      for (const f of datos.faltan) grid.appendChild(cardFalta(f));
      sec.appendChild(grid);
      lista.appendChild(sec);
    }
    if (datos.unidos.length) {
      const det = el("details", "ped-sec");
      det.appendChild(el("summary", null, `Ya confirmados (${datos.unidos.length})`));
      for (const u of datos.unidos) {
        const fila = el("div", "ped-item");
        fila.appendChild(el("span", "n", `${u.producto} = ${u.codigo ? u.descripcion || u.codigo : "no esta en la planilla"}`));
        fila.appendChild(boton("Cambiar", "", async () => { if (await post(`/api/planillas/${prov}/olvidar`, { sku: u.sku })) load(); }));
        det.appendChild(fila);
      }
      lista.appendChild(det);
    }
  }

  for (const b of $("pl-prov").querySelectorAll("button")) {
    b.onclick = () => {
      $("pl-prov").querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b));
      prov = b.dataset.val;
      $("pl-status").textContent = "";
      load();
    };
  }
  load();
})();
