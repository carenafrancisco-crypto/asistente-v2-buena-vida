const listado = document.getElementById("listado");
const detalle = document.getElementById("detalle");
const listaBoletas = document.getElementById("listaBoletas");
const statusPill = document.getElementById("statusPill");
const titulo = document.getElementById("titulo");
const cabecera = document.getElementById("cabecera");
const controlTotal = document.getElementById("controlTotal");
const cuerpoTabla = document.querySelector("#tablaRenglones tbody");
const panelRevisar = document.getElementById("panelRevisar");
const listaRevisar = document.getElementById("listaRevisar");
const botonCargar = document.getElementById("botonCargar");
const motivoBoton = document.getElementById("motivoBoton");

let boletaAbierta = null;

const pesos = new Intl.NumberFormat("es-AR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const cantidad = new Intl.NumberFormat("es-AR", { maximumFractionDigits: 3 });

function plata(valor) {
  if (valor === null || valor === undefined) return "-";
  return "$ " + pesos.format(valor);
}

function numero(valor) {
  if (valor === null || valor === undefined) return "-";
  return cantidad.format(valor);
}

async function cargarListado() {
  const respuesta = await fetch("/api/boletas");
  const datos = await respuesta.json();
  const boletas = datos.boletas || [];

  statusPill.textContent = boletas.length
    ? `${boletas.length} papel${boletas.length === 1 ? "" : "es"} esperando`
    : "No hay papeles esperando";

  if (!boletas.length) {
    listaBoletas.innerHTML =
      '<p class="ayuda">No hay ninguna boleta esperando. Cuando se lea un papel nuevo aparece aca.</p>';
    return;
  }

  listaBoletas.innerHTML = "";
  for (const boleta of boletas) {
    const tarjeta = document.createElement("button");
    tarjeta.className = "tarjeta-boleta";
    tarjeta.type = "button";
    const aviso = boleta.a_revisar
      ? `<span class="etiqueta alerta">${boleta.a_revisar} a revisar</span>`
      : '<span class="etiqueta">todos los renglones listos</span>';
    tarjeta.innerHTML = `
      <div class="crece">
        <strong>${boleta.distribuidor || "Sin distribuidor"}</strong>
        <div class="meta">${boleta.fecha || ""} &middot; N&ordm; ${boleta.numero || "sin numero"} &middot; ${boleta.sucursal || ""}</div>
      </div>
      <div class="meta">${boleta.renglones} renglones</div>
      <div><strong>${plata(boleta.total_impreso)}</strong></div>
      ${aviso}
    `;
    tarjeta.addEventListener("click", () => abrirBoleta(boleta.id));
    listaBoletas.appendChild(tarjeta);
  }
}

async function abrirBoleta(id) {
  boletaAbierta = id;
  statusPill.textContent = "Preguntandole a Dux como esta el stock...";
  const respuesta = await fetch("/api/boletas/detalle?id=" + encodeURIComponent(id));
  const vista = await respuesta.json();

  if (!vista.ok) {
    statusPill.textContent = "No se pudo abrir";
    alert("No se pudo abrir la boleta.\n\n" + (vista.error || ""));
    return;
  }

  listado.hidden = true;
  detalle.hidden = false;
  pintar(vista);
}

function pintar(vista) {
  const papel = vista.papel || {};
  const deposito = vista.deposito || {};

  titulo.textContent = papel.distribuidor || "Boleta";
  statusPill.textContent = "Stock leido a las " + vista.leido_a_las;

  cabecera.innerHTML = `
    <div class="dato">Lo que mando ${papel.distribuidor || "el distribuidor"}, papel N&ordm; ${papel.numero || "sin numero"} del ${papel.fecha || ""}</div>
    <p class="deposito">Entra a ${deposito.nombre || "(falta saber a que deposito)"}</p>
    <div class="dato">Total del papel: ${plata(papel.total_impreso)}</div>
  `;

  const total = vista.total || {};
  controlTotal.className = "control-total " + (total.cierra ? "cierra" : "no-cierra");
  controlTotal.innerHTML = total.cierra
    ? `<strong>Las cuentas cierran.</strong> Los renglones suman ${plata(
        total.cierra_por === "neto" ? total.neto : total.con_iva
      )} y el papel dice ${plata(total.total_impreso)}.`
    : `<strong>Las cuentas NO cierran.</strong> Los renglones suman ${plata(total.neto)} sin IVA
       o ${plata(total.con_iva)} con IVA, y el papel dice ${plata(total.total_impreso)}.
       Hay ${plata(total.diferencia)} de diferencia: algun numero se leyo mal.`;

  cuerpoTabla.innerHTML = "";
  for (const renglon of vista.renglones || []) {
    const fila = document.createElement("tr");
    if (!renglon.se_carga) fila.className = "no-se-carga";

    const stockAhora =
      renglon.stock_ahora !== null && renglon.stock_ahora !== undefined && renglon.stock_ahora < 0
        ? `<span class="negativo">${numero(renglon.stock_ahora)}</span>`
        : numero(renglon.stock_ahora);

    const costo = renglon.costo_sospechoso
      ? `<span class="en-rojo">${plata(renglon.costo_dux)}</span>`
      : plata(renglon.costo_dux);

    fila.innerHTML = `
      <td>
        ${renglon.texto_papel}
        <span class="conversion">${numero(renglon.cantidad_papel)} x ${plata(renglon.precio_papel)} = ${plata(renglon.importe_papel)}</span>
      </td>
      <td>
        ${renglon.se_carga ? renglon.item_dux || renglon.item_en_dux : "<em>no se carga</em>"}
        <span class="conversion">${
          renglon.se_carga
            ? `entran ${numero(renglon.cantidad_dux)} a ${plata(renglon.precio_dux)} cada una` +
              (renglon.factor !== 1 ? ` &middot; ${renglon.motivo_factor}` : "")
            : renglon.nota || ""
        }</span>
      </td>
      <td class="num">${stockAhora}</td>
      <td class="num">${renglon.se_carga ? numero(renglon.stock_despues) : "-"}</td>
      <td class="num">${costo}</td>
    `;
    cuerpoTabla.appendChild(fila);
  }

  const aRevisar = (vista.renglones || []).filter((renglon) => !renglon.se_carga);
  panelRevisar.hidden = aRevisar.length === 0;
  listaRevisar.innerHTML = aRevisar
    .map((renglon) => `<p><strong>${renglon.texto_papel}</strong><br>${renglon.nota || "Sin producto de Dux asignado."}</p>`)
    .join("");

  botonCargar.disabled = !vista.puede_cargar;
  botonCargar.textContent = vista.puede_cargar
    ? `Cargar ${vista.se_cargan} producto${vista.se_cargan === 1 ? "" : "s"} a ${(vista.deposito || {}).nombre || ""}`
    : "No se puede cargar todavia";

  const motivos = [];
  if (aRevisar.length) motivos.push(`hay ${aRevisar.length} renglon(es) sin resolver`);
  if (!total.cierra) motivos.push("las cuentas no cierran contra el total del papel");
  if (!deposito.nombre) motivos.push("falta saber a que deposito entra");
  if (vista.enviando) motivos.push("esta boleta ya se esta mandando");
  if (vista.aviso_dux) motivos.push(vista.aviso_dux);
  motivoBoton.textContent = motivos.length ? "Falta: " + motivos.join("; ") + "." : "";
}

document.getElementById("volver").addEventListener("click", () => {
  detalle.hidden = true;
  listado.hidden = false;
  titulo.textContent = "Boletas que llegaron";
  cargarListado();
});

botonCargar.addEventListener("click", async () => {
  const texto = botonCargar.textContent;
  if (!confirm(texto + "?\n\nEsto no se puede borrar despues. Si sale mal, se arregla a mano adentro de Dux.")) {
    return;
  }

  botonCargar.disabled = true;
  botonCargar.textContent = "Cargando a Dux...";

  let resultado;
  try {
    const respuesta = await fetch("/api/boletas/cargar", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: boletaAbierta, confirmar: true }),
    });
    resultado = await respuesta.json();
  } catch (error) {
    // Si se corta aca no se sabe si Dux la creo: el servidor dejo la boleta marcada.
    alert("Se corto la comunicacion.\n\nAntes de volver a intentar, fijate en Dux si la compra quedo cargada.");
    return;
  }

  if (!resultado.ok) {
    botonCargar.textContent = texto;
    botonCargar.disabled = resultado.sin_respuesta === true;
    alert(resultado.error || "No se pudo cargar.");
    return;
  }

  alert(
    `Listo. Entraron ${resultado.productos} producto${resultado.productos === 1 ? "" : "s"} a ${resultado.deposito}.\n\n` +
      `Dux le puso el numero ${resultado.nro_comprobante || resultado.id_compra}.`
  );
  detalle.hidden = true;
  listado.hidden = false;
  titulo.textContent = "Boletas que llegaron";
  cargarListado();
});

cargarListado();
