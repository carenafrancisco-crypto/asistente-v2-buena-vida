// Pantalla de pendientes: lee /api/pendientes, agrega a mano y tacha con "Hecho".
(function () {
  const LISTAS = [["faltantes", "Faltantes"], ["compras", "Compras"], ["pagos", "Pagos"], ["tareas", "Tareas"]];
  const SUC = { "san-jorge": "San Jorge", "el-trebol": "El Trebol" };
  const $ = (id) => document.getElementById(id);
  let sucursal = "";

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  function fecha(s) { // "AAAA-MM-DD HH:MM:SS" -> "DD/MM HH:MM"
    return s ? `${s.slice(8, 10)}/${s.slice(5, 7)} ${s.slice(11, 16)}` : "";
  }

  async function load() {
    const q = "/api/pendientes?limite=200" + (sucursal ? "&sucursal=" + sucursal : "");
    const box = $("pend-lista");
    try {
      const r = await fetch(q);
      if (!r.ok) throw new Error(r.status);
      const d = await r.json();
      render(d.items);
      loadRetiros();
      if (d.total > d.items.length) { // hay mas de los que entran: que no parezca que no hay
        $("pend-status").textContent = `Se ven los ultimos ${d.items.length} de ${d.total} pendientes. Tacha los que ya estan hechos para ver los mas viejos.`;
      }
    } catch (e) {
      box.replaceChildren(el("div", "hint-row", "No se pudo leer la lista. Recarga la pagina."));
    }
  }

  function render(items) {
    const cols = LISTAS.map(([key, nombre]) => {
      const mios = items.filter((i) => i.lista === key);
      const col = el("section", "pend-col " + key);
      col.append(el("h3", "", `${nombre} (${mios.length})`));
      if (!mios.length) col.append(el("div", "pend-vacio", "Nada pendiente."));
      for (const i of mios) {
        const row = el("div", "pend-item");
        const txt = el("div", "txt", i.texto);
        const pie = el("small", "", `${SUC[i.sucursal] || i.sucursal} - ${fecha(i.creado)} - ${quien(i)} `);
        pie.append(deDonde(i.origen));
        txt.append(pie);
        const b = el("button", "btn ghost sm", "Hecho");
        b.type = "button";
        b.onclick = () => hecho(i.id, b);
        row.append(txt, b);
        col.append(row);
      }
      return col;
    });
    $("pend-lista").replaceChildren(...cols);
  }

  const INTERNAS = [["retiros", "Llevado por duenos (consumo propio)"], ["vencidos", "Productos que vencieron"]];

  function quien(i) { return i.quien || i.origen; }

  function deDonde(origen) { // etiqueta chica: de donde vino el renglon
    const o = (origen || "").toLowerCase();
    const [txt, cls] = o.startsWith("telegram") ? ["Telegram", "tg"] : o === "web" ? ["A mano", "mano"] : o === "alexa" ? ["Alexa", "alexa"] : [origen, "mano"];
    return el("span", "pend-origen " + cls, txt);
  }

  let duenos = [];

  async function post(ruta, body) {
    return fetch(ruta, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  }

  async function loadRetiros() { // Llevado por duenos y Productos que vencieron: lo que se carga en Dux
    const box = $("pend-retiros");
    try {
      const rd = await fetch("/api/pendientes/duenos");
      if (!rd.ok) throw new Error(rd.status);
      duenos = (await rd.json()).items;
      renderDuenos();
      const cols = await Promise.all(INTERNAS.map(async ([key, nombre]) => {
        const r = await fetch(`/api/pendientes?lista=${key}&limite=200` + (sucursal ? "&sucursal=" + sucursal : ""));
        if (!r.ok) throw new Error(r.status);
        const d = await r.json();
        const col = el("section", "pend-col " + key);
        col.append(el("h3", "", `${nombre} (${d.items.length})`));
        if (!d.items.length) col.append(el("div", "pend-vacio", "Nada para cargar."));
        for (const i of d.items) col.append(renglonInterno(i, key));
        return col;
      }));
      box.replaceChildren(...cols);
    } catch (e) {
      box.replaceChildren(el("div", "hint-row", "No se pudo leer lo que hay para cargar en Dux. Recarga la pagina."));
    }
  }

  function renglonInterno(i, key) {
    const row = el("div", "pend-item interno");
    const txt = el("div", "txt", i.texto);
    const dia = i.fecha ? ` (paso el ${i.fecha.slice(8, 10)}/${i.fecha.slice(5, 7)})` : "";
    const pie = el("small", "", `${SUC[i.sucursal] || i.sucursal} - ${fecha(i.creado)}${dia} - anoto ${quien(i)} `);
    pie.append(deDonde(i.origen));
    txt.append(pie);
    if (key === "retiros") txt.append(elegirDueno(i));
    txt.append(productoDe(i));
    const b = el("button", "btn ghost sm", "Cargado");
    b.type = "button";
    b.onclick = () => hecho(i.id, b);
    row.append(txt, b);
    return row;
  }

  function elegirDueno(i) { // quien se lo llevo: los duenos de esa sucursal
    const lbl = el("label", "pend-campo", "Se lo llevo: ");
    const sel = el("select");
    const nombres = duenos.filter((d) => d.sucursal === i.sucursal).map((d) => d.nombre);
    if (i.llevo && !nombres.includes(i.llevo)) nombres.push(i.llevo);
    sel.append(new Option("elegi", ""), ...nombres.map((n) => new Option(n, n)));
    sel.value = i.llevo || "";
    sel.classList.toggle("falta", !i.llevo);
    sel.onchange = async () => {
      const r = await post(`/api/pendientes/${i.id}/editar`, { llevo: sel.value });
      $("pend-status").textContent = r.ok ? "Guardado." : "No se pudo guardar. Proba de nuevo.";
      sel.classList.toggle("falta", !sel.value);
    };
    lbl.append(sel);
    return lbl;
  }

  function productoDe(i) { // producto de Dux: si no se sabe, buscador; lo que se elige la app lo aprende
    const caja = el("div", "pend-producto");
    if (i.sku) {
      caja.append(el("span", "ok", `Dux: ${i.producto} (cod ${i.sku}) `));
      const cambiar = el("button", "link-btn", "cambiar");
      cambiar.type = "button";
      cambiar.onclick = () => caja.replaceWith(buscador(i));
      caja.append(cambiar);
      return caja;
    }
    caja.append(el("span", "pend-revisar", i.revisar ? "No reconoci el producto: " : "Falta elegir el producto de Dux: "));
    const abrir = el("button", "link-btn", "elegir");
    abrir.type = "button";
    abrir.onclick = () => caja.replaceWith(buscador(i));
    caja.append(abrir);
    return caja;
  }

  function buscador(i) {
    const caja = el("div", "pend-buscador");
    const inp = el("input");
    inp.type = "search";
    inp.placeholder = "Escribi parte del nombre";
    inp.value = i.texto.replace(/^\d+([.,]\d+)?\s*(g|gr|kg|cc|ml|l)?\s+/i, "");
    const lista = el("div", "pend-opciones");
    let espera;
    async function buscar() {
      const q = inp.value.trim();
      if (q.length < 2) { lista.replaceChildren(); return; }
      const r = await fetch(`/api/productos/buscar?todos=true&limite=10&q=${encodeURIComponent(q)}`);
      const items = r.ok ? (await r.json()).items : [];
      if (!items.length) { lista.replaceChildren(el("div", "pend-vacio", "No aparece. Proba con otra palabra.")); return; }
      lista.replaceChildren(...items.map((p) => {
        const b = el("button", "pend-opcion", p.nombre);
        b.type = "button";
        b.append(el("small", "", ` cod ${p.sku}${p.aprendido ? " - ya elegido antes" : ""}`));
        b.onclick = async () => {
          b.disabled = true;
          const g = await post(`/api/pendientes/${i.id}/producto`, { sku: p.sku, nombre: p.nombre });
          $("pend-status").textContent = g.ok ? "Listo: la proxima vez lo reconozco solo." : "No se pudo guardar. Proba de nuevo.";
          if (g.ok) loadRetiros(); else b.disabled = false;
        };
        return b;
      }));
    }
    inp.oninput = () => { clearTimeout(espera); espera = setTimeout(buscar, 250); };
    caja.append(inp, lista);
    setTimeout(() => { inp.focus(); buscar(); }, 0);
    return caja;
  }

  function renderDuenos() { // lista editable de duenos por sucursal
    const box = $("pend-duenos");
    const filas = Object.entries(SUC).map(([suc, nombre]) => {
      const fila = el("div", "pend-duenos-fila");
      fila.append(el("strong", "", nombre + ": "));
      const mios = duenos.filter((d) => d.sucursal === suc);
      if (!mios.length) fila.append(el("span", "pend-vacio", "ninguno "));
      for (const d of mios) {
        const chip = el("span", "chip", d.nombre + " ");
        const x = el("button", "link-btn", "sacar");
        x.type = "button";
        x.onclick = async () => {
          if (!confirm(`Sacar a ${d.nombre} de los duenos de ${nombre}?`)) return;
          await fetch(`/api/pendientes/duenos/${d.id}`, { method: "DELETE" });
          loadRetiros();
        };
        chip.append(x);
        fila.append(chip);
      }
      return fila;
    });
    box.replaceChildren(...filas);
  }

  $("dueno-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const nombre = $("dueno-nombre").value.trim();
    if (!nombre) return;
    const r = await post("/api/pendientes/duenos", { nombre, sucursal: $("dueno-suc").value });
    $("pend-status").textContent = r.ok ? "Dueno agregado." : "No se pudo agregar.";
    if (r.ok) { $("dueno-nombre").value = ""; loadRetiros(); }
  });

  async function hecho(id, b) {
    b.disabled = true;
    const r = await fetch(`/api/pendientes/${id}/hecho`, {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ quien: "web" })
    });
    if (!r.ok) { b.disabled = false; $("pend-status").textContent = "No se pudo marcar. Proba de nuevo."; return; }
    load();
  }

  $("pend-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const texto = $("pend-texto").value.trim();
    if (!texto) return;
    const r = await fetch("/api/pendientes", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ texto, lista: $("pend-tipo").value, sucursal: $("pend-donde").value, origen: "web" })
    });
    $("pend-status").textContent = r.ok ? "Anotado." : "No se pudo anotar.";
    if (r.ok) { $("pend-texto").value = ""; load(); }
  });

  for (const b of document.querySelectorAll("#pend-suc button")) {
    b.addEventListener("click", () => {
      document.querySelectorAll("#pend-suc button").forEach((x) => x.classList.toggle("on", x === b));
      sucursal = b.dataset.val;
      load();
    });
  }

  load();
})();
