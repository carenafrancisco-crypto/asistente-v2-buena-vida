const fileInput = document.querySelector("#fileInput");
const chooseFile = document.querySelector("#chooseFile");
const refreshDux = document.querySelector("#refreshDux");
const dropZone = document.querySelector("#dropZone");
const resetDashboard = document.querySelector("#resetDashboard");
const summary = document.querySelector("#summary");
const actions = document.querySelector("#actions");
const review = document.querySelector("#review");
const webAssistantPanel = document.querySelector("#webAssistantPanel");
const statusPill = document.querySelector("#statusPill");
const itemsBody = document.querySelector("#itemsBody");
const filterInput = document.querySelector("#filterInput");
const panelText = document.querySelector("#panelText");
const toast = document.querySelector("#toast");
const copyPanelButton = document.querySelector("#copyPanel");
const assistantEngine = document.querySelector("#assistantEngine");
const assistantTitle = document.querySelector("#assistantTitle");
const assistantDescription = document.querySelector("#assistantDescription");
const tabsPanel = document.querySelector("#tabsPanel");
const tabsStrip = document.querySelector("#tabsStrip");
const analysisBody = document.querySelector("#analysisBody");
const analysisBadge = document.querySelector("#analysisBadge");
const analysisSummary = document.querySelector("#analysisSummary");
const readyProvidersList = document.querySelector("#readyProvidersList");
const missingProvidersList = document.querySelector("#missingProvidersList");
const removeOrderButton = document.querySelector("#removeOrder");
const refreshMatcherButton = document.querySelector("#refreshMatcher");
const refreshAllCatalogsButton = document.querySelector("#refreshAllCatalogs");
const matcherSource = document.querySelector("#matcherSource");
const matcherDuxCount = document.querySelector("#matcherDuxCount");
const matcherProvidersCount = document.querySelector("#matcherProvidersCount");
const matcherComparableCount = document.querySelector("#matcherComparableCount");
const matcherUpdatedAt = document.querySelector("#matcherUpdatedAt");
const matcherResultsBody = document.querySelector("#matcherResultsBody");
const matcherActiveHelp = document.querySelector("#matcherActiveHelp");
const catalogRefreshHelp = document.querySelector("#catalogRefreshHelp");
const catalogRefreshBody = document.querySelector("#catalogRefreshBody");
const showAnalysisViewButton = document.querySelector("#showAnalysisView");
const showMatcherAdminViewButton = document.querySelector("#showMatcherAdminView");
const analysisView = document.querySelector("#analysisView");
const matcherAdminView = document.querySelector("#matcherAdminView");
const matcherFilterQuery = document.querySelector("#matcherFilterQuery");
const matcherFilterProvider = document.querySelector("#matcherFilterProvider");
const matcherFilterStatus = document.querySelector("#matcherFilterStatus");
const matcherApplyFilters = document.querySelector("#matcherApplyFilters");
const matcherAdminRows = document.querySelector("#matcherAdminRows");
const matcherEditorEmpty = document.querySelector("#matcherEditorEmpty");
const matcherEditorForm = document.querySelector("#matcherEditorForm");
const saveMatcherRecordButton = document.querySelector("#saveMatcherRecord");
const confirmMatcherRecordButton = document.querySelector("#confirmMatcherRecord");
const editorProveedor = document.querySelector("#editorProveedor");
const editorEstado = document.querySelector("#editorEstado");
const editorCodigo = document.querySelector("#editorCodigo");
const editorConfianza = document.querySelector("#editorConfianza");
const editorProductoBV = document.querySelector("#editorProductoBV");
const editorProductoProveedor = document.querySelector("#editorProductoProveedor");
const editorBusquedaUsable = document.querySelector("#editorBusquedaUsable");
const editorSkuProveedor = document.querySelector("#editorSkuProveedor");
const editorProductIdProveedor = document.querySelector("#editorProductIdProveedor");
const editorPrecioReferencia = document.querySelector("#editorPrecioReferencia");
const editorRequiereRevision = document.querySelector("#editorRequiereRevision");
const editorUrlProveedor = document.querySelector("#editorUrlProveedor");
const editorDescripcionProveedor = document.querySelector("#editorDescripcionProveedor");
const matcherPreviewTitle = document.querySelector("#matcherPreviewTitle");
const matcherPreviewBody = document.querySelector("#matcherPreviewBody");
const matcherPrepareProviderQueueButton = document.querySelector("#matcherPrepareProviderQueue");
const matcherOpenSuggestedProviderButton = document.querySelector("#matcherOpenSuggestedProvider");
const matcherOpenProviderBaseButton = document.querySelector("#matcherOpenProviderBase");

let dashboard = null;
let matcher = null;
let matcherAdminRowsData = [];
let selectedMatcherRecord = null;
let matcherAdminViewMode = "analysis";
let catalogCampaignState = { running: false, items: {} };

chooseFile.addEventListener("click", () => fileInput.click());
refreshDux.addEventListener("click", async () => {
  refreshDux.disabled = true;
  statusPill.textContent = "Actualizando base Dux...";
  try {
    const payload = await postJson("/api/catalog/dux/refresh", {});
    showToast(`Dux actualizado: ${payload.cantidad || 0} productos.`);
    statusPill.textContent = `Base Dux actualizada: ${payload.cantidad || 0} productos`;
  } catch (error) {
    showToast(error.message || "Falta DUX_TOKEN en el .env o en las variables de entorno.");
    statusPill.textContent = "No se pudo actualizar Dux";
  } finally {
    refreshDux.disabled = false;
  }
});
fileInput.addEventListener("change", async () => {
  const files = Array.from(fileInput.files || []);
  if (files.length) {
    await parseFiles(files);
  }
});

