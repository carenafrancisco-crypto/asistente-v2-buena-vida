const listado = document.getElementById("listado");
const detalle = document.getElementById("detalle");
const listaBoletas = document.getElementById("listaBoletas");
const bajadaListado = document.getElementById("bajadaListado");
const tituloBoleta = document.getElementById("tituloBoleta");
const bajadaBoleta = document.getElementById("bajadaBoleta");
const avisoEstado = document.getElementById("avisoEstado");
const cuentas = document.getElementById("cuentas");
const contenedorRenglones = document.getElementById("renglones");
const botonCargar = document.getElementById("botonCargar");
const letraChica = document.getElementById("letraChica");

let boletaAbierta = null;

const pesos = new Intl.NumberFormat("es-AR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const cantidades = new Intl.NumberFormat("es-AR", { maximumFractionDigits: 3 });

const plata = (v) => (v === null || v === undefined ? "—" : "$ " + pesos.format(v));
const numero = (v) => (v === null || v === undefined ? "—" : cantidades.format(v));

function texto(valor) {
  const div = document.createElement("div");
  div.textContent = valor === null || valor === undefined ? "" : String(valor);
  return div.innerHTML;
}

/* ---------- lista de papeles ---------- */

async function cargarListado() {
  const datos = await (await fetch("/api/boletas")).json();
  const boletas = datos.boletas || [];

  if (!boletas.length) {
    bajadaListado.textContent = "No hay ningún papel esperando. Cuando se lea uno nuevo aparece acá.";
    listaBoletas.innerHTML = "";
    return;
  }

  const conDudas = boletas.filter((b) => b.a_revisar).length;
  bajadaListado.textContent = conDudas
    ? `${boletas.length} para revisar. En ${conDudas} hay algo que resolver antes de cargar.`
    : `${boletas.length} listo${boletas.length === 1 ? "" : "s"} para cargar al stock.`;

  listaBoletas.innerHTML = "";
  for (const boleta of boletas) {
    const tarjeta = document.createElement("button");
    tarjeta.type = "button";
    tarjeta.className = "tarjeta-boleta" + (boleta.a_revisar ? " con-dudas" : "");
    tarjeta.innerHTML = `
      <span class="quien">${texto(boleta.distribuidor || "Sin distribuidor")}</span>
      <span class="cuanto">${plata(boleta.total_impreso)}</span>
      <span class="detalle">${texto(boleta.fecha)} · papel ${texto(boleta.numero || "sin número")} · ${texto(boleta.sucursal)}</span>
      <span class="pendiente">${
        boleta.a_revisar
          ? `${boleta.a_revisar} para resolver`
          : `${boleta.renglones} producto${boleta.renglones === 1 ? "" : "s"}`
      }</span>
    `;
    tarjeta.addEventListener("click", () => abrirBoleta(boleta.id));
    listaBoletas.appendChild(tarjeta);
  }
}

/* ---------- una boleta ---------- */

async function abrirBoleta(id) {
  boletaAbierta = id;
  bajadaListado.textContent = "Preguntándole a Dux cómo está el stock…";
  const vista = await (await fetch("/api/boletas/detalle?id=" + encodeURIComponent(id))).json();

  if (!vista.ok) {
    alert("No se pudo abrir la boleta.\n\n" + (vista.error || ""));
    cargarListado();
    return;
  }

  listado.hidden = true;
  detalle.hidden = false;
  window.scrollTo(0, 0);
  pintar(vista);
}

function pintar(vista) {
  const papel = vista.papel || {};
  const deposito = vista.deposito || {};

  tituloBoleta.textContent = "Lo que mandó " + (papel.distribuidor || "el distribuidor");
  bajadaBoleta.textContent =
    `Papel N° ${papel.numero || "sin número"} del ${papel.fecha || ""}. ` +
    `Entra al stock de ${deposito.nombre ? deposito.nombre.replace("DEPOSITO ", "") : "(falta saber a qué local)"}. ` +
    `Stock leído a las ${vista.leido_a_las}.`;

  pintarQuien(vista);
  pintarAviso(vista);
  pintarCuentas(vista);

  contenedorRenglones.innerHTML = "";
  for (const renglon of vista.renglones || []) {
    contenedorRenglones.appendChild(pintarRenglon(renglon));
  }

  pintarBoton(vista);
}

function pintarQuien(vista) {
  const opciones = vista.opciones || { sucursales: [], personales: [] };
  const caja = document.getElementById("quien");
  if (!opciones.sucursales.length) {
    caja.innerHTML = "";
    return;
  }

  const armarSelect = (lista, elegido) =>
    lista
      .map((o) => `<option value="${o.id}"${o.id === elegido ? " selected" : ""}>${texto(o.nombre)}</option>`)
      .join("");

  caja.innerHTML = `
    <span>La compra queda a nombre de</span>
    <select id="selSucursal" aria-label="Sucursal">${armarSelect(opciones.sucursales, vista.id_sucursal)}</select>
    <span>y la carga</span>
    <select id="selPersonal" aria-label="Persona">${armarSelect(opciones.personales, vista.id_personal)}</select>
  `;

  const guardar = async () => {
    await fetch("/api/boletas/quien", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        id: boletaAbierta,
        id_sucursal: Number(document.getElementById("selSucursal").value),
        id_personal: Number(document.getElementById("selPersonal").value),
      }),
    });
  };
  document.getElementById("selSucursal").addEventListener("change", guardar);
  document.getElementById("selPersonal").addEventListener("change", guardar);
}

