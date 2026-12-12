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

  async function loadRetiros() { // Llevado por duenos y Productos que vencieron: lo que se carga en Dux
    const box = $("pend-retiros");
    try {
      const cols = await Promise.all(INTERNAS.map(async ([key, nombre]) => {
        const r = await fetch(`/api/pendientes?lista=${key}&limite=200` + (sucursal ? "&sucursal=" + sucursal : ""));
        if (!r.ok) throw new Error(r.status);
        const d = await r.json();
        const col = el("section", "pend-col " + key);
        col.append(el("h3", "", `${nombre} (${d.items.length})`));
        if (!d.items.length) col.append(el("div", "pend-vacio", "Nada para cargar."));
        for (const i of d.items) {
          const row = el("div", "pend-item");
          const txt = el("div", "txt", i.texto);
          if (i.revisar) txt.append(el("span", "pend-revisar", " revisar: elegi el producto en Dux"));
          const dia = i.fecha ? ` (paso el ${i.fecha.slice(8, 10)}/${i.fecha.slice(5, 7)})` : "";
          const pie = el("small", "", `${SUC[i.sucursal] || i.sucursal} - ${fecha(i.creado)}${dia} - anoto ${quien(i)} `);
          pie.append(deDonde(i.origen));
          txt.append(pie);
          const b = el("button", "btn ghost sm", "Cargado");
          b.type = "button";
          b.onclick = () => hecho(i.id, b);
          row.append(txt, b);
          col.append(row);
        }
        return col;
      }));
      box.replaceChildren(...cols);
    } catch (e) {
      box.replaceChildren(el("div", "hint-row", "No se pudo leer lo que hay para cargar en Dux. Recarga la pagina."));
    }
  }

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