dropZone.addEventListener("dragover", (event) => {
  event.preventDefault();
  dropZone.classList.add("is-dragging");
});

dropZone.addEventListener("dragleave", () => {
  dropZone.classList.remove("is-dragging");
});

dropZone.addEventListener("drop", async (event) => {
  event.preventDefault();
  dropZone.classList.remove("is-dragging");
  const files = Array.from(event.dataTransfer.files || []);
  if (files.length) {
    await parseFiles(files);
  }
});

copyPanelButton.addEventListener("click", async () => {
  const order = activeOrder();
  if (!order) return;
  await navigator.clipboard.writeText(order.payload.panel_text || "");
  showToast(`Lista copiada. Ya se puede pegar en el asistente de ${order.meta.proveedor || "ese proveedor"}.`);
});

document.querySelector("#downloadContract").addEventListener("click", () => {
  const order = activeOrder();
  if (!order) return;
  downloadJson(order.payload.contract, `pedido_para_carga_${safeSlug(order.meta.proveedor || "proveedor")}.json`);
});

document.querySelector("#openSupplier").addEventListener("click", () => {
  const order = activeOrder();
  if (!order) return;
  const url = order.payload.contract?.proveedor?.url || "";
  const profileDirectory = order.payload.contract?.proveedor?.chrome_profile_directory || "";
  if (!url) {
    showToast("Este proveedor todavia no tiene una pagina configurada.");
    return;
  }
  openChrome(url, profileDirectory, order.meta.proveedor || "Proveedor");
});

removeOrderButton.addEventListener("click", async () => {
  const order = activeOrder();
  if (!order) return;
  await postJson("/api/session/remove-order", { order_id: order.order_id });
  await refreshDashboard();
  showToast("Pestana cerrada.");
});

resetDashboard.addEventListener("click", async () => {
  await postJson("/api/session/reset", {});
  fileInput.value = "";
  await refreshDashboard();
  showToast("Dashboard limpio.");
});

filterInput.addEventListener("input", () => renderActiveOrder());
refreshMatcherButton.addEventListener("click", async () => {
  refreshMatcherButton.disabled = true;
  statusPill.textContent = "Actualizando matcheador...";
  try {
    const payload = await postJson("/api/matcher/refresh", {});
    matcher = payload.matcher || null;
    await refreshDashboard();
    showToast("Matcheador actualizado.");
  } catch (error) {
    showToast(error.message);
    statusPill.textContent = "No se pudo actualizar el matcheador";
  } finally {
    refreshMatcherButton.disabled = false;
  }
});
refreshAllCatalogsButton.addEventListener("click", async () => {
  refreshAllCatalogsButton.disabled = true;
  statusPill.textContent = "Revisando estado de catalogos...";
  try {
    const payload = await postJson("/api/catalogs/refresh-all", {});
    dashboard = payload.dashboard || dashboard;
    matcher = dashboard?.matcher || matcher;
    resetCatalogCampaignState();
    await launchCatalogRefreshCampaign(payload.catalog_refresh || {});
    renderDashboard();
    const summary = payload.catalog_refresh?.summary || "Estado de catalogos actualizado.";
    statusPill.textContent = summary;
    showToast(summary);
  } catch (error) {
    statusPill.textContent = "No se pudo revisar la campana de catalogos";
    showToast(error.message);
  } finally {
    refreshAllCatalogsButton.disabled = false;
  }
});
showAnalysisViewButton.addEventListener("click", () => setMatcherView("analysis"));
showMatcherAdminViewButton.addEventListener("click", async () => {
  setMatcherView("admin");
  await loadMatcherAdminRows();
});
matcherApplyFilters.addEventListener("click", async () => {
  await loadMatcherAdminRows();
});
matcherFilterQuery.addEventListener("keydown", async (event) => {
  if (event.key === "Enter") {
    event.preventDefault();
    await loadMatcherAdminRows();
  }
});
saveMatcherRecordButton.addEventListener("click", async () => {
  await saveMatcherRecord(false);
});
confirmMatcherRecordButton.addEventListener("click", async () => {
  await saveMatcherRecord(true);
});
matcherOpenSuggestedProviderButton.addEventListener("click", async () => {
  await openSelectedMatcherRecord(true);
});
matcherOpenProviderBaseButton.addEventListener("click", async () => {
  await openSelectedMatcherRecord(false);
});
matcherPrepareProviderQueueButton.addEventListener("click", async () => {
  await prepareMatcherProviderQueue();
});

async function init() {
  setMatcherView("analysis");
  await refreshDashboard();
}

async function refreshDashboard() {
  const response = await fetch("/api/dashboard-session");
  dashboard = await response.json();
  matcher = dashboard?.matcher || null;
  populateMatcherProviderFilter();
  await refreshMatcherSummary();
  renderDashboard();
}

async function refreshMatcherSummary() {
  const order = activeOrder();
  const query = order ? `?id=${encodeURIComponent(order.order_id)}` : "";
  const response = await fetch(`/api/matcher/summary${query}`);
  const payload = await response.json();
  matcher = payload?.matcher || matcher;
}