function pintarAviso(vista) {
  if (vista.a_revisar) {
    avisoEstado.className = "aviso frena";
    avisoEstado.innerHTML =
      (vista.a_revisar === 1
        ? "<strong>Hay 1 producto que no sé cuál es.</strong>Está marcado abajo: buscá el correcto, o sacalo de la lista si no llegó."
        : `<strong>Hay ${vista.a_revisar} productos que no sé cuáles son.</strong>Están marcados abajo: en cada uno buscá el correcto, o sacalo de la lista si no llegó.`) +
      " Hasta que no quede resuelto, no se puede cargar nada.";
    return;
  }
  if (!vista.total.cierra) {
    avisoEstado.className = "aviso frena";
    avisoEstado.innerHTML =
      "<strong>Las cuentas no dan contra el total del papel.</strong>" +
      "Puede ser un número mal leído de la foto. Avisá en el chat antes de cargar esto.";
    return;
  }
  avisoEstado.className = "aviso listo";
  avisoEstado.innerHTML =
    "<strong>Está todo listo para cargar.</strong>" +
    "Mirá que los productos y las cantidades sean los que llegaron, y apretá el botón del final.";
}

function pintarCuentas(vista) {
  const total = vista.total || {};
  const suma = total.cierra_por === "neto" ? total.neto : total.con_iva;
  cuentas.innerHTML = total.cierra
    ? `<span>Los renglones suman <b>${plata(suma)}</b> y el papel dice <b>${plata(total.total_impreso)}</b>: coinciden.</span>` +
      (vista.excluidos ? `<span>${vista.excluidos} sacado${vista.excluidos === 1 ? "" : "s"} de la lista a mano.</span>` : "")
    : `<span class="mal">Los renglones suman ${plata(total.neto)} sin IVA o ${plata(total.con_iva)} con IVA, y el papel dice ${plata(total.total_impreso)}.</span>`;
}

function pintarRenglon(renglon) {
  const fila = document.createElement("div");
  const sinResolver = renglon.estado === "dudoso" || renglon.estado === "sin-equivalencia";
  fila.className = "renglon" + (sinResolver ? " frenado" : renglon.se_carga ? "" : " afuera");

  const papel = document.createElement("div");
  papel.className = "papel";
  papel.innerHTML = `
    <div class="que">${texto(renglon.texto_papel)}</div>
    <div class="cuenta">${numero(renglon.cantidad_papel)} × ${plata(renglon.precio_papel)} = ${plata(renglon.importe_papel)}</div>
  `;

  const dux = document.createElement("div");
  dux.className = "dux";

  if (sinResolver) {
    dux.innerHTML = `
      <p class="problema">No sé cuál es este producto en Dux.</p>
      <p class="porque">${texto(renglon.nota || "No hay ninguno guardado con ese nombre.")}</p>
    `;
    dux.appendChild(cajaDeBusqueda(renglon));
  } else if (!renglon.se_carga) {
    dux.innerHTML = `
      <div class="producto">No entra al stock</div>
      <div class="entran">Lo sacaste de la lista.</div>
    `;
    dux.appendChild(
      boton("Volver a ponerlo", () => editarRenglon(renglon.indice, "volver"))
    );
  } else {
    const stockAhora =
      renglon.stock_ahora !== null && renglon.stock_ahora < 0
        ? `<span class="negativo">${numero(renglon.stock_ahora)}</span>`
        : `<b>${numero(renglon.stock_ahora)}</b>`;
    dux.innerHTML = `
      <div class="producto">${texto(renglon.item_en_dux || renglon.item_dux)}</div>
      <div class="entran">Entran ${numero(renglon.cantidad_dux)} a ${plata(renglon.precio_dux)} cada una${
        renglon.factor !== 1 ? ", porque " + texto(renglon.motivo_factor) : ""
      }.</div>
      <div class="movimiento">Hoy hay ${stockAhora} y va a quedar en <b>${numero(renglon.stock_despues)}</b>.</div>
    `;
    const sacar = boton("Este no llegó", () => editarRenglon(renglon.indice, "excluir"));
    sacar.className = "boton-quieto";
    dux.appendChild(sacar);
  }

  fila.append(papel, dux);
  return fila;
}

function boton(etiqueta, alApretar) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = "boton-chico";
  b.textContent = etiqueta;
  b.addEventListener("click", alApretar);
  return b;
}