async function parseFiles(files) {
  const validFiles = files.filter((file) => file.name.toLowerCase().endsWith(".xlsx"));
  if (!validFiles.length) {
    showToast("Elegi archivos Excel .xlsx.");
    return;
  }

  setStep(1);
  chooseFile.disabled = true;
  statusPill.textContent = `Leyendo ${validFiles.length} pedido(s)...`;

  try {
    for (const file of validFiles) {
      const response = await fetch(`/api/parse-xlsx?filename=${encodeURIComponent(file.name)}`, {
        method: "POST",
        body: file,
        headers: {
          "Content-Type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        },
      });
      const payload = await response.json();
      if (!payload.ok) throw new Error(payload.error || `No se pudo leer ${file.name}.`);
    }
    await refreshDashboard();
    showToast(`${validFiles.length} pedido(s) cargado(s).`);
  } catch (error) {
    statusPill.textContent = "No se pudo cargar";
    showToast(error.message);
  } finally {
    chooseFile.disabled = false;
    fileInput.value = "";
  }
}

function renderDashboard() {
  const orders = dashboard?.session?.orders || [];
  const activeId = dashboard?.session?.active_order_id || "";
  const providers = new Set(orders.map((order) => order.meta?.proveedor_id || order.meta?.proveedor || "").filter(Boolean));
  const selectedOrders = dashboard?.analysis?.selected_orders || [];
  const readyCatalog = dashboard?.analysis?.catalog_ready || [];

  document.querySelector("#openOrdersCount").textContent = String(orders.length);
  document.querySelector("#openProvidersCount").textContent = String(providers.size);
  document.querySelector("#analysisOrdersCount").textContent = String(selectedOrders.length);
  document.querySelector("#readyCatalogCount").textContent = String(readyCatalog.length);

  tabsPanel.hidden = orders.length === 0;
  statusPill.textContent = orders.length
    ? `${orders.length} pedido(s) abierto(s)`
    : "Sin pedidos cargados";

  tabsStrip.innerHTML = "";
  orders.forEach((order) => {
    const button = document.createElement("button");
    button.className = `tab-chip${order.order_id === activeId ? " is-active" : ""}`;
    button.type = "button";
    button.innerHTML = `
      <span>${escapeHtml(order.meta?.proveedor || "Proveedor")}</span>
      <small>${escapeHtml(order.meta?.source_name || "")}</small>
    `;
    button.addEventListener("click", async () => {
      await postJson("/api/session/activate", { order_id: order.order_id });
      await refreshDashboard();
    });
    tabsStrip.appendChild(button);
  });

  renderActiveOrder();
  renderAnalysis();
  renderMatcher();
  renderCatalogRefresh();
  renderMatcherAdmin();

  setStep(orders.length ? 2 : 1);
}

function renderActiveOrder() {
  const order = activeOrder();
  if (!order) {
    summary.hidden = true;
    actions.hidden = true;
    review.hidden = true;
    webAssistantPanel.hidden = true;
    itemsBody.innerHTML = "";
    panelText.value = "";
    return;
  }

  const payload = order.payload || {};
  const data = payload.summary || {};
  const provider = payload.contract?.proveedor || {};
  const supplierName = provider.nombre || data.proveedor || "Proveedor";
  const engine = provider.engine || "";
  const channel = provider.channel || "";
  const flowType = provider.flow_type || "";
  const actionLabel = provider.accion_principal || "Abrir proveedor";
  const isWebAssistant = channel === "web" && flowType === "web_assisted";
  document.querySelector("#openSupplier").textContent = actionLabel;
  const filter = normalize(filterInput.value);
  const products = payload.order?.productos || [];

  document.querySelector("#supplierName").textContent = data.proveedor || "-";
  document.querySelector("#productCount").textContent = data.productos || 0;
  document.querySelector("#orderDate").textContent = data.fecha || "-";
  document.querySelector("#orderMode").textContent = data.modalidad === "web" ? "Web" : "Manual";

  summary.hidden = false;
  actions.hidden = false;
  review.hidden = false;
  webAssistantPanel.hidden = !isWebAssistant;
  panelText.value = payload.panel_text || "";
  copyPanelButton.textContent = isWebAssistant
    ? `Copiar lista para ${supplierName}`
    : "Copiar lista para el asistente web";

  if (isWebAssistant) {
    assistantEngine.textContent = `Motor ${String(engine).toUpperCase()}`;
    assistantTitle.textContent = `${supplierName}: siguiente paso`;
    assistantDescription.textContent = `Abri ${supplierName} en Chrome, pega la lista en el asistente web y carga producto por producto.`;
  } else {
    assistantEngine.textContent = channel ? `Canal ${String(channel).toUpperCase()}` : "Proveedor manual";
    assistantTitle.textContent = `${supplierName}: preparacion pendiente`;
    assistantDescription.textContent = "Este proveedor todavia no tiene un flujo operativo automatizado en el dashboard. La pestana queda lista para revision y para sumar luego su adaptador.";
  }

  itemsBody.innerHTML = "";
  products
    .map((item, index) => ({ item, index }))
    .filter(({ item }) => {
      if (!filter) return true;
      return normalize(`${item.producto} ${item.stock_real} ${item.observaciones}`).includes(filter);
    })
    .forEach(({ item, index }) => {
      const quantity = item.cantidad_a_pedir?.texto || "";
      const row = document.createElement("tr");
      row.innerHTML = `
        <td>${index + 1}</td>
        <td><strong>${escapeHtml(item.producto || "")}</strong></td>
        <td>${escapeHtml(item.stock_real || "")}</td>
        <td>${escapeHtml(quantity)}</td>
        <td>${escapeHtml(item.observaciones || "")}</td>
      `;
      itemsBody.appendChild(row);
    });

  setStep(isWebAssistant ? 3 : 2);
}

function renderAnalysis() {
  const orders = dashboard?.session?.orders || [];
  const readyCatalog = dashboard?.analysis?.catalog_ready_all || dashboard?.analysis?.catalog_ready || [];
  const missingCatalog = dashboard?.analysis?.catalog_missing_all || dashboard?.analysis?.catalog_missing || [];
  const canCompare = Boolean(dashboard?.analysis?.can_compare_prices_all ?? dashboard?.analysis?.can_compare_prices);

  analysisBody.innerHTML = "";
  orders.forEach((order) => {
    const row = document.createElement("tr");
    const providerName = order.meta?.proveedor || "Proveedor";
    const fileName = order.meta?.source_name || "";
    const ready = readyCatalog.some((item) => item.proveedor_id === order.meta?.proveedor_id);
    row.innerHTML = `
      <td><input type="checkbox" ${order.analysis_requested ? "checked" : ""} aria-label="Incluir ${escapeHtml(providerName)} en analisis"></td>
      <td><strong>${escapeHtml(providerName)}</strong></td>
      <td>${escapeHtml(fileName)}</td>
      <td>${escapeHtml(order.meta?.productos || 0)}</td>
      <td>${ready ? "Listo" : "Falta relevar"}</td>
    `;
    row.querySelector("input").addEventListener("change", async (event) => {
      await postJson("/api/session/set-analysis", {
        order_id: order.order_id,
        analysis_requested: event.target.checked,
      });
      await refreshDashboard();
    });
    analysisBody.appendChild(row);
  });

  analysisBadge.textContent = canCompare ? "Catalogos listos" : "Catalogos incompletos";
  analysisBadge.classList.toggle("is-ready", canCompare);
  analysisSummary.textContent = dashboard?.analysis?.summary || "Todavia no hay informacion de analisis.";
  readyProvidersList.textContent = readyCatalog.length
    ? readyCatalog.map((item) => `${item.proveedor} (${item.catalogo_productos})`).join(" - ")
    : "Todavia no hay catalogos listos.";
  missingProvidersList.textContent = missingCatalog.length
    ? missingCatalog.map((item) => item.proveedor).join(" - ")
    : "No hay faltantes para las pestanas marcadas.";

  if ((dashboard?.analysis?.selected_orders || []).length) {
    setStep(canCompare ? 4 : 3);
  }
}

function renderMatcher() {
  const matcherState = matcher || {};
  const providers = matcherState.proveedores_analizados || [];
  const globalCatalog = matcherState.catalogo_global || {};
  const rows = globalCatalog.rows || [];

  matcherSource.textContent = matcherState.fuente_buena_vida === "dux_api" ? "Dux API" : "Dux";
  matcherDuxCount.textContent = String(globalCatalog.total_productos || 0);
  matcherProvidersCount.textContent = String(providers.length || 0);
  matcherComparableCount.textContent = String(globalCatalog.productos_con_match || 0);
  matcherUpdatedAt.textContent = formatTimestamp(matcherState.actualizado_en);

  matcherResultsBody.innerHTML = "";
  if (!rows.length) {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td colspan="5">Todavia no hay productos matcheados para mostrar. Actualiza Dux y luego actualiza el matcheador para ver tu catalogo completo.</td>
    `;
    matcherResultsBody.appendChild(row);
    matcherActiveHelp.textContent = "Todavia no hay catalogo global listo para mostrar.";
    return;
  }

  matcherActiveHelp.textContent = `${globalCatalog.productos_con_match || 0} de ${globalCatalog.total_productos || 0} producto(s) ya tienen match en al menos un proveedor.`;
  rows.forEach((comparison) => {
    const best = comparison.mejor_opcion || {};
    const second = comparison.segunda_opcion || null;
    const providersText = (comparison.proveedores || []).join(" - ");
    const statusText = comparison.estado_general || "sin_match";
    const bestProvider = best.proveedor || "Sin match";
    const bestProduct = best.producto_proveedor || "Sin match";
    const bestPrice = best.precio_por_base != null ? `${formatCurrency(best.precio_por_base)} / ${formatFamily(best.familia)}` : "Sin precio";
    const bestPresentation = best.precio_referencia != null ? formatCurrency(best.precio_referencia) : "-";
    const row = document.createElement("tr");
    row.innerHTML = `
      <td>
        <strong>${escapeHtml(comparison.producto_buena_vida || "-")}</strong>
        <span class="price-sub">${escapeHtml(comparison.codigo_buena_vida || "Sin codigo")}</span>
      </td>
      <td>
        <span class="price-main">${escapeHtml(bestProvider)}</span>
        <span class="price-sub">${escapeHtml(bestProduct)}</span>
      </td>
      <td>
        <span class="price-main">${escapeHtml(bestPrice)}</span>
        <span class="price-sub">${escapeHtml(bestPresentation)} la presentacion</span>
      </td>
      <td>
        ${second ? `<span class="price-main">${escapeHtml(second.proveedor || "-")}</span><span class="price-sub">${formatCurrency(second.precio_por_base)} / ${formatFamily(second.familia)}</span>` : `<span class="price-sub">${escapeHtml(providersText || "Sin segundo match")}</span>`}
      </td>
      <td>${escapeHtml(statusText)} · ${escapeHtml(String(comparison.cantidad_opciones || 0))} match(es)</td>
    `;
    matcherResultsBody.appendChild(row);
  });
}

function renderCatalogRefresh() {
  const campaign = dashboard?.catalog_refresh || {};
  const rows = campaign.providers || [];
  catalogRefreshBody.innerHTML = "";
  catalogRefreshHelp.textContent = campaign.summary || "Todavia no corriste la actualizacion general de catalogos.";

  if (!rows.length) {
    const row = document.createElement("tr");
    row.innerHTML = `<td colspan="5">Todavia no hay proveedores relevados para esta campana.</td>`;
    catalogRefreshBody.appendChild(row);
    return;
  }

  rows.forEach((item) => {
    const row = document.createElement("tr");
    const rawCampaignItem = catalogCampaignState.items[item.provider_id || ""] || null;
    const campaignItem = (
      rawCampaignItem?.status === "requiere_login" &&
      ["listo", "listo_con_sesion", "catalogo_disponible"].includes(item.status)
    ) ? null : rawCampaignItem;
    let effectiveStatus = campaignItem?.status || item.status || "pendiente";
    if (
      campaignItem?.status === "requiere_login" &&
      (item.status === "listo" || item.status === "catalogo_disponible")
    ) {
      effectiveStatus = item.status;
    }
    if (
      !campaignItem?.status &&
      effectiveStatus === "requiere_login" &&
      Number(item.catalog_count || 0) > 0
    ) {
      effectiveStatus = "catalogo_disponible";
    }
    const statusClass = `catalog-status catalog-status-${effectiveStatus}`;
    const countText = item.catalog_count
      ? `${item.catalog_count} producto(s)`
      : "Sin catalogo guardado";
    const actions = [];
    if (item.url) {
      actions.push(`<button type="button" class="quiet catalog-open-provider" data-provider-id="${escapeHtml(item.provider_id || "")}">${escapeHtml(catalogRefreshActionLabel(item))}</button>`);
    }
    row.innerHTML = `
      <td>
        <strong>${escapeHtml(item.provider_name || "-")}</strong>
        <span class="price-sub">${escapeHtml(item.provider_id || "-")}</span>
      </td>
      <td>${escapeHtml(item.engine || "-")}</td>
      <td>
        <span class="price-main">${escapeHtml(countText)}</span>
        <span class="price-sub">${formatTimestamp(item.updated_at)}</span>
      </td>
      <td><span class="${statusClass}">${escapeHtml(formatCatalogRefreshStatus(effectiveStatus))}</span></td>
      <td>
        <span class="price-sub">${escapeHtml(campaignItem?.message || item.message || "-")}</span>
        ${actions.length ? `<div class="catalog-actions">${actions.join("")}</div>` : ""}
      </td>
    `;
    const openButton = row.querySelector(".catalog-open-provider");
    if (openButton) {
      openButton.addEventListener("click", () => {
        const autoRun = item.status === "listo" || item.status === "listo_con_sesion" || item.status === "catalogo_disponible";
        openChrome(buildCatalogCampaignUrl(item.url || "", autoRun), item.chrome_profile_directory || "", item.provider_name || "Proveedor");
      });
    }
    catalogRefreshBody.appendChild(row);
  });
}

function formatCatalogRefreshStatus(value) {
  switch (value) {
    case "abriendo":
      return "Abriendo pestana";
    case "corriendo":
      return "Corriendo campana";
    case "esperando_revision":
      return "Esperando revision";
    case "catalogo_disponible":
      return "Catalogo disponible";
    case "listo_con_sesion":
      return "Listo con sesion";
    case "requiere_login":
      return "Falta login";
    case "requiere_mano_humana":
      return "Pide mano humana";
    case "listo":
      return "Listo para seguir";
    default:
      return value || "Pendiente";
  }
}

function catalogRefreshActionLabel(item) {
  if (item.status === "requiere_login" && Number(item.catalog_count || 0) > 0) {
    return "Abrir y actualizar";
  }
  if (item.status === "listo_con_sesion") {
    return "Abrir con sesion";
  }
  if (item.status === "requiere_login") {
    return "Abrir para login";
  }
  if (item.status === "listo" || item.status === "listo_con_sesion" || item.status === "catalogo_disponible") {
    return "Abrir y actualizar";
  }
  return "Abrir proveedor";
}

function buildCatalogCampaignUrl(rawUrl, autoRun = false) {
  try {
    const url = new URL(rawUrl);
    if (autoRun) {
      url.hash = "bv-auto=update-catalog";
    }
    return url.toString();
  } catch {
    return rawUrl;
  }
}

async function launchCatalogRefreshCampaign(campaign) {
  const providers = Array.isArray(campaign?.providers) ? campaign.providers : [];
  const autoProviders = providers.filter((item) => item.status === "listo" || item.status === "listo_con_sesion" || item.status === "catalogo_disponible");
  const loginProviders = providers.filter((item) => item.status === "requiere_login");
  let opened = 0;

  for (const item of autoProviders) {
    if (!item.url) continue;
    setCatalogCampaignItem(item.provider_id, {
      status: "abriendo",
      message: "Abriendo la tienda para intentar actualizar el catalogo...",
    });
    renderCatalogRefresh();
    await openChrome(buildCatalogCampaignUrl(item.url, true), item.chrome_profile_directory || "", item.provider_name || "Proveedor", false);
    setCatalogCampaignItem(item.provider_id, {
      status: "corriendo",
      message: "La pestana quedo abierta. El asistente web intenta actualizar el catalogo ahi.",
    });
    renderCatalogRefresh();
    opened += 1;
    await sleep(900);
  }

  for (const item of loginProviders) {
    if (!item.url) continue;
    setCatalogCampaignItem(item.provider_id, {
      status: "abriendo",
      message: "Abriendo la tienda para que hagas login y continues.",
    });
    renderCatalogRefresh();
    await openChrome(buildCatalogCampaignUrl(item.url, false), item.chrome_profile_directory || "", item.provider_name || "Proveedor", false);
    setCatalogCampaignItem(item.provider_id, {
      status: "esperando_revision",
      message: "Falta login o revision humana en esa pestana para seguir.",
    });
    renderCatalogRefresh();
    opened += 1;
    await sleep(900);
  }

  if (!opened) {
    return;
  }

  const loginCount = loginProviders.length;
  const autoCount = autoProviders.length;
  showToast(
    loginCount
      ? `Campana lanzada: ${autoCount} proveedor(es) intentan actualizar solos y ${loginCount} quedaron abiertos para login/manual.`
      : `Campana lanzada: ${autoCount} proveedor(es) abiertos para actualizar catalogo.`
  );
  statusPill.textContent = loginCount
    ? `Campana en curso: ${autoCount} automaticos y ${loginCount} con login/manual`
    : `Campana en curso: ${autoCount} proveedor(es) abiertos`;
}

function resetCatalogCampaignState() {
  catalogCampaignState = { running: false, items: {} };
}

function setCatalogCampaignItem(providerId, patch) {
  if (!providerId) return;
  catalogCampaignState.items[providerId] = {
    ...(catalogCampaignState.items[providerId] || {}),
    ...patch,
    updatedAt: new Date().toISOString(),
  };
}

function sleep(ms) {
  return new Promise((resolve) => window.setTimeout(resolve, ms));
}

function populateMatcherProviderFilter() {
  const providers = dashboard?.providers_config?.proveedores || [];
  const current = matcherFilterProvider.value;
  matcherFilterProvider.innerHTML = '<option value="">Todos los proveedores</option>';
  providers.forEach((provider) => {
    const option = document.createElement("option");
    option.value = provider.id || "";
    option.textContent = provider.nombre || provider.id || "Proveedor";
    matcherFilterProvider.appendChild(option);
  });
  matcherFilterProvider.value = current;
}

function setMatcherView(mode) {
  matcherAdminViewMode = mode;
  const isAnalysis = mode === "analysis";
  analysisView.hidden = !isAnalysis;
  matcherAdminView.hidden = isAnalysis;
  showAnalysisViewButton.className = isAnalysis ? "primary" : "quiet";
  showMatcherAdminViewButton.className = isAnalysis ? "quiet" : "primary";
}

async function loadMatcherAdminRows() {
  const params = new URLSearchParams();
  if (matcherFilterProvider.value) params.set("provider", matcherFilterProvider.value);
  if (matcherFilterStatus.value) params.set("status", matcherFilterStatus.value);
  if (matcherFilterQuery.value.trim()) params.set("q", matcherFilterQuery.value.trim());
  const response = await fetch(`/api/equivalences?${params.toString()}`);
  const payload = await response.json();
  matcherAdminRowsData = payload.equivalencias || [];
  if (selectedMatcherRecord) {
    const selectedKey = matcherRecordKey(selectedMatcherRecord);
    selectedMatcherRecord = matcherAdminRowsData.find((row) => matcherRecordKey(row) === selectedKey) || null;
  }
  renderMatcherAdmin();
}

function renderMatcherAdmin() {
  matcherAdminRows.innerHTML = "";
  if (!matcherAdminRowsData.length) {
    const row = document.createElement("tr");
    row.innerHTML = `<td colspan="5">No hay equivalencias para esos filtros.</td>`;
    matcherAdminRows.appendChild(row);
  } else {
    matcherAdminRowsData.forEach((rowData) => {
      const row = document.createElement("tr");
      row.className = `matcher-row${selectedMatcherRecord && matcherRecordKey(selectedMatcherRecord) === matcherRecordKey(rowData) ? " is-selected" : ""}`;
      row.innerHTML = `
        <td>
          <strong>${escapeHtml(rowData.producto_buena_vida || "-")}</strong>
          <span class="price-sub">${escapeHtml(rowData.codigo_buena_vida || "Sin codigo")}</span>
        </td>
        <td>
          <span class="price-main">${escapeHtml(rowData.proveedor || "-")}</span>
          <span class="price-sub">${escapeHtml(rowData.producto_proveedor || "-")}</span>
        </td>
        <td>${escapeHtml(rowData.estado || "-")}</td>
        <td>${escapeHtml(rowData.confianza || 0)}</td>
        <td>${escapeHtml(rowData.busqueda_usable || "-")}</td>
      `;
      row.addEventListener("click", () => {
        selectedMatcherRecord = rowData;
        renderMatcherAdmin();
        fillMatcherEditor(rowData);
      });
      matcherAdminRows.appendChild(row);
    });
  }

  if (!selectedMatcherRecord) {
    matcherEditorEmpty.hidden = false;
    matcherEditorForm.hidden = true;
  } else {
    matcherEditorEmpty.hidden = true;
    matcherEditorForm.hidden = false;
    fillMatcherEditor(selectedMatcherRecord);
  }
}

function fillMatcherEditor(record) {
  editorProveedor.value = record.proveedor || "";
  editorEstado.value = record.estado || "pendiente";
  editorCodigo.value = record.codigo_buena_vida || "";
  editorConfianza.value = record.confianza ?? 0;
  editorProductoBV.value = record.producto_buena_vida || "";
  editorProductoProveedor.value = record.producto_proveedor || "";
  editorBusquedaUsable.value = record.busqueda_usable || "";
  editorSkuProveedor.value = record.sku_proveedor || "";
  editorProductIdProveedor.value = record.product_id_proveedor || "";
  editorPrecioReferencia.value = record.precio_referencia || "";
  editorRequiereRevision.checked = Boolean(record.requiere_revision);
  editorUrlProveedor.value = record.url_proveedor || "";
  editorDescripcionProveedor.value = record.descripcion_proveedor || "";
  renderMatcherAlternatives(record);
}

function matcherRecordKey(record) {
  return [
    record.proveedor || "",
    record.codigo_buena_vida || "",
    record.producto_buena_vida || "",
  ].join("::");
}

function collectMatcherEditorPayload(forceConfirmed = false) {
  const estado = forceConfirmed ? "confirmado" : editorEstado.value;
  return {
    proveedor: editorProveedor.value.trim(),
    estado,
    codigo_buena_vida: editorCodigo.value.trim(),
    producto_buena_vida: editorProductoBV.value.trim(),
    producto_proveedor: editorProductoProveedor.value.trim(),
    busqueda_usable: editorBusquedaUsable.value.trim(),
    sku_proveedor: editorSkuProveedor.value.trim(),
    product_id_proveedor: editorProductIdProveedor.value.trim(),
    precio_referencia: editorPrecioReferencia.value.trim(),
    requiere_revision: forceConfirmed ? false : editorRequiereRevision.checked,
    url_proveedor: editorUrlProveedor.value.trim(),
    descripcion_proveedor: editorDescripcionProveedor.value.trim(),
    confianza: Number(editorConfianza.value || 0),
    origen: forceConfirmed ? "confirmado_desde_dashboard" : "calibrado_desde_dashboard",
  };
}

function normalizeMatcherKey(value) {
  return normalize(value).replace(/\s+/g, "");
}

function findProviderConfig(providerName) {
  const providers = dashboard?.providers_config?.proveedores || [];
  const wanted = normalizeMatcherKey(providerName);
  return providers.find((provider) => {
    const names = [provider.id, provider.nombre, ...(provider.aliases || [])].filter(Boolean);
    return names.some((name) => normalizeMatcherKey(name) === wanted);
  }) || null;
}

function isAlmacenDelCeliaco(providerName) {
  return normalizeMatcherKey(providerName) === normalizeMatcherKey("ALMACEN DEL CELIACO");
}

function resolveSupplierUrl(providerName, urlValue) {
  const url = String(urlValue || "").trim();
  if (!url) return "";
  const provider = findProviderConfig(providerName || "");
  if (isAlmacenDelCeliaco(providerName)) {
    const base = String(provider?.url || "https://tienda.almacendelceliaco.com.ar/").trim();
    try {
      const parsed = new URL(base, window.location.href);
      return `${parsed.origin}/index.php#`;
    } catch {
      return "https://tienda.almacendelceliaco.com.ar/index.php#";
    }
  }
  if (url.startsWith("http://") || url.startsWith("https://")) {
    return url;
  }
  const baseUrl = String(provider?.url || "").trim();
  if (baseUrl) {
    try {
      return new URL(url, baseUrl).toString();
    } catch {
      return baseUrl;
    }
  }
  try {
    return new URL(url, window.location.href).toString();
  } catch {
    return url;
  }
}

function buildRecordOpenUrl(record, useSuggestedUrl = true) {
  if (isAlmacenDelCeliaco(record.proveedor || "")) {
    return resolveSupplierUrl(record.proveedor || "", "");
  }
  if (useSuggestedUrl && record.url_proveedor) {
    return resolveSupplierUrl(record.proveedor || "", record.url_proveedor);
  }
  const provider = findProviderConfig(record.proveedor || "");
  if (provider?.url) {
    return resolveSupplierUrl(record.proveedor || "", provider.url);
  }
  return resolveSupplierUrl(record.proveedor || "", record.url_proveedor || "");
}

async function openSelectedMatcherRecord(useSuggestedUrl = true) {
  if (!selectedMatcherRecord) return;
  const url = buildRecordOpenUrl(selectedMatcherRecord, useSuggestedUrl);
  if (!url) {
    showToast("Este match todavia no tiene una URL para abrir.");
    return;
  }
  const provider = findProviderConfig(selectedMatcherRecord.proveedor || "");
  const profileDirectory = provider?.chrome_profile_directory_default || "";
  await openChrome(url, profileDirectory, selectedMatcherRecord.proveedor || "Proveedor");
}

async function prepareMatcherProviderQueue() {
  const providerName = getMatcherQueueProviderName();
  if (!providerName) {
    showToast("Elegí primero un producto o un proveedor para preparar la cola.");
    return;
  }
  const payload = await postJson("/api/matcher/provider-queue", { proveedor: providerName });
  dashboard = payload.dashboard || dashboard;
  matcher = dashboard?.matcher || matcher;
  await refreshDashboard();
  showToast(`Cola preparada para ${providerName}. Ya la podés abrir desde el panel activo.`);
}