function cajaDeBusqueda(renglon) {
  const caja = document.createElement("div");

  const fila = document.createElement("div");
  fila.className = "resolver";

  const input = document.createElement("input");
  input.type = "search";
  input.placeholder = "Escribí parte del nombre del producto";
  input.setAttribute("aria-label", "Buscar el producto en el catálogo");

  const resultados = document.createElement("div");

  async function buscar() {
    const q = input.value.trim();
    if (q.length < 3) {
      resultados.innerHTML = '<p class="sin-resultados">Escribí al menos 3 letras.</p>';
      return;
    }
    const datos = await (await fetch("/api/boletas/buscar-producto?q=" + encodeURIComponent(q))).json();
    const productos = datos.productos || [];
    if (!productos.length) {
      resultados.innerHTML = '<p class="sin-resultados">No encontré ninguno así. Probá con otra palabra del nombre, o con una sola.</p>';
      return;
    }
    const lista = document.createElement("ul");
    lista.className = "candidatos";
    for (const producto of productos) {
      const li = document.createElement("li");
      const elegir = document.createElement("button");
      elegir.type = "button";
      elegir.innerHTML = `${texto(producto.producto)}<br><span class="codigo">código ${texto(producto.cod_item)}${
        producto.proveedor ? " · " + texto(producto.proveedor) : ""
      }</span>`;
      elegir.addEventListener("click", () => editarRenglon(renglon.indice, "asignar", producto.cod_item));
      li.appendChild(elegir);
      lista.appendChild(li);
    }
    resultados.innerHTML = "";
    resultados.appendChild(lista);
  }

  input.addEventListener("keydown", (evento) => {
    if (evento.key === "Enter") {
      evento.preventDefault();
      buscar();
    }
  });

  fila.append(input, boton("Buscar", buscar), boton("No llegó, sacalo", () => editarRenglon(renglon.indice, "excluir")));
  caja.append(fila, resultados);

  // Arranca con la primera palabra del papel y busca sola: asi ve candidatos sin hacer nada.
  input.value = (renglon.texto_papel || "").trim().split(/\s+/)[0] || "";
  if (input.value.length >= 3) buscar();
  return caja;
}

async function editarRenglon(indice, accion, codItem) {
  const respuesta = await fetch("/api/boletas/renglon", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ id: boletaAbierta, indice, accion, cod_item: codItem || "" }),
  });
  const resultado = await respuesta.json();
  if (!resultado.ok) {
    alert(resultado.error || "No se pudo cambiar el renglón.");
    return;
  }
  abrirBoleta(boletaAbierta);
}

function pintarBoton(vista) {
  const donde = (vista.deposito || {}).nombre ? vista.deposito.nombre.replace("DEPOSITO ", "") : "";
  botonCargar.disabled = !vista.puede_cargar;

  if (vista.puede_cargar) {
    botonCargar.textContent = `Cargar ${vista.se_cargan} producto${vista.se_cargan === 1 ? "" : "s"} al stock de ${donde}`;
    letraChica.textContent =
      "Al apretar, la mercadería entra al stock de Dux. Para deshacerlo hay que entrar a Dux y borrar la compra a mano.";
    return;
  }

  if (vista.a_revisar) {
    botonCargar.textContent = `Falta resolver ${vista.a_revisar} producto${vista.a_revisar === 1 ? "" : "s"}`;
  } else if (!vista.total.cierra) {
    botonCargar.textContent = "Las cuentas no dan";
  } else if (!(vista.deposito || {}).nombre) {
    botonCargar.textContent = "Falta saber a qué local entra";
  } else if (vista.enviando) {
    botonCargar.textContent = "Se está mandando";
  } else {
    botonCargar.textContent = "No hay nada para cargar";
  }
  letraChica.textContent = vista.aviso_dux || "";
}

/* ---------- cargar ---------- */

botonCargar.addEventListener("click", async () => {
  const etiqueta = botonCargar.textContent;
  if (!confirm(etiqueta + "?\n\nDespués no se puede deshacer desde acá.")) return;

  botonCargar.disabled = true;
  botonCargar.textContent = "Cargando…";

  let resultado;
  try {
    const respuesta = await fetch("/api/boletas/cargar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: boletaAbierta, confirmar: true }),
    });
    resultado = await respuesta.json();
  } catch (error) {
    alert("Se cortó la comunicación.\n\nAntes de volver a intentar, fijate en Dux si la compra quedó cargada.");
    return;
  }

  if (!resultado.ok) {
    botonCargar.textContent = etiqueta;
    botonCargar.disabled = resultado.sin_respuesta === true;
    alert(resultado.error || "No se pudo cargar.");
    return;
  }

  alert(
    `Listo. Entraron ${resultado.productos} producto${resultado.productos === 1 ? "" : "s"} al stock de ` +
      `${(resultado.deposito || "").replace("DEPOSITO ", "")}.`
  );
  volverALaLista();
});

function volverALaLista() {
  detalle.hidden = true;
  listado.hidden = false;
  window.scrollTo(0, 0);
  cargarListado();
}

document.getElementById("volver").addEventListener("click", volverALaLista);

cargarListado();