function renderMatcherAlternatives(record) {
  const matcherState = matcher || {};
  const globalCatalog = matcherState.catalogo_global || {};
  const rows = globalCatalog.rows || [];
  const key = normalizeMatcherKey(`${record.codigo_buena_vida || ""} ${record.producto_buena_vida || ""}`);
  const productKey = normalizeMatcherKey(record.producto_buena_vida || "");
  const matches = [];

  rows.forEach((row) => {
    const rowKey = normalizeMatcherKey(`${row.codigo_buena_vida || ""} ${row.producto_buena_vida || ""}`);
    if (rowKey !== key && normalizeMatcherKey(row.producto_buena_vida || "") !== productKey) {
      return;
    }
    (row.opciones || []).forEach((option) => {
      const provider = option.proveedor || "-";
      if (normalizeMatcherKey(provider) === normalizeMatcherKey(record.proveedor || "")) return;
      matches.push({
        proveedor: provider,
        producto: option.producto_proveedor || "",
        estado: option.estado_match || "",
        confianza: option.confianza ?? 0,
        url: resolveSupplierUrl(provider, option.url_proveedor || ""),
      });
    });
  });

  matcherPreviewBody.innerHTML = "";
  if (!matches.length) {
    matcherPreviewTitle.textContent = "No hay otros proveedores para este producto.";
    const row = document.createElement("tr");
    row.innerHTML = `<td colspan="5">No encontré otros matches para este producto dentro de los catálogos cargados.</td>`;
    matcherPreviewBody.appendChild(row);
    return;
  }

  matcherPreviewTitle.textContent = `${matches.length} proveedor(es) mas tienen este producto.`;
  matches.slice(0, 6).forEach((match) => {
    const row = document.createElement("tr");
    row.innerHTML = `
      <td><strong>${escapeHtml(match.proveedor || "-")}</strong></td>
      <td>${escapeHtml(match.producto || "-")}</td>
      <td>${escapeHtml(match.estado || "-")}</td>
      <td>${escapeHtml(match.confianza || 0)}</td>
      <td>${match.url ? `<button type="button" class="quiet matcher-alt-open" data-url="${escapeHtml(match.url)}">Abrir ficha</button>` : '<span class="price-sub">Sin URL</span>'}</td>
    `;
    matcherPreviewBody.appendChild(row);
  });

  matcherPreviewBody.querySelectorAll(".matcher-alt-open").forEach((button) => {
    button.addEventListener("click", async () => {
      const url = button.dataset.url || "";
      if (!url) return;
      const provider = findProviderConfig(record.proveedor || "");
      const profileDirectory = provider?.chrome_profile_directory_default || "";
      await openChrome(url, profileDirectory, record.proveedor || "Proveedor");
    });
  });
}

function getMatcherQueueProviderName() {
  if (selectedMatcherRecord?.proveedor) {
    return selectedMatcherRecord.proveedor;
  }
  const providerId = String(matcherFilterProvider.value || "").trim();
  if (providerId) {
    const provider = (dashboard?.providers_config?.proveedores || []).find((item) => {
      return String(item?.id || "") === providerId;
    });
    if (provider) {
      return provider.nombre || provider.id || providerId;
    }
    return providerId;
  }
  return "";
}

async function saveMatcherRecord(forceConfirmed = false) {
  if (!selectedMatcherRecord) return;
  const payload = collectMatcherEditorPayload(forceConfirmed);
  const result = await postJson("/api/equivalences/upsert", payload);
  matcher = result.matcher || matcher;
  await loadMatcherAdminRows();
  await refreshMatcherSummary();
  renderMatcher();
  showToast(forceConfirmed ? "Equivalencia confirmada desde el dashboard." : "Cambios del matcheador guardados.");
}

function activeOrder() {
  const orders = dashboard?.session?.orders || [];
  const activeId = dashboard?.session?.active_order_id || "";
  return orders.find((order) => order.order_id === activeId) || null;
}

function setStep(step) {
  document.querySelectorAll(".step").forEach((node) => {
    node.classList.toggle("is-active", node.dataset.step === String(step));
  });
}

function showToast(message) {
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => {
    toast.hidden = true;
  }, 3200);
}

function downloadJson(value, filename) {
  const blob = new Blob([JSON.stringify(value, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}

async function openChrome(url, profileDirectory, supplierName, showFeedback = true) {
  try {
    const response = await fetch("/api/open-chrome", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ url, profile_directory: profileDirectory }),
    });
    const payload = await response.json();
    if (!payload.ok) throw new Error(payload.error || "No se pudo abrir Chrome.");
    if (showFeedback) {
      showToast(profileDirectory ? `${supplierName} abierto con el perfil configurado.` : `${supplierName} abierto en Chrome.`);
    }
  } catch (error) {
    window.open(url, "_blank", "noopener");
    if (showFeedback) {
      showToast("No pude abrir Chrome desde la app; abri el proveedor en una pestana nueva.");
    }
  }
}

async function postJson(url, body) {
  const response = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const payload = await response.json();
  if (!payload.ok) {
    throw new Error(payload.error || "No se pudo completar la operacion.");
  }
  return payload;
}

function formatTimestamp(value) {
  if (!value) return "Pendiente";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("es-AR", {
    dateStyle: "short",
    timeStyle: "short",
  }).format(date);
}

function formatCurrency(value) {
  const amount = Number(value);
  if (!Number.isFinite(amount)) return "-";
  return new Intl.NumberFormat("es-AR", {
    style: "currency",
    currency: "ARS",
    maximumFractionDigits: 2,
  }).format(amount);
}

function formatFamily(value) {
  if (value === "peso") return "kg";
  if (value === "volumen") return "l";
  if (value === "unidad") return "u";
  return value || "base";
}

function normalize(value) {
  return String(value || "")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim();
}

function safeSlug(value) {
  return normalize(value).replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "") || "archivo";
}

function escapeHtml(value) {
  return String(value || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

init();



