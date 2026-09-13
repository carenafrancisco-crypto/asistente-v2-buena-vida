// ==UserScript==
// @name         Buena Vida - Asistente Web Unificado
// @namespace    buena-vida
// @version      0.2.0
// @description  Asistente web unificado para proveedores. La compra final queda a cargo de Tati.
// @match        https://distribuidorapepino.com.ar/*
// @match        https://www.distribuidorapepino.com.ar/*
// @match        https://babkadistribuidora.com.ar/*
// @match        https://www.babkadistribuidora.com.ar/*
// @match        https://distribuidoraqtv.com.ar/*
// @match        https://www.distribuidoraqtv.com.ar/*
// @match        https://conscienciav.adhoc.ar/*
// @match        https://conscienciav.com/*
// @match        https://www.conscienciav.com/*
// @match        https://alimentoszucchi.com.ar/*
// @match        https://www.alimentoszucchi.com.ar/*
// @match        https://tienda.almacendelceliaco.com.ar/*
// @match        https://nutrerfoods.com/*
// @match        https://www.nutrerfoods.com/*
// @match        https://bensordistribuidora.com.ar/*
// @match        https://www.bensordistribuidora.com.ar/*
// @match        https://cvnatural.com/*
// @match        https://www.cvnatural.com/*
// @grant        none
// ==/UserScript==

(function () {
  "use strict";

  const LOCAL_SERVER = "http://127.0.0.1:8765";

  const PROVIDERS = [
    {
      id: "pepino",
      name: "Pepino",
      aliases: ["PEPINO", "DISTRIBUIDORA PEPINO"],
      engine: "odoo",
      hosts: ["distribuidorapepino.com.ar", "www.distribuidorapepino.com.ar"],
      themeColor: "#789270",
    },
    {
      id: "babka",
      name: "Babka",
      aliases: ["BABKA", "DISTRIBUIDORA BABKA"],
      engine: "odoo",
      hosts: ["babkadistribuidora.com.ar", "www.babkadistribuidora.com.ar"],
      themeColor: "#7a8b64",
    },
    {
      id: "qtv",
      name: "QTV",
      aliases: ["QTV", "DISTRIBUIDORA QTV"],
      engine: "odoo",
      hosts: ["distribuidoraqtv.com.ar", "www.distribuidoraqtv.com.ar"],
      themeColor: "#789270",
    },
    {
      id: "conscienciav",
      name: "Consciencia V",
      aliases: ["CONSCIENCIA V", "CONCIENCIA VEGANA", "CONSCIENCIA VEGANA", "CONSCIENCIAV"],
      engine: "odoo",
      hosts: ["conscienciav.adhoc.ar", "conscienciav.com", "www.conscienciav.com"],
      themeColor: "#6f8d77",
    },
    {
      id: "zucchi",
      name: "Zucchi",
      aliases: ["ZUCCHI", "ALIMENTOS ZUCCHI"],
      engine: "woocommerce",
      hosts: ["alimentoszucchi.com.ar", "www.alimentoszucchi.com.ar"],
      themeColor: "#789270",
    },
    {
      id: "almacen_del_celiaco",
      name: "Almacen del Celiaco",
      aliases: ["ALMACEN DEL CELIACO"],
      engine: "php_custom",
      hosts: ["tienda.almacendelceliaco.com.ar"],
      themeColor: "#8b7760",
    },
    {
      id: "nutrerfoods",
      name: "Nutrer Foods",
      aliases: ["NUTRER FOODS"],
      engine: "php_api_custom",
      hosts: ["nutrerfoods.com", "www.nutrerfoods.com"],
      themeColor: "#7f8664",
    },
    {
      id: "bensor_distribuidora",
      name: "Bensor",
      aliases: ["BENSOR", "BENSOR DISTRIBUIDORA"],
      engine: "woocommerce_flatsome",
      hosts: ["bensordistribuidora.com.ar", "www.bensordistribuidora.com.ar"],
      themeColor: "#6e8070",
    },
    {
      id: "cv_natural",
      name: "CV Natural",
      aliases: ["CV NATURAL"],
      engine: "php_api_custom_angular",
      hosts: ["cvnatural.com", "www.cvnatural.com"],
      themeColor: "#768a84",
    },
  ];

  const provider = detectProvider();
  if (!provider) {
    return;
  }

  const PANEL_ID = `bv-web-panel-${provider.id}`;
  const PREFIX = `bv-web-${provider.id}`;
  const STORAGE_PREFIX = `buenaVidaWebAssistant:${provider.id}`;
  const PANEL_VISIBLE_KEY = `${STORAGE_PREFIX}:panelVisible`;
  const SEARCH_MODE_KEY = `${STORAGE_PREFIX}:searchMode`;
  const state = {
    pedido: loadJson(`${STORAGE_PREFIX}:pedido`, []),
    indice: Number(localStorage.getItem(`${STORAGE_PREFIX}:indice`) || 0),
    log: loadJson(`${STORAGE_PREFIX}:log`, []),
    auto: loadJson(`${STORAGE_PREFIX}:auto`, null),
    ultimoCatalogo: loadJson(`${STORAGE_PREFIX}:catalogo`, []),
    ultimoResultadoBusqueda: loadJson(`${STORAGE_PREFIX}:busqueda`, []),
  };
  const runtime = {
    dialogResolver: null,
    activity: null,
    health: null,
    searchMode: localStorage.getItem(SEARCH_MODE_KEY) || "auto",
    hydratingMatches: new Set(),
  };

  const ENGINE_ADAPTERS = {
    odoo: createOdooAdapter(),
    woocommerce: createWooCommerceAdapter(),
    woocommerce_flatsome: createBensorAdapter(),
    php_custom: createAlmacenDelCeliacoAdapter(),
    php_api_custom: createNutrerFoodsAdapter(),
    php_api_custom_angular: createCvNaturalAdapter(),
  };

  const adapter = ENGINE_ADAPTERS[provider.engine];
  if (!adapter) {
    return;
  }

  function detectProvider() {
    const host = location.hostname.toLowerCase();
    return PROVIDERS.find((item) => item.hosts.includes(host)) || null;
  }

  function loadJson(key, fallback) {
    try {
      return JSON.parse(localStorage.getItem(key) || "null") || fallback;
    } catch {
      return fallback;
    }
  }

  function saveState() {
    localStorage.setItem(`${STORAGE_PREFIX}:pedido`, JSON.stringify(state.pedido));
    localStorage.setItem(`${STORAGE_PREFIX}:indice`, String(state.indice));
    localStorage.setItem(`${STORAGE_PREFIX}:log`, JSON.stringify(state.log));
    if (state.auto) {
      localStorage.setItem(`${STORAGE_PREFIX}:auto`, JSON.stringify(state.auto));
    } else {
      localStorage.removeItem(`${STORAGE_PREFIX}:auto`);
    }
    localStorage.setItem(`${STORAGE_PREFIX}:catalogo`, JSON.stringify(state.ultimoCatalogo || []));
    localStorage.setItem(`${STORAGE_PREFIX}:busqueda`, JSON.stringify(state.ultimoResultadoBusqueda || []));
    renderStatus();
  }

  function normalizeText(value) {
    return String(value || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .trim();
  }

  function normalizeProductKey(value) {
    return normalizeText(value).replace(/[^a-z0-9]+/g, " ").replace(/\s+/g, " ").trim();
  }

  function providerLabels() {
    return [provider.id, provider.name, ...(provider.aliases || [])]
      .map((value) => normalizeText(String(value || "").replace(/[_-]+/g, " ")))
      .filter(Boolean);
  }

  function providerLabelMatches(value) {
    const normalized = normalizeText(String(value || "").replace(/[_-]+/g, " "));
    if (!normalized) {
      return false;
    }
    return providerLabels().some((label) => normalized === label || normalized.includes(label) || label.includes(normalized));
  }

  function payloadProviderLabels(payload) {
    const providerBlock = payload?.contract?.proveedor || payload?.proveedor || {};
    const summary = payload?.summary || {};
    const order = payload?.order || payload?.pedido || {};
    return [
      providerBlock.id,
      providerBlock.nombre,
      providerBlock.nombre_pedido,
      providerBlock.adaptador,
      summary.proveedor,
      order.proveedor,
      payload?.order?.proveedor,
    ].filter(Boolean);
  }

  function payloadProviderName(payload) {
    return String(payloadProviderLabels(payload).find((value) => !["odoo", "woocommerce", "web"].includes(normalizeText(value))) || "").trim();
  }

  function payloadMatchesCurrentProvider(payload) {
    const labels = payloadProviderLabels(payload);
    return !labels.length || labels.some((label) => providerLabelMatches(label));
  }

  async function confirmProviderMismatch(payload, sourceLabel) {
    if (payloadMatchesCurrentProvider(payload)) {
      return true;
    }
    const pedidoProveedor = payloadProviderName(payload) || "otro proveedor";
    return confirmPanel(
      "Pedido de otro proveedor",
      `Estas en ${provider.name}, pero ${sourceLabel} parece ser de ${pedidoProveedor}.\n\nLo podes cargar igual si queres usar esos productos con este proveedor, pero te aviso para no mezclar pedidos por error.`,
      "Cargar igual",
      "Cancelar"
    );
  }

  function centralCatalogProductMatchesProvider(product) {
    return [
      product?.proveedor,
      product?.proveedor_2,
      product?.proveedor_dux,
      product?.proveedor_principal,
      product?.supplier,
    ].some((value) => providerLabelMatches(value));
  }

  function centralCatalogProductToOrderItem(product) {
    return {
      producto: product.producto || product.nombre || product.descripcion || "",
      cantidad: "",
      observaciones: "traido desde catalogo Dux para matcheo manual",
      codigo_buena_vida: product.codigo || product.cod_item || product.sku || "",
      estado: "pendiente",
      origen: "catalogo_dux_proveedor",
    };
  }

  function escapeHtml(value) {
    return String(value || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function parsePedido(text) {
    const trimmed = String(text || "").trim();
    if (!trimmed) {
      return [];
    }

    if (trimmed.startsWith("[") || trimmed.startsWith("{")) {
      try {
        const parsed = JSON.parse(trimmed);
        const products = Array.isArray(parsed) ? parsed : parsed.items || parsed.productos || [];
        return products
          .map((item) => {
            const match = item.match_proveedor || item.match || {};
            return {
              producto: item.producto_interno || item.producto || item.descripcion || item.nombre || "",
              cantidad: item.cantidad?.texto || item.cantidad || item.cantidad_a_pedir?.texto || item.cantidad_a_pedir || "",
              observaciones: item.observaciones || "",
              codigo_buena_vida: item.sku_interno || item.codigo || "",
              estado: item.estado || "pendiente",
              match_proveedor: match && typeof match === "object" ? match : null,
            };
          })
          .filter((item) => item.producto);
      } catch {
        notify("No pude leer el JSON pegado.");
        return [];
      }
    }

    return trimmed
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean)
      .map((line) => {
        const parts = line.split("|").map((part) => part.trim());
        return {
          producto: parts[0] || "",
          cantidad: parts[1] || "",
          observaciones: parts.slice(2).join(" | "),
          codigo_buena_vida: "",
          estado: "pendiente",
        };
      })
      .filter((item) => item.producto);
  }

  function mapPayloadToPedido(payload) {
    const items = payload?.contract?.items || payload?.items || payload?.productos || [];
    return (Array.isArray(items) ? items : [])
      .map((item) => {
        const match = item.match_proveedor || item.match || null;
        return {
          producto: item.producto_interno || item.producto || item.descripcion || item.nombre || "",
          cantidad: item.cantidad?.texto || item.cantidad || item.cantidad_a_pedir?.texto || item.cantidad_a_pedir || "",
          observaciones: item.observaciones || "",
          codigo_buena_vida: item.sku_interno || item.codigo || "",
          estado: item.estado || "pendiente",
          match_proveedor: match && typeof match === "object" ? match : null,
        };
      })
      .filter((item) => item.producto);
  }

  function currentItem() {
    return state.pedido[state.indice] || null;
  }

  function matchForItem(item) {
    const match = item?.match_proveedor || item?.match || null;
    return match && typeof match === "object" ? match : null;
  }

  function isUsableSearchValue(value) {
    const text = String(value || "").trim();
    const normalized = normalizeText(text);
    if (!normalized) {
      return false;
    }
    if (normalized.length <= 1) {
      return false;
    }
    if (normalized === "x" || normalized === "*") {
      return false;
    }
    if (normalized.includes("resultados de busqueda")) {
      return false;
    }
    return true;
  }

  function searchTermForItem(item) {
    if (runtime.searchMode === "id") {
      return searchIdForItem(item) || searchSkuForItem(item) || searchNameForItem(item);
    }
    if (runtime.searchMode === "sku") {
      return searchSkuForItem(item) || searchNameForItem(item);
    }
    if (runtime.searchMode === "name") {
      return searchNameForItem(item) || searchSkuForItem(item);
    }
    const match = matchForItem(item);
    const candidates = [
      match?.busqueda_usable,
      match?.nombre,
      match?.producto_proveedor,
      match?.sku,
      match?.product_id,
      item?.producto,
    ];
    return String(candidates.find((candidate) => isUsableSearchValue(candidate)) || "").trim();
  }

  function setSearchMode(mode) {
    runtime.searchMode = mode;
    localStorage.setItem(SEARCH_MODE_KEY, mode);
    updateSearchModeButtons();
    setSearchDraft();
  }

  function updateSearchModeButtons() {
    const nameButton = document.querySelector(`#${PREFIX}-search-name`);
    const skuButton = document.querySelector(`#${PREFIX}-search-sku`);
    const idButton = document.querySelector(`#${PREFIX}-search-id`);
    if (nameButton) {
      nameButton.dataset.active = runtime.searchMode === "name" ? "true" : "false";
    }
    if (skuButton) {
      skuButton.dataset.active = runtime.searchMode === "sku" ? "true" : "false";
    }
    if (idButton) {
      idButton.dataset.active = runtime.searchMode === "id" ? "true" : "false";
    }
  }

  function searchNameForItem(item) {
    const match = matchForItem(item);
    const candidates = [
      match?.nombre,
      match?.producto_proveedor,
      item?.producto,
      match?.busqueda_usable,
    ];
    return String(candidates.find((candidate) => isUsableSearchValue(candidate)) || "").trim();
  }

  function cvNaturalProductIdFromUrl(url) {
    const match = String(url || "").match(/\/producto\/(\d+)/i);
    return match ? match[1] : "";
  }

  function searchIdForItem(item) {
    const match = matchForItem(item);
    const candidates = [
      match?.product_id,
      match?.product_id_proveedor,
      cvNaturalProductIdFromUrl(match?.url || match?.url_proveedor),
    ];
    return String(candidates.find((candidate) => isUsableSearchValue(candidate)) || "").trim();
  }

  function searchSkuForItem(item) {
    const match = matchForItem(item);
    const candidates = provider.id === "cv_natural"
      ? [match?.sku, match?.sku_proveedor]
      : [
          match?.sku,
          match?.sku_proveedor,
          match?.product_id,
          match?.product_id_proveedor,
          match?.busqueda_usable,
          item?.codigo_buena_vida,
        ];
    return String(candidates.find((candidate) => isUsableSearchValue(candidate)) || "").trim();
  }

  function matchFromEquivalenceRecord(record) {
    if (!record || typeof record !== "object") {
      return null;
    }
    return {
      estado: record.estado || "confirmado",
      confianza: Number(record.confianza || 1),
      requiere_revision: Boolean(record.requiere_revision),
      busqueda_usable: record.busqueda_usable || record.sku_proveedor || record.producto_proveedor || "",
      metodo_busqueda: record.metodo_busqueda || "",
      product_id: record.product_id_proveedor || record.product_id || cvNaturalProductIdFromUrl(record.url_proveedor || record.url),
      sku: record.sku_proveedor || record.sku || "",
      nombre: record.producto_proveedor || record.nombre || "",
      descripcion: record.descripcion_proveedor || record.descripcion || "",
      url: record.url_proveedor || record.url || "",
      precio: record.precio_referencia || record.precio || "",
      probable_fuera_de_catalogo: Boolean(record.probable_fuera_de_catalogo),
      ultima_vez_visto: record.ultima_vez_visto || "",
      reaparecido_pendiente_revision: Boolean(record.reaparecido_pendiente_revision),
    };
  }

  async function hydrateMatchFromGlobalEquivalences(item) {
    if (!item) {
      return null;
    }
    const existing = matchForItem(item);
    if (existing) {
      return existing;
    }
    const query = String(item.producto || item.codigo_buena_vida || "").trim();
    if (!query) {
      return null;
    }
    let payload = await getFromLocal(`/api/equivalences?provider=${encodeURIComponent(provider.name)}&q=${encodeURIComponent(query)}`);
    let rows = Array.isArray(payload?.equivalencias) ? payload.equivalencias : [];
    if (!rows.length && provider.id) {
      payload = await getFromLocal(`/api/equivalences?provider=${encodeURIComponent(provider.id)}&q=${encodeURIComponent(query)}`);
      rows = Array.isArray(payload?.equivalencias) ? payload.equivalencias : [];
    }
    const normalizedProduct = normalizeProductKey(item.producto || "");
    const record =
      rows.find((row) => normalizeProductKey(row.producto_buena_vida || "") === normalizedProduct && row.usable_directo !== false) ||
      rows.find((row) => row.usable_directo !== false && !row.requiere_revision) ||
      rows[0];
    const match = matchFromEquivalenceRecord(record);
    if (match) {
      item.match_proveedor = match;
      if (match.estado === "confirmado" && item.estado === "pendiente") {
        item.estado = "equivalencia_confirmada";
      }
      saveState();
    }
    return match;
  }

  async function searchSkuForItemResolved(item) {
    let term = searchSkuForItem(item);
    if (term) {
      return term;
    }
    await hydrateMatchFromGlobalEquivalences(item);
    term = searchSkuForItem(item);
    return term;
  }

  function ensureCurrentMatchHydrated() {
    const item = currentItem();
    if (!item || matchForItem(item)) {
      return;
    }
    const key = `${provider.id}:${state.indice}:${normalizeProductKey(item.producto || "")}`;
    if (runtime.hydratingMatches.has(key)) {
      return;
    }
    runtime.hydratingMatches.add(key);
    hydrateMatchFromGlobalEquivalences(item)
      .then((match) => {
        runtime.hydratingMatches.delete(key);
        if (match) {
          renderStatus();
        }
      })
      .catch(() => runtime.hydratingMatches.delete(key));
  }

  function directIdentifierUrlForItem(item, term, mode) {
    if (mode !== "id" || provider.id !== "cv_natural") {
      return "";
    }
    const match = matchForItem(item);
    const productId = String(match?.product_id || match?.product_id_proveedor || "").trim();
    const typedId = String(term || "").trim();
    if (!/^\d+$/.test(typedId)) {
      return "";
    }
    return productId && typedId === productId && match?.url
      ? match.url
      : new URL(`/producto/${encodeURIComponent(typedId)}`, location.origin).toString();
  }

  function canOpenConfirmedUrlDirectly() {
    return provider.engine !== "odoo";
  }

  function shouldOpenConfirmedMatchDirectly(match) {
    if (provider.id === "almacen_del_celiaco" && match?.metodo_busqueda === "nombre") {
      return false;
    }
    return canOpenConfirmedUrlDirectly();
  }

  function cartUrlForProvider() {
    switch (provider.engine) {
      case "odoo":
        return `${location.origin}/shop/cart`;
      case "woocommerce":
      case "woocommerce_flatsome":
        return `${location.origin}/cart`;
      case "php_custom":
        return `${location.origin}/carrito.php`;
      case "php_api_custom":
      case "php_api_custom_angular":
        return `${location.origin}/carrito`;
      default:
        return "";
    }
  }

  function inferredPendingReason(item) {
    if (!item) return "pendiente";
    if (item.motivo_pendiente) return item.motivo_pendiente;
    if (item.estado === "cargado") return "";
    const match = matchForItem(item);
    const estado = normalizeText(`${item.estado || ""} ${match?.estado || ""}`);
    if (!match) return "sin equivalencia confirmada";
    if (estado.includes("confirmad")) return "pendiente de cargar o revisar en carrito";
    if (match?.url || isUsableSearchValue(match?.nombre) || isUsableSearchValue(match?.busqueda_usable)) {
      return "tiene sugerencia guardada para revisar";
    }
    return "pendiente de revisar";
  }

  function pendingItems() {
    return state.pedido
      .map((item, index) => ({ item, index, motivo: inferredPendingReason(item) }))
      .filter(({ item }) => !["cargado", "equivalencia_confirmada", "confirmado", "tratado"].includes(String(item.estado || "")));
  }

  function matchGroupOrder(item) {
    const estado = String(item?.estado || "").toLowerCase();
    const match = matchForItem(item);
    const matchEstado = String(match?.estado || "").toLowerCase();
    const matchConfirmado = matchEstado === "confirmado" || (Number(match?.confianza) >= 1 && match?.requiere_revision !== true);
    if (estado === "equivalencia_confirmada" || estado === "confirmado" || estado === "tratado" || matchConfirmado) {
      return 0;
    }
    if (match && (match.url || isUsableSearchValue(match.nombre) || isUsableSearchValue(match.busqueda_usable))) {
      return 1;
    }
    return 2;
  }

  function matchCoverage() {
    const counts = [0, 0, 0];
    state.pedido.forEach((item) => {
      counts[matchGroupOrder(item)] += 1;
    });
    const total = state.pedido.length;
    const percentages = total
      ? counts.map((count) => Math.round((count / total) * 100))
      : [0, 0, 0];
    const widths = total
      ? counts.map((count) => (count / total) * 100)
      : [0, 0, 0];
    return { counts, percentages, widths, total };
  }

  function sortPedidoByMatchGroup(pedido) {
    if (!Array.isArray(pedido) || pedido.length <= 1) return pedido;
    const indexed = pedido.map((item, originalIndex) => ({ item, originalIndex, group: matchGroupOrder(item) }));
    indexed.sort((a, b) => {
      if (a.group !== b.group) return a.group - b.group;
      return a.originalIndex - b.originalIndex;
    });
    return indexed.map(({ item }) => item);
  }

  function groupLabel(group) {
    if (group === 0) return "Coincide";
    if (group === 1) return "Sugerencia";
    return "Sin match";
  }

  function findInOrder(query) {
    const q = normalizeText(String(query || ""));
    if (!q || q.length < 2) return [];
    return state.pedido
      .map((item, index) => ({ item, index }))
      .filter(({ item }) => {
        const name = normalizeText(item.producto || "");
        const code = normalizeText(item.codigo_buena_vida || item.codigo || "");
        return name.includes(q) || code.includes(q);
      })
      .slice(0, 25);
  }

  function renderFindResults(query) {
    const container = document.querySelector(`#${PREFIX}-find-results`);
    if (!container) return;
    if (!query || !String(query).trim()) {
      container.dataset.open = "false";
      container.innerHTML = "";
      return;
    }
    const results = findInOrder(query);
    if (!results.length) {
      container.dataset.open = "true";
      container.innerHTML = `<div class="small" style="padding:6px;color:#888">Sin coincidencias en el pedido.</div>`;
      return;
    }
    container.dataset.open = "true";
    container.innerHTML = results.map(({ item, index }) => {
      const group = matchGroupOrder(item);
      return `
        <button class="find-row" type="button" data-index="${index}">
          <span class="find-group" data-group="${group}">${escapeHtml(groupLabel(group))}</span>
          <span>
            <strong>${escapeHtml(item.producto || "")}</strong>
            <div class="find-meta">${escapeHtml(item.cantidad || "sin cantidad")}${item.codigo_buena_vida ? ` &middot; ${escapeHtml(item.codigo_buena_vida)}` : ""}</div>
          </span>
        </button>`;
    }).join("");
    container.querySelectorAll(".find-row").forEach((node) => {
      node.addEventListener("click", () => {
        const idx = Number(node.dataset.index);
        if (Number.isFinite(idx)) {
          state.indice = idx;
          saveState();
          renderStatus();
          const input = document.querySelector(`#${PREFIX}-find-in-order`);
          if (input) input.value = "";
          container.dataset.open = "false";
          container.innerHTML = "";
          notify(`Saltando a: ${state.pedido[idx]?.producto || ""}`);
        }
      });
    });
  }

  function goToPending(index) {
    state.indice = index;
    saveState();
    notify(`Pendiente seleccionado: ${currentItem()?.producto || ""}`);
  }

  function choosePendingAlternative(index) {
    goToPending(index);
    searchCurrentItem();
  }

  function setVisible(id, visible) {
    const node = document.querySelector(`#${id}`);
    if (node) {
      node.dataset.visible = visible ? "true" : "false";
    }
  }

  function quantityNumber(raw) {
    const match = String(raw || "").match(/([0-9]+(?:[,.][0-9]+)?)/);
    return match ? match[1].replace(",", ".") : "";
  }

  function sleep(ms) {
    return new Promise((resolve) => window.setTimeout(resolve, ms));
  }

  function firstDefined(...values) {
    return values.find((value) => value !== undefined && value !== null && value !== "");
  }

  function toArray(value) {
    if (Array.isArray(value)) {
      return value;
    }
    if (value && Array.isArray(value.data)) {
      return value.data;
    }
    if (value && Array.isArray(value.items)) {
      return value.items;
    }
    if (value && Array.isArray(value.productos)) {
      return value.productos;
    }
    return [];
  }

  function deepArrayCandidates(value, depth = 0, seen = new Set()) {
    if (!value || depth > 5 || seen.has(value)) {
      return [];
    }
    seen.add(value);
    if (Array.isArray(value)) {
      return [value];
    }
    if (typeof value !== "object") {
      return [];
    }
    const arrays = [];
    Object.values(value).forEach((entry) => {
      arrays.push(...deepArrayCandidates(entry, depth + 1, seen));
    });
    return arrays;
  }

  function bestProductArray(value) {
    const direct = toArray(value);
    if (direct.length) {
      return direct;
    }
    const arrays = deepArrayCandidates(value);
    if (!arrays.length) {
      return [];
    }
    return arrays
      .map((array) => ({
        array,
        score: array.reduce((total, item) => {
          if (!item || typeof item !== "object") {
            return total;
          }
          if (firstDefined(item.nombre, item.name, item.descripcion, item.titulo, item.title, item.nombreProducto, item.producto)) {
            return total + 3;
          }
          if (firstDefined(item.id, item.product_id, item.idproducto, item.codigo, item.cod)) {
            return total + 1;
          }
          return total;
        }, 0),
      }))
      .sort((left, right) => right.score - left.score || right.array.length - left.array.length)[0]?.array || [];
  }

  function downloadJson(filename, payload) {
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = filename;
    link.click();
    window.setTimeout(() => URL.revokeObjectURL(link.href), 800);
  }

  async function copyJsonToClipboard(payload, okMessage) {
    try {
      await navigator.clipboard.writeText(JSON.stringify(payload, null, 2));
      notify(okMessage);
    } catch {
      notify("No pude copiar al portapapeles.");
    }
  }

  async function postToLocal(path, payload) {
    if (typeof chrome !== "undefined" && chrome.runtime?.sendMessage) {
      try {
        if (path === "/api/catalog/save") {
          const result = await chrome.runtime.sendMessage({
            type: "BV_SAVE_CATALOG",
            provider: provider.id,
            productos: payload?.productos || [],
          });
          return result?.ok ? result.payload || result : null;
        }
        if (path === "/api/equivalences/save") {
          const result = await chrome.runtime.sendMessage({
            type: "BV_SAVE_EQUIVALENCE",
            equivalencia: payload || {},
          });
          console.warn(`[BV postToLocal] sendMessage result:`, JSON.stringify(result));
          return result?.ok ? result.payload || result : null;
        }
        if (path === "/api/equivalences/undo") {
          const result = await chrome.runtime.sendMessage({
            type: "BV_UNDO_EQUIVALENCE",
            undo: payload || {},
          });
          return result?.ok ? result.payload || result : null;
        }
      } catch (e) {
        console.warn(`[BV postToLocal] sendMessage threw:`, e?.message || e);
        // fallback al fetch directo
      }
    }
    try {
      const response = await fetch(`${LOCAL_SERVER}${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const json = await response.json().catch(() => ({}));
      console.warn(`[BV postToLocal] direct fetch status=${response.status} ok=${response.ok} json=`, JSON.stringify(json));
      return response.ok && json.ok ? json : null;
    } catch (e) {
      console.warn(`[BV postToLocal] direct fetch threw:`, e?.message || e);
      return null;
    }
  }

  async function getFromLocal(path) {
    if (typeof chrome !== "undefined" && chrome.runtime?.sendMessage) {
      try {
        const result = await chrome.runtime.sendMessage({ type: "BV_GET", path });
        if (result?.ok !== false && result?.payload) return result.payload;
      } catch {}
    }
    try {
      const response = await fetch(`${LOCAL_SERVER}${path}`, { cache: "no-store" });
      const json = await response.json().catch(() => ({}));
      return response.ok && json?.ok !== false ? json : null;
    } catch {
      return null;
    }
  }

  async function getCurrentOrderFromLocal() {
    if (typeof chrome !== "undefined" && chrome.runtime?.sendMessage) {
      try {
        const result = await chrome.runtime.sendMessage({ type: "BV_GET_CURRENT_ORDER" });
        if (result?.ok && result.payload) {
          return result.payload;
        }
      } catch {
        // fallback al fetch directo
      }
    }
    try {
      const response = await fetch(`${LOCAL_SERVER}/api/current-order`, { cache: "no-store" });
      const payload = await response.json();
      return response.ok && payload?.ok !== false ? payload : null;
    } catch {
      return null;
    }
  }

  async function parseXlsxWithLocal(file) {
    const bytes = Array.from(new Uint8Array(await file.arrayBuffer()));
    if (typeof chrome !== "undefined" && chrome.runtime?.sendMessage) {
      try {
        const result = await chrome.runtime.sendMessage({
          type: "BV_PARSE_XLSX",
          filename: file.name || "pedido.xlsx",
          bytes,
        });
        if (result?.ok && result.payload) {
          return result.payload;
        }
        throw new Error(result?.payload?.error || result?.error || "No pude leer el Excel.");
      } catch (error) {
        throw error;
      }
    }
    const response = await fetch(`${LOCAL_SERVER}/api/parse-xlsx?filename=${encodeURIComponent(file.name || "pedido.xlsx")}`, {
      method: "POST",
      headers: { "Content-Type": "application/octet-stream" },
      body: new Uint8Array(bytes),
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || payload?.ok === false) {
      throw new Error(payload?.error || "No pude leer el Excel.");
    }
    return payload;
  }

  async function getDuxCatalogFromLocal() {
    if (typeof chrome !== "undefined" && chrome.runtime?.sendMessage) {
      try {
        const result = await chrome.runtime.sendMessage({ type: "BV_GET_DUX_CATALOG" });
        if (result?.ok && result.payload) {
          return result.payload;
        }
      } catch {
        // fallback al fetch directo
      }
    }
    try {
      const response = await fetch(`${LOCAL_SERVER}/api/catalog/dux`, { cache: "no-store" });
      const payload = await response.json();
      return response.ok && payload?.ok !== false ? payload : null;
    } catch {
      return null;
    }
  }

  async function getHealthFromLocal() {
    if (typeof chrome !== "undefined" && chrome.runtime?.sendMessage) {
      try {
        const result = await chrome.runtime.sendMessage({ type: "BV_GET_HEALTH" });
        if (result?.ok && result.payload) {
          return result.payload;
        }
      } catch {
        // fallback al fetch directo
      }
    }
    try {
      const response = await fetch(`${LOCAL_SERVER}/api/health`, { cache: "no-store" });
      const payload = await response.json();
      return response.ok && payload?.ok !== false ? payload : null;
    } catch {
      return null;
    }
  }

  function logAction(accion, extra = {}) {
    const item = currentItem();
    state.log.push({
      fecha: new Date().toISOString(),
      accion,
      proveedor: provider.id,
      producto_pedido: item?.producto || "",
      cantidad: item?.cantidad || "",
      pagina: location.href,
      ...extra,
    });
    saveState();
  }

  function addLogEntry(entry) {
    state.log.push({ fecha: new Date().toISOString(), ...entry });
    if (state.log.length > 80) {
      state.log = state.log.slice(state.log.length - 80);
    }
  }

  // El asistente NUNCA compra: deja el carrito armado y Tati confirma. Ningun buscador de
  // botones puede devolver un control de compra/checkout, aunque los selectores especificos
  // fallen y se caiga al fallback por texto.
  const PURCHASE_TEXT_RE = /\b(comprar|finalizar|checkout|pagar|pago|confirmar\s+(pedido|compra)|realizar\s+pedido|procesar\s+pedido|enviar\s+pedido|proceder)\b/;
  const PURCHASE_HREF_RE = /(checkout|payment|\/pago|confirmar|finalizar|order\/confirm)/i;

  function isPurchaseControl(node) {
    if (!node) return false;
    const label = normalizeText(`${node.textContent || ""} ${node.getAttribute("aria-label") || ""} ${node.getAttribute("title") || ""} ${node.getAttribute("name") || ""}`);
    if (PURCHASE_TEXT_RE.test(label)) return true;
    const href = node.getAttribute && node.getAttribute("href");
    if (href && PURCHASE_HREF_RE.test(href)) return true;
    const form = node.closest && node.closest("form[action]");
    return Boolean(form && PURCHASE_HREF_RE.test(form.getAttribute("action") || ""));
  }

  // Todo click del asistente pasa por aca. Los adaptadores por proveedor eligen sus
  // botones con selectores propios (aria-label, mat-dialog-close) y se salteaban el
  // control de compra: un solo selector generico que enganche el boton equivocado y
  // el asistente compra solo. Nunca llamar node.click() directo.
  function clickSeguro(node, donde) {
    if (!node) return false;
    if (isPurchaseControl(node)) {
      console.error(`[BV] BLOQUEADO: ${donde || "click"} apuntaba a un control de compra:`,
        (node.getAttribute && node.getAttribute("aria-label")) || node.textContent || node);
      return false;
    }
    node.click();
    return true;
  }

  function findButtonByText(selectors, fragments) {
    for (const selector of selectors) {
      const found = Array.from(document.querySelectorAll(selector)).find((node) => {
        // BV-FIX: never match buttons inside our own panel - infinite recursion when
        // the page button has not rendered yet and the panel's "Agregar" matched.
        if (node.closest && node.closest(`#${PANEL_ID}`)) return false;
        if (isPurchaseControl(node)) return false;
        if (node.tagName === "A") {
          const href = (node.getAttribute("href") || "").trim();
          if (/^(tel:|whatsapp:|mailto:|javascript:)/i.test(href)) return false;
        }
        const label = normalizeText(node.textContent);
        return fragments.some((fragment) => label.includes(fragment));
      });
      if (found) {
        return found;
      }
    }
    return null;
  }

  function genericFindSearchInput() {
    return document.querySelector('input[name="search"]')
      || document.querySelector(".oe_search_box")
      || document.querySelector('input[type="search"]')
      || document.querySelector('input[name="s"]')
      || document.querySelector('input[name="bus"]')
      || document.querySelector('input[name="textBuscador"]')
      || document.querySelector('input[placeholder*="Buscar" i]')
      || document.querySelector('input[placeholder*="buscar" i]');
  }

  function genericSearch(term) {
    const input = genericFindSearchInput();
    if (!input) {
      return false;
    }
    input.focus();
    input.value = term;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
    const form = input.closest("form");
    if (form) {
      form.submit();
      return true;
    }
    input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
    input.dispatchEvent(new KeyboardEvent("keyup", { key: "Enter", bubbles: true }));
    const button = findButtonByText(["button", "input[type='submit']", "a"], ["buscar", "search"]);
    if (button) {
      button.click();
    }
    return true;
  }

  function setInputLikeUser(input, value) {
    input.focus();
    const proto = input instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    const setter = Object.getOwnPropertyDescriptor(proto, "value")?.set;
    if (setter) {
      setter.call(input, value);
    } else {
      input.value = value;
    }
    input.dispatchEvent(new Event("input", { bubbles: true, composed: true }));
    input.dispatchEvent(new Event("change", { bubbles: true, composed: true }));
  }

  function genericFindQuantityInput() {
    const candidates = [
      "input.js_quantity",
      "input.quantity",
      "input.qty",
      "input[name='add_qty']",
      "input[name='quantity']",
      "form[action*='/shop/cart/update'] input[type='number']",
      "form[action*='/shop/cart/update'] input[type='text']",
      "input[type='number']",
    ];
    for (const selector of candidates) {
      const node = document.querySelector(selector);
      if (node && !node.closest(`#${PANEL_ID}`)) {
        return node;
      }
    }
    return null;
  }

  function genericPrepareQuantity(raw) {
    const input = genericFindQuantityInput();
    const qty = quantityNumber(raw);
    if (!input || !qty) {
      return false;
    }
    setInputLikeUser(input, String(qty));
    return true;
  }

  function genericFindAddButton() {
    const specific = [
      "#add_to_cart",
      "a#add_to_cart",
      ".js_add_cart_json",
      ".json-add2cart",
      ".add_to_cart_products_item",
      "a.a-submit.add_to_cart_products_item",
      "form[action*='/shop/cart/update'] .a-submit",
      "form[action*='/shop/cart/update'] button[type='submit']",
      "form[action*='/shop/cart/update'] a.btn",
      ".single_add_to_cart_button",
      ".add_to_cart_button",
      "button[name='add-to-cart']",
      "a.ajax_add_to_cart",
      "button.o_wsale_add_to_cart",
      "[data-add-to-cart]",
      "[aria-label*='Carrito' i]",
      "[aria-label*='cart' i]",
      "[title*='Carrito' i]",
    ];
    for (const selector of specific) {
      const nodes = Array.from(document.querySelectorAll(selector));
      const node = nodes.find((el) => {
        if (el.closest(`#${PANEL_ID}`)) return false;
        if (isPurchaseControl(el)) return false;
        if (el.tagName === "A") {
          const href = (el.getAttribute("href") || "").trim();
          if (/^(tel:|whatsapp:|mailto:|javascript:)/i.test(href)) return false;
        }
        return true;
      });
      if (node) {
        return node;
      }
    }
    // "comprar" NO va en esta lista: en la pagina del carrito ese boton compra de verdad.
    return findButtonByText(
      [
        ".a-submit",
        "button[type='submit']",
        "button",
        "a.btn",
        "button.btn",
      ],
      ["agregar", "anadir", "añadir", "sumar", "al carrito"]
    );
  }

  function readCartCount() {
    const nodes = document.querySelectorAll(
      ".my_cart_quantity, .o_wsale_my_cart_quantity, .cart-contents .count, .wc-block-mini-cart__badge, .cart-count, .basket-item-count, [data-cart-count], .header-cart-count, .fa-shopping-cart + sup, .header-cart .count, .mat-badge-content, app-cart-icon .badge, [class*='cart'] [class*='badge']"
    );
    for (const node of nodes) {
      const raw = (node.textContent || node.getAttribute("data-cart-count") || "").replace(/[^0-9]/g, "");
      if (raw) {
        return Number(raw) || 0;
      }
    }
    return null;
  }

  async function waitForCartIncrement(baseline, timeoutMs = 5000) {
    if (baseline == null) {
      await sleep(1200);
      return true;
    }
    const start = Date.now();
    while (Date.now() - start < timeoutMs) {
      const current = readCartCount();
      if (current != null && current > baseline) {
        return true;
      }
      await sleep(200);
    }
    return false;
  }

  function genericExtractCurrentProduct() {
    const titleNode = document.querySelector("h1.product_title, h1[itemprop='name'], h1, .product_title, .page-title, .product-name, .nombre-producto");
    const skuNode = document.querySelector(".sku, [itemprop='sku'], [data-product_sku]");
    const priceNode = document.querySelector(".price .amount, .woocommerce-Price-amount, .oe_currency_value, .price");
    const quantityInput = genericFindQuantityInput();
    const addButton = genericFindAddButton();
    const productId = firstDefined(
      quantityInput?.getAttribute("data-product_id"),
      addButton?.getAttribute("data-product_id"),
      addButton?.value,
      document.querySelector("input[name='add-to-cart']")?.value,
      document.querySelector("input[name='product_id']")?.value
    );
    return {
      product_id: String(productId || "").trim(),
      sku: String(firstDefined(skuNode?.textContent, skuNode?.getAttribute("data-product_sku")) || "").trim(),
      nombre: String(titleNode?.textContent || document.title || "").trim(),
      precio: String(priceNode?.textContent || "").trim(),
      url: location.href,
      descripcion: "",
    };
  }

  function scrapeVisibleProducts() {
    const rows = Array.from(document.querySelectorAll(".product, .product-small, .products .type-product, .item-producto, .card-product"));
    return rows.map((node, index) => {
      const title = node.querySelector("h2, h3, .product-title, .woocommerce-loop-product__title, .name, .titulo, a");
      const price = node.querySelector(".price, .amount, .precio");
      const link = title?.closest("a") || node.querySelector("a[href]");
      const productId = firstDefined(
        node.getAttribute("data-product_id"),
        node.querySelector("[data-product_id]")?.getAttribute("data-product_id"),
        link?.getAttribute("data-product_id")
      );
      return {
        product_id: String(productId || `${provider.id}-${index}`),
        sku: "",
        nombre: String(title?.textContent || "").trim(),
        precio: String(price?.textContent || "").trim(),
        moneda: "ARS",
        url: link?.href || "",
        imagen: node.querySelector("img")?.src || "",
        pagina_origen: location.href,
      };
    }).filter((item) => item.nombre);
  }

  function scrapeProductsFromDoc(doc, pageUrl = location.href) {
    const rows = Array.from(doc.querySelectorAll(".product, .product-small, .products .type-product, .item-producto, .card-product, li.product"));
    return rows.map((node, index) => {
      const title = node.querySelector("h2, h3, .product-title, .woocommerce-loop-product__title, .name, .titulo, a");
      const price = node.querySelector(".price, .amount, .precio");
      const link = title?.closest("a") || node.querySelector("a[href]");
      const productId = firstDefined(
        node.getAttribute("data-product_id"),
        node.querySelector("[data-product_id]")?.getAttribute("data-product_id"),
        link?.getAttribute("data-product_id")
      );
      return {
        product_id: String(productId || `${provider.id}-${index}`),
        sku: "",
        nombre: String(title?.textContent || "").trim(),
        precio: String(price?.textContent || "").trim(),
        moneda: "ARS",
        url: link ? new URL(link.getAttribute("href") || "", pageUrl).toString() : "",
        imagen: node.querySelector("img")?.src || "",
        pagina_origen: pageUrl,
      };
    }).filter((item) => item.nombre);
  }

  function scrapeNutrerProductsFromDoc(doc, pageUrl = location.href) {
    const rows = Array.from(doc.querySelectorAll([
      "article",
      ".card",
      ".item",
      ".col",
      ".content-productos .col",
      ".content-productos .item",
      ".content-productos article",
      ".content-productos .card",
      ".products .col",
      ".products article",
      ".productos .col",
      ".productos article",
      ".col-producto",
      ".producto",
      ".swiper-slide",
      "[class*='product']",
      "[class*='producto']",
      "a[href*='/producto']",
      "a[href*='/productos']",
    ].join(", ")));
    const products = rows.map((node, index) => {
      const card = node.closest("article, .card, .producto, .product, .item, .col, .swiper-slide") || node;
      const link = card.querySelector("a[href*='/producto'], a[href*='/productos/'], a[href*='detalle'], a.btn, a") || (node.tagName === "A" ? node : null);
      const title = card.querySelector("h1, h2, h3, h4, .title, .titulo, .nombre, strong") || link;
      const price = card.querySelector(".price, .precio, .amount, .valor, .importe, [class*='precio']");
      const image = card.querySelector("img");
      const maybeName = String(title?.textContent || image?.getAttribute("alt") || "").trim();
      const href = link?.getAttribute("href") || "";
      const productId = firstDefined(
        card.getAttribute("data-id"),
        card.getAttribute("data-product"),
        link?.getAttribute("data-id"),
        href.match(/(\d{2,})/)?.[1]
      );
      return {
        product_id: String(productId || `${provider.id}-${index}`),
        sku: "",
        nombre: maybeName,
        precio: String(price?.textContent || "").trim(),
        moneda: "ARS",
        url: href ? new URL(href, pageUrl).toString() : "",
        imagen: image?.src || "",
        pagina_origen: pageUrl,
      };
    }).filter((item) => {
      const normalizedName = normalizeText(item.nombre);
      const href = String(item.url || "");
      if (!item.nombre || normalizedName === "ver mas") {
        return false;
      }
      if (["comprar", "agregar", "carrito", "promociones", "productos", "snacks", "bebidas"].includes(normalizedName)) {
        return false;
      }
      if (normalizedName.length <= 3) {
        return false;
      }
      return href.includes("/producto") || href.includes("/productos/");
    });
    if (products.length) {
      return uniqueProducts(products);
    }

    const cardsFromButtons = Array.from(doc.querySelectorAll("a, button"))
      .filter((node) => {
        const label = normalizeText(node.textContent || "");
        return label === "ver mas";
      })
      .map((button, index) => {
        const card = button.closest("article, .card, .col, .item, .producto, .swiper-slide, div");
        if (!card) {
          return null;
        }
        const title = card.querySelector("h2, h3, h4, strong, .title, .titulo");
        const price = card.querySelector(".price, .precio, .amount, .valor, .importe");
        const link = card.querySelector("a[href]") || (button.tagName === "A" ? button : null);
        const image = card.querySelector("img");
        const name = String(title?.textContent || "").trim();
        if (!name) {
          return null;
        }
        return {
          product_id: String(
            firstDefined(
              card.getAttribute("data-id"),
              card.getAttribute("data-product"),
              link?.getAttribute("data-id"),
              link?.getAttribute("href")?.match(/(\d{2,})/)?.[1]
            ) || `${provider.id}-btn-${index}`
          ),
          sku: "",
          nombre: name,
          precio: String(price?.textContent || "").trim(),
          moneda: "ARS",
          url: link?.getAttribute("href") ? new URL(link.getAttribute("href"), pageUrl).toString() : "",
          imagen: image?.src || "",
          pagina_origen: pageUrl,
        };
      })
      .filter(Boolean);
    if (cardsFromButtons.length) {
      return uniqueProducts(cardsFromButtons);
    }
    return scrapeProductsFromDoc(doc, pageUrl);
  }

  function scrapeCvNaturalProductsFromDoc(doc, pageUrl = location.href) {
    const rows = Array.from(doc.querySelectorAll([
      "app-product-card-landscape",
      "mat-card.product-regular",
      "mat-card.product-featured",
      ".product-card",
      ".card-producto",
      ".producto-card",
      ".producto",
      ".products .col",
      ".products article",
      ".swiper-slide",
      "[class*='product']",
      "[class*='producto']",
    ].join(", ")));
    const products = rows.map((node, index) => {
      const title = node.querySelector("h3.product-name a, h2, h3, h4, .title, .titulo, strong, .name");
      const priceAmount = node.querySelector(".product-price-amount, .price, .precio, .amount, .valor, .importe");
      const priceCurrency = node.querySelector(".product-price-currency");
      const link = node.querySelector("a[href*='producto'], a[href*='productos'], a[href]");
      const image = node.querySelector("img");
      const name = String(title?.textContent || link?.textContent || "").trim();
      const href = link?.getAttribute("href") || "";
      const productId = firstDefined(
        node.getAttribute("data-id"),
        node.getAttribute("data-product"),
        link?.getAttribute("data-id"),
        href.match(/(\d{2,})/)?.[1]
      );
      return {
        product_id: String(productId || `${provider.id}-cv-${index}`),
        sku: "",
        nombre: name,
        precio: String(priceAmount?.textContent || "").trim(),
        moneda: String(priceCurrency?.textContent || "ARS").trim() || "ARS",
        url: href ? new URL(href, pageUrl).toString() : "",
        imagen: image?.src || "",
        pagina_origen: pageUrl,
      };
    }).filter((item) => item.nombre && normalizeText(item.nombre) !== "agregar");
    return products.length ? uniqueProducts(products) : scrapeProductsFromDoc(doc, pageUrl);
  }

  async function fetchDoc(url) {
    const response = await fetch(url, { credentials: "include" });
    if (!response.ok) {
      throw new Error(`No pude leer ${url}`);
    }
    const html = await response.text();
    return new DOMParser().parseFromString(html, "text/html");
  }

  async function crawlWooCommerceCatalog(startUrl) {
    const queue = [new URL(startUrl, location.origin).toString()];
    const seen = new Set();
    const products = [];
    while (queue.length && seen.size < 80) {
      const url = queue.shift();
      if (!url || seen.has(url)) {
        continue;
      }
      seen.add(url);
      try {
        const doc = await fetchDoc(url);
        products.push(...scrapeProductsFromDoc(doc, url));
        doc.querySelectorAll("a[href*='/product-category/'], a[href*='product_cat='], .woocommerce-pagination a[href], .page-numbers a[href]").forEach((node) => {
          const href = node.getAttribute("href") || "";
          if (!href) {
            return;
          }
          try {
            const nextUrl = new URL(href, url).toString();
            if (!seen.has(nextUrl)) {
              queue.push(nextUrl);
            }
          } catch {
            // ignore invalid links
          }
        });
      } catch {
        // continue with the next page
      }
      await sleep(120);
    }
    return uniqueProducts(products);
  }

  async function crawlManyCatalogEntrypoints(startUrls) {
    const merged = [];
    for (const startUrl of startUrls) {
      try {
        const batch = await crawlWooCommerceCatalog(startUrl);
        if (batch.length) {
          merged.push(...batch);
          if (batch.length > 5) {
            break;
          }
        }
      } catch {
        // keep trying other entrypoints
      }
      await sleep(120);
    }
    return uniqueProducts(merged);
  }

  function scrapeOdooProductsFromDoc(doc, pageUrl = location.href) {
    const allShopLinks = Array.from(doc.querySelectorAll("a[href*='/shop/']"));
    const productLinks = allShopLinks.filter((link) => {
      const href = link.getAttribute("href") || "";
      if (/^\/shop\/?(\?|$|#)/.test(href)) return false;
      return /\/shop\/product\/\d+/.test(href)
        || /\/shop\/[^?#]*-\d+(?:[?#/]|$)/.test(href);
    });
    const seenContainers = new Set();
    const products = [];
    productLinks.forEach((link, index) => {
      const card = link.closest(".oe_product, [itemtype*='schema.org/Product'], [itemtype*='Product'], form[action*='/shop/cart/update'], .o_wsale_product_grid_wrapper > div, tr.o_wsale_product_grid_wrapper td, .card, li, article") || link.parentElement;
      if (!card || seenContainers.has(card)) {
        return;
      }
      seenContainers.add(card);
      const href = link.getAttribute("href") || "";
      const legacyMatch = href.match(/\/shop\/product\/(\d+)/);
      const modernMatch = href.match(/\/shop\/[^?#]*-(\d+)(?:[?#/]|$)/);
      const productId = (legacyMatch?.[1])
        || (modernMatch?.[1])
        || card.getAttribute("data-product-id")
        || card.getAttribute("data-product_id")
        || link.getAttribute("data-product-id")
        || "";
      const title = card.querySelector(".o_wsale_product_information h6 a, .o_wsale_product_information a, h5 a, h6 a, .product_summary a, .oe_product_name, .product-title, h3 a, h4 a, h2 a, a strong")
        || link.querySelector("h5, h6, h3, h4, h2, strong, span")
        || link;
      const priceEl = card.querySelector(".product_price .oe_currency_value, .product_price, .oe_price .oe_currency_value, .oe_price, .price, .oe_currency_value");
      const image = card.querySelector("img");
      const rawName = String(title?.textContent || image?.getAttribute("alt") || "").replace(/\s+/g, " ").trim();
      const name = rawName.replace(/^Carrito de compras$/i, "").trim();
      if (!name || name.length < 3) {
        return;
      }
      products.push({
        product_id: String(productId || `${provider.id}-odoo-${index}`),
        sku: "",
        nombre: name,
        precio: String(priceEl?.textContent || "").replace(/\s+/g, " ").trim(),
        moneda: "ARS",
        url: href ? new URL(href, pageUrl).toString() : "",
        imagen: image?.src || "",
        pagina_origen: pageUrl,
      });
    });
    if (products.length) {
      return uniqueProducts(products);
    }
    return scrapeProductsFromDoc(doc, pageUrl);
  }

  async function crawlOdooCatalog(startUrl, onProgress = null) {
    const startAbs = new URL(startUrl, location.origin).toString();
    const queue = [startAbs];
    const seen = new Set();
    const products = [];
    while (queue.length && seen.size < 200) {
      const url = queue.shift();
      if (!url || seen.has(url)) {
        continue;
      }
      seen.add(url);
      try {
        const doc = await fetchDoc(url);
        const found = scrapeOdooProductsFromDoc(doc, url);
        products.push(...found);
        if (typeof onProgress === "function") {
          onProgress({ pagesSeen: seen.size, queueRemaining: queue.length, productsSoFar: uniqueProducts(products).length, lastUrl: url });
        }
        doc.querySelectorAll(".pagination a[href], .o_wsale_pagination a[href], .page-item a[href], a[href*='/shop/page/'], a[href*='?page='], a[href*='&page=']").forEach((node) => {
          const href = node.getAttribute("href") || "";
          if (!href) {
            return;
          }
          try {
            const nextUrl = new URL(href, url).toString();
            if (!seen.has(nextUrl) && (nextUrl.includes("/shop") || nextUrl.includes("page="))) {
              queue.push(nextUrl);
            }
          } catch {
            // ignore
          }
        });
      } catch {
        // continue with next page
      }
      await sleep(120);
    }
    return uniqueProducts(products);
  }

  async function crawlOdooEntrypoints(startUrls, onProgress = null) {
    const merged = [];
    for (let i = 0; i < startUrls.length; i += 1) {
      const startUrl = startUrls[i];
      try {
        const batch = await crawlOdooCatalog(startUrl, (info) => {
          if (typeof onProgress === "function") {
            onProgress({ ...info, entrypoint: startUrl, entrypointIndex: i + 1, entrypointTotal: startUrls.length });
          }
        });
        if (batch.length) {
          merged.push(...batch);
          if (batch.length > 5) {
            break;
          }
        }
      } catch {
        // try next entrypoint
      }
      await sleep(120);
    }
    return uniqueProducts(merged);
  }

  async function fetchWooStoreApiCatalog(root = location.origin, maxPages = 40) {
    const products = [];
    for (let page = 1; page <= maxPages; page += 1) {
      try {
        const response = await fetch(`${root}/wp-json/wc/store/products?per_page=100&page=${page}`, {
          credentials: "include",
        });
        if (!response.ok) {
          break;
        }
        const payload = await response.json();
        if (!Array.isArray(payload) || !payload.length) {
          break;
        }
        const batch = payload.map((item) => {
          const prices = item.prices || {};
          let price = firstDefined(prices.price, prices.regular_price, item.price, item.regular_price) || "";
          if (price && prices.currency_minor_unit !== undefined) {
            price = String(Number(price) / Math.pow(10, Number(prices.currency_minor_unit || 0)));
          }
          return {
            product_id: String(firstDefined(item.id, item.product_id) || "").trim(),
            sku: String(firstDefined(item.sku) || "").trim(),
            nombre: String(firstDefined(item.name, item.nombre, item.title) || "").trim(),
            descripcion: String(firstDefined(item.short_description, item.description) || "").trim(),
            precio: String(price).trim(),
            moneda: String(firstDefined(prices.currency_code, item.currency, "ARS") || "ARS").trim(),
            url: String(firstDefined(item.permalink, item.url, item.link) || "").trim(),
            imagen: String(firstDefined(item.images?.[0]?.src, item.image?.src) || "").trim(),
            categoria: Array.isArray(item.categories) ? item.categories.map((category) => category.name).filter(Boolean).join(", ") : "",
            pagina_origen: `${root}/wp-json/wc/store/products`,
          };
        }).filter((item) => item.nombre);
        if (!batch.length) {
          break;
        }
        products.push(...batch);
      } catch {
        break;
      }
      await sleep(120);
    }
    return uniqueProducts(products);
  }

  async function fetchNutrerCatalogFromAgrupadores() {
    const products = [];
    let emptyStreak = 0;
    for (let agrupadorId = 1; agrupadorId <= 80; agrupadorId += 1) {
      try {
        const response = await fetch(`/index/getProductoDeAgrupador/${agrupadorId}`, { credentials: "include" });
        const text = await response.text();
        let batch = [];
        try {
          const payload = JSON.parse(text);
          batch = extractNutrerProductsFromPayload(payload);
        } catch {
          const html = text;
          const doc = new DOMParser().parseFromString(html, "text/html");
          batch = scrapeNutrerProductsFromDoc(doc, response.url || location.href);
        }
        if (batch.length) {
          products.push(...batch);
          emptyStreak = 0;
        } else {
          emptyStreak += 1;
        }
      } catch {
        emptyStreak += 1;
      }
      if (emptyStreak >= 10 && products.length) {
        break;
      }
      await sleep(120);
    }
    return uniqueProducts(products);
  }

  function extractNutrerProductsFromPayload(payload) {
    const rawProducts = [];
    const agrupadorProducts = payload?.datos?.agrupadorProducto;
    if (Array.isArray(agrupadorProducts)) {
      agrupadorProducts.forEach((entry) => {
        if (entry?.producto && typeof entry.producto === "object") {
          rawProducts.push(entry.producto);
        }
      });
    }
    if (!rawProducts.length) {
      rawProducts.push(...bestProductArray(payload));
    }
    return rawProducts.map(normalizeNutrerProduct).filter((item) => item.nombre);
  }

  function normalizeNutrerProduct(item) {
    const normalized = normalizeCatalogProduct(item || {});
    normalized.product_id = normalized.product_id || String(firstDefined(item?.idproducto, item?.id, item?.producto) || "").trim();
    normalized.sku = normalized.sku || String(firstDefined(item?.sku, item?.codigoInterno, item?.codigoBarra) || "").trim();
    normalized.nombre = normalized.nombre || String(firstDefined(item?.titulo, item?.descripcion, item?.nombre, item?.name) || "").trim();
    const priceRow = Array.isArray(item?.precios) ? item.precios[0] : null;
    normalized.precio = firstDefined(normalized.precio, priceRow?.precioFormat, priceRow?.precio, item?.precio, item?.price) || "";
    normalized.moneda = String(firstDefined(priceRow?.moneda?.iso, normalized.moneda, "ARS") || "ARS").trim();
    normalized.url = normalized.url || inferNutrerProductLink(item);
    normalized.imagen = normalized.imagen || String(firstDefined(item?.imagen?.url, item?.imagen, item?.foto, item?.image) || "").trim();
    return normalized;
  }

  function extractSessionTokenFromStorage() {
    const candidates = [];
    const stores = [];
    try {
      stores.push(window.localStorage);
    } catch {}
    try {
      stores.push(window.sessionStorage);
    } catch {}
    for (const store of stores) {
      try {
        for (let index = 0; index < store.length; index += 1) {
          const key = store.key(index);
          if (!key) {
            continue;
          }
          const value = store.getItem(key);
          if (!value) {
            continue;
          }
          candidates.push({ key, value });
        }
      } catch {
        // ignore storage access issues
      }
    }
    for (const candidate of candidates) {
      const normalizedKey = normalizeText(candidate.key);
      const looksRelevant = ["auth", "token", "authorization", "sesion", "session", "usuario"].some((fragment) =>
        normalizedKey.includes(fragment)
      );
      if (!looksRelevant) {
        continue;
      }
      const raw = String(candidate.value || "").trim();
      if (!raw) {
        continue;
      }
      try {
        const parsed = JSON.parse(raw);
        const nestedToken = firstDefined(
          parsed?.MyAuthorization,
          parsed?.myAuthorization,
          parsed?.authorization,
          parsed?.auth,
          parsed?.token,
          parsed?.data?.MyAuthorization,
          parsed?.data?.token,
          parsed?.user?.token
        );
        if (nestedToken) {
          return String(nestedToken);
        }
        const nestedJwt = JSON.stringify(parsed).match(/eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9._-]+\.[A-Za-z0-9._-]+/);
        if (nestedJwt?.[0]) {
          return nestedJwt[0];
        }
      } catch {
        // plain string value below
      }
      const plainJwt = raw.match(/eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9._-]+\.[A-Za-z0-9._-]+/);
      if (plainJwt?.[0]) {
        return plainJwt[0];
      }
      if (raw.length > 12 && !raw.startsWith("{") && !raw.startsWith("[")) {
        return raw;
      }
    }
    return "";
  }

  function buildCvNaturalApiHeaders() {
    const headers = {
      "Content-Type": "application/json;charset=UTF-8",
    };
    const token = extractSessionTokenFromStorage();
    if (token) {
      headers.MyAuthorization = token;
    }
    return headers;
  }

  function cvNaturalFindVisibleSearchInput() {
    const candidates = Array.from(document.querySelectorAll([
      "input[type='search']",
      "input[type='text']",
      "input.mat-input-element",
      "input[formcontrolname]",
      "input[placeholder*='buscar' i]",
      "textarea",
    ].join(",")));
    return candidates.find((input) => {
      if (input.closest(`#${PANEL_ID}`)) return false;
      const form = input.closest("form");
      if (form) {
        const meta = `${form.id || ""} ${form.className || ""} ${form.action || ""}`.toLowerCase();
        if (/newsletter|contact|login|registro|suscri/.test(meta)) return false;
      }
      const rect = input.getBoundingClientRect();
      const text = normalizeText(`${input.placeholder || ""} ${input.getAttribute("aria-label") || ""} ${input.value || ""}`);
      const inSearchArea = Boolean(input.closest("app-nav, app-header, header, nav, [class*='search'], [class*='buscar']"));
      return inSearchArea ? rect.width > 40 : (rect.width > 80 && rect.height > 20) || text.includes("buscar");
    }) || null;
  }

  function cvNaturalPendingSearchKey() {
    return `${STORAGE_PREFIX}:cvNaturalPendingVisibleSearch`;
  }

  function cvNaturalVisibleSearch(term) {
    const cleanTerm = String(term || "").trim();
    if (!cleanTerm) {
      return false;
    }
    if (!location.pathname.includes("/buscar")) {
      localStorage.setItem(cvNaturalPendingSearchKey(), cleanTerm);
      location.href = `${location.origin}/buscar`;
      return true;
    }
    const input = cvNaturalFindVisibleSearchInput();
    if (!input) {
      notify("No encontre el buscador visible de CV Natural.");
      return false;
    }
    setInputLikeUser(input, cleanTerm);
    input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", code: "Enter", bubbles: true, composed: true }));
    input.dispatchEvent(new KeyboardEvent("keyup", { key: "Enter", code: "Enter", bubbles: true, composed: true }));
    const button = findButtonByText(["button", "a", ".mat-button-wrapper"], ["buscar"]);
    if (button && !button.closest(`#${PANEL_ID}`)) {
      button.click();
    }
    notify(`Buscando en CV Natural como si fuera manual: ${cleanTerm}`);
    return true;
  }

  function cvNaturalOpenFirstVisibleDetail() {
    if (provider.id !== "cv_natural") {
      return false;
    }
    const candidates = Array.from(document.querySelectorAll("button, a, .mat-button-wrapper"))
      .filter((node) => !node.closest(`#${PANEL_ID}`))
      .filter((node) => normalizeText(node.textContent).includes("ver detalles"));
    const target = candidates.find((node) => {
      const rect = node.getBoundingClientRect();
      return rect.width > 20 && rect.height > 10;
    });
    if (!target) {
      return false;
    }
    return clickSeguro(target, "cv_natural ver detalles");
  }

  function runPendingCvNaturalVisibleSearch() {
    if (provider.id !== "cv_natural" || !location.pathname.includes("/buscar")) return;
    if (state.auto?.active) return; // processAutoLoad handles the search during autoload
    const key = cvNaturalPendingSearchKey();
    const term = localStorage.getItem(key);
    if (!term) return;
    window.setTimeout(() => {
      if (cvNaturalVisibleSearch(term)) {
        localStorage.removeItem(key);
      }
    }, 650);
  }

  async function fetchJsonMaybe(url, options = {}) {
    const response = await fetch(url, {
      credentials: "include",
      ...options,
    });
    const text = await response.text();
    let payload = null;
    try {
      payload = JSON.parse(text);
    } catch {
      payload = null;
    }
    return { ok: response.ok, status: response.status, payload, text, response };
  }

  function normalizeCvNaturalProduct(item) {
    const normalized = normalizeCatalogProduct(item || {});
    normalized.product_id = normalized.product_id || String(firstDefined(item?.id, item?.product_id, item?.idproducto, item?.productId) || "");
    normalized.nombre = normalized.nombre || String(firstDefined(item?.nombreProducto, item?.producto, item?.denominacion, item?.name) || "").trim();
    normalized.precio = firstDefined(normalized.precio, item?.precioVenta, item?.precioFinal, item?.importe, item?.price) || "";
    normalized.imagen = normalized.imagen || String(firstDefined(item?.imagen, item?.image, item?.foto, item?.picture) || "").trim();
    if (!normalized.url && normalized.product_id) {
      const slug = normalizeText(normalized.nombre).replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "");
      normalized.url = `https://www.cvnatural.com/producto/${encodeURIComponent(normalized.product_id)}${slug ? `/${slug}` : ""}`;
    }
    return normalized;
  }

  function extractNumericIdsFromPayload(payload, aliases) {
    const arrays = deepArrayCandidates(payload);
    const ids = [];
    arrays.forEach((array) => {
      array.forEach((item) => {
        if (!item || typeof item !== "object") {
          return;
        }
        const value = firstDefined(...aliases.map((alias) => item?.[alias]));
        const number = Number(value);
        if (Number.isFinite(number) && number > 0) {
          ids.push(number);
        }
      });
    });
    return Array.from(new Set(ids));
  }

  async function fetchCvNaturalIds(endpoint, aliases) {
    const { ok, status, payload } = await fetchJsonMaybe(endpoint, {
      method: "GET",
      headers: buildCvNaturalApiHeaders(),
    });
    if (!ok || !payload) {
      if (status === 401 || status === 403) {
        throw new Error("login_required");
      }
      return [];
    }
    return extractNumericIdsFromPayload(payload, aliases);
  }

  async function fetchCvNaturalProductsBy(kind, ids, pageLimit = 8) {
    const products = [];
    for (const bucketId of ids) {
      let foundInBucket = false;
      let emptyPages = 0;
      for (let page = 0; page < pageLimit; page += 1) {
        try {
          const { ok, status, payload } = await fetchJsonMaybe(`/assets/api/index.php?c=product&a=${kind}&${kind === "byCategory" ? "catId" : "brandId"}=${encodeURIComponent(bucketId)}&page=${page}`, {
            method: "GET",
            headers: buildCvNaturalApiHeaders(),
          });
          if (!ok || !payload) {
            emptyPages += 1;
            if (status === 401 || status === 403) {
              throw new Error("login_required");
            }
            if (emptyPages >= 2) {
              break;
            }
            continue;
          }
          const batch = bestProductArray(payload).map((item) => {
            return normalizeCvNaturalProduct(item);
          }).filter((item) => item.nombre);
          if (!batch.length) {
            emptyPages += 1;
            if (emptyPages >= 2) {
              break;
            }
          } else {
            products.push(...batch);
            foundInBucket = true;
            emptyPages = 0;
          }
        } catch (error) {
          if (String(error?.message || error) === "login_required" && !products.length) {
            throw error;
          }
          emptyPages += 1;
          if (emptyPages >= 2) {
            break;
          }
        }
        await sleep(120);
      }
      await sleep(120);
    }
    return uniqueProducts(products);
  }

  async function fetchCvNaturalCatalog() {
    let categoryIds = await fetchCvNaturalIds(
      "/assets/api/index.php?c=category&a=getEnabled",
      ["id", "categoryId", "idCategory", "catId", "cat_id", "idcat"]
    ).catch((error) => {
      if (String(error?.message || error) === "login_required") {
        throw error;
      }
      return [];
    });
    if (!categoryIds.length) {
      categoryIds = await fetchCvNaturalIds(
        "/assets/api/index.php?c=home&a=getAll",
        ["id", "categoryId", "idCategory", "catId", "cat_id", "idcat"]
      ).catch((error) => {
        if (String(error?.message || error) === "login_required") {
          throw error;
        }
        return [];
      });
    }
    let brandIds = await fetchCvNaturalIds(
      "/assets/api/index.php?c=brand&a=getEnabled",
      ["id", "brandId", "idBrand", "idbrand"]
    ).catch((error) => {
      if (String(error?.message || error) === "login_required") {
        throw error;
      }
      return [];
    });
    const categories = categoryIds.length ? await fetchCvNaturalProductsBy("byCategory", categoryIds, 12) : [];
    const brands = brandIds.length ? await fetchCvNaturalProductsBy("byBrand", brandIds, 8) : [];
    return uniqueProducts([...categories, ...brands]);
  }

  function normalizeCatalogProduct(raw) {
    return {
      product_id: String(firstDefined(raw.product_id, raw.id, raw.codigo, raw.cod, raw.ID) || "").trim(),
      sku: String(firstDefined(raw.sku, raw.codigo_barras, raw.cod_articulo, raw.codProducto, raw.codigo) || "").trim(),
      nombre: String(firstDefined(raw.nombre, raw.name, raw.descripcion, raw.titulo, raw.title) || "").trim(),
      precio: firstDefined(raw.precio, raw.price, raw.precio_venta, raw.precioLista, raw.precioventa) || "",
      moneda: String(firstDefined(raw.moneda, raw.currency, "ARS") || "ARS").trim(),
      url: String(firstDefined(raw.url, raw.link, raw.href) || "").trim(),
      imagen: String(firstDefined(raw.imagen, raw.image, raw.thumbnail, raw.foto) || "").trim(),
      pagina_origen: location.href,
    };
  }

  function inferNutrerProductLink(product) {
    const raw = firstDefined(product.url, product.link, product.href);
    if (raw) {
      return String(raw);
    }
    const slug = firstDefined(product.slug, product.url_amigable, product.urlAmigable);
    if (slug) {
      return `https://nutrerfoods.com/${String(slug).replace(/^\//, "")}`;
    }
    return "";
  }

  function inferCvnaturalProductLink(product) {
    const raw = firstDefined(product.url, product.link, product.href);
    if (raw) {
      return String(raw);
    }
    const id = firstDefined(product.id, product.product_id, product.idproducto, product.productId);
    if (id) {
      return `https://www.cvnatural.com/producto/${encodeURIComponent(id)}`;
    }
    return "";
  }

  function createOdooAdapter() {
    return {
      async buscarProducto(term) {
        const searchUrl = `/shop?search=${encodeURIComponent(term)}`;
        try {
          const doc = await fetchDoc(searchUrl);
          const products = scrapeOdooProductsFromDoc(doc, new URL(searchUrl, location.origin).toString());
          state.ultimoResultadoBusqueda = products;
          saveState();
          if (products.length === 1 && products[0].url) {
            location.href = products[0].url;
            return true;
          }
          if (products.length > 1) {
            notify(`Encontre ${products.length} productos. Abrir sugerido para revisar.`);
            location.href = searchUrl;
            return true;
          }
          notify(`No encontre productos para: ${term}`);
          return false;
        } catch {
          return genericSearch(term);
        }
      },
      prepararCantidad(raw) {
        return genericPrepareQuantity(raw);
      },
      async agregarAlCarrito() {
        const button = genericFindAddButton();
        if (!button) {
          return false;
        }
        const baseline = readCartCount();
        button.click();
        return await waitForCartIncrement(baseline, 6000);
      },
      async extraerCatalogo(onProgress = null) {
        const visibleNow = scrapeOdooProductsFromDoc(document, location.href);
        if (typeof onProgress === "function") {
          onProgress({ pagesSeen: 0, productsSoFar: visibleNow.length, lastUrl: location.href, entrypoint: location.href, entrypointIndex: 0, entrypointTotal: 1 });
        }
        const crawled = await crawlOdooEntrypoints([
          "/shop",
          "/shop?ppg=80",
          "/shop?page=1",
          "/shop/category",
        ], onProgress);
        return uniqueProducts([...visibleNow, ...crawled]);
      },
      abrirProducto(producto) {
        if (producto?.url) {
          location.href = producto.url;
          return true;
        }
        return false;
      },
      isOnActionablePage() {
        const titleText = normalizeText(
          (document.querySelector("h1, .page-title, .o_error_title")?.textContent || document.title || "")
        );
        if (["403 forbidden", "404 not found", "acceso denegado", "no esta autorizado", "registros restringidos"].some((term) => titleText.includes(term))) {
          return false;
        }
        return Boolean(genericFindQuantityInput() && genericFindAddButton());
      },
      extraerProductoActual() {
        return genericExtractCurrentProduct();
      },
    };
  }

  function createWooCommerceAdapter() {
    return {
      buscarProducto(term) {
        return genericSearch(term);
      },
      prepararCantidad(raw) {
        return genericPrepareQuantity(raw);
      },
      async agregarAlCarrito() {
        const button = genericFindAddButton();
        if (!button) {
          return false;
        }
        const baseline = readCartCount();
        button.click();
        return await waitForCartIncrement(baseline, 6000);
      },
      extraerCatalogo() {
        const visibleNow = scrapeProductsFromDoc(document, location.href);
        if (visibleNow.length) {
          return visibleNow;
        }
        return crawlManyCatalogEntrypoints(["/?post_type=product", "/shop/", "/tienda/", "/productos/"]);
      },
      abrirProducto(producto) {
        if (producto?.url) {
          location.href = producto.url;
          return true;
        }
        return false;
      },
      isOnActionablePage() {
        return Boolean(document.querySelector(".single-product, .product.type-product, form.cart") && genericFindAddButton());
      },
      extraerProductoActual() {
        return genericExtractCurrentProduct();
      },
    };
  }

  function createBensorAdapter() {
    return {
      async buscarProducto(term) {
        try {
          const response = await fetch(`/wp-admin/admin-ajax.php?action=flatsome_ajax_search_products&query=${encodeURIComponent(term)}`, { credentials: "include" });
          const html = await response.text();
          const doc = new DOMParser().parseFromString(html, "text/html");
          const links = Array.from(doc.querySelectorAll("a[href]"))
            .map((link) => link.href || link.getAttribute("href") || "")
            .filter((href) => href && !href.includes("javascript:"));
          const matches = links.length
            ? links
            : Array.from(html.matchAll(/href=['"]([^'"]+)['"]/g)).map((item) => item[1]);
          const target = matches.find((href) => normalizeText(href).includes("/producto"))
            || matches.find((href) => normalizeText(href).includes("product"))
            || matches[0];
          if (target) {
            location.href = new URL(target, location.origin).toString();
            return true;
          }
        } catch {
          // fallback visual below
        }
        location.href = `/?product_cat=&s=${encodeURIComponent(term)}&post_type=product`;
        return true;
      },
      prepararCantidad(raw) {
        return genericPrepareQuantity(raw);
      },
      async agregarAlCarrito(raw) {
        const current = genericExtractCurrentProduct();
        const qty = quantityNumber(raw);
        const nonce = document.querySelector('input[name="nonce"], input[name="_wpnonce"], [data-nonce]')?.value
          || document.querySelector("[data-nonce]")?.getAttribute("data-nonce")
          || window.wc_add_to_cart_params?.wc_ajax_url?.match(/nonce=([^&]+)/)?.[1]
          || "";
        if (current.product_id && qty && nonce) {
          try {
            const form = new URLSearchParams();
            form.set("quantity", qty);
            form.set("product_id", current.product_id);
            form.set("action", "wooaa_add_to_cart");
            form.set("nonce", nonce);
            const response = await fetch("/?wc-ajax=wooaa_add_to_cart", {
              method: "POST",
              credentials: "include",
              headers: { "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8" },
              body: form.toString(),
            });
            if (response.ok) {
              return true;
            }
          } catch {
            // fallback visual below
          }
        }
        return createWooCommerceAdapter().agregarAlCarrito(raw);
      },
      async extraerCatalogo() {
        const apiCatalog = await fetchWooStoreApiCatalog(location.origin, 40);
        if (apiCatalog.length) {
          return apiCatalog;
        }
        const visibleNow = scrapeProductsFromDoc(document, location.href);
        const crawled = await crawlManyCatalogEntrypoints([
          "/tienda/",
          "/shop/",
          "/productos/",
          "/?post_type=product",
          "/?product_cat=&s=&post_type=product",
          "/product-category/",
        ]);
        return uniqueProducts([...visibleNow, ...crawled]);
      },
      abrirProducto(producto) {
        if (producto?.url) {
          location.href = producto.url;
          return true;
        }
        return false;
      },
      isOnActionablePage() {
        return Boolean(document.querySelector(".single-product, .product-main, form.cart") && genericFindAddButton());
      },
      extraerProductoActual() {
        return genericExtractCurrentProduct();
      },
    };
  }

  function createAlmacenDelCeliacoAdapter() {
    async function readCartSnapshot() {
      try {
        const response = await fetch(`/carritoJson.php?action=show&_=${Date.now()}`, {
          credentials: "include",
          cache: "no-store",
        });
        if (!response.ok) {
          return null;
        }
        const cart = await response.json();
        const quantities = new Map();
        Object.values(cart?.articulos || {}).forEach((article) => {
          quantities.set(String(article?.codigo || ""), Number(article?.cantidad) || 0);
        });
        return { quantities };
      } catch {
        return null;
      }
    }

    return {
      buscarProducto(term) {
        location.href = `/index.php?bus=${encodeURIComponent(term)}`;
        return true;
      },
      prepararCantidad(raw) {
        return genericPrepareQuantity(raw);
      },
      async agregarAlCarrito(raw) {
        const match = matchForItem(currentItem());
        const current = genericExtractCurrentProduct();
        const qty = quantityNumber(raw);
        const code = match?.sku || match?.product_id || current.sku || current.product_id
          || new URL(location.href).searchParams.get("cod") || "";
        console.log("[BV almacen agregar] match=", match, "current=", current, "code=", code, "qty=", qty);
        if (!code || !qty) {
          console.warn("[BV almacen agregar] FAIL: code o qty vacio. code=", code, "qty=", qty);
          return false;
        }

        const before = await readCartSnapshot();
        console.log("[BV almacen agregar] readCartSnapshot before=", before);
        if (!before) {
          console.warn("[BV almacen agregar] FAIL: no pude leer carrito (sesion no activa?)");
          return false;
        }
        const beforeQty = before.quantities.get(String(code)) || 0;
        const requestedQty = Number(qty) || 0;
        if (beforeQty >= requestedQty) {
          console.log("[BV almacen agregar] OK: ya estaba en carrito con cantidad suficiente");
          return true;
        }

        const form = new URLSearchParams();
        form.set("action", "ajax");
        form.set("cod", code);
        form.set("cant", qty);
        try {
          const response = await fetch("/add_carrito.php", {
            method: "POST",
            credentials: "include",
            headers: {
              "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
              "X-Requested-With": "XMLHttpRequest",
            },
            body: form.toString(),
          });
          const respText = await response.clone().text().catch(() => "");
          console.log("[BV almacen agregar] POST /add_carrito.php status=", response.status, "ok=", response.ok, "body=", respText.slice(0, 300));
          if (!response.ok) {
            console.warn("[BV almacen agregar] FAIL: POST devolvio status no-ok");
            return false;
          }
          for (let attempt = 0; attempt < 8; attempt += 1) {
            await sleep(250);
            const after = await readCartSnapshot();
            const afterQty = after?.quantities.get(String(code)) || 0;
            console.log(`[BV almacen agregar] verificacion attempt=${attempt} afterQty=${afterQty} beforeQty=${beforeQty} requestedQty=${requestedQty}`);
            if (afterQty > beforeQty || afterQty >= requestedQty) {
              return true;
            }
          }
          console.warn("[BV almacen agregar] FAIL: carrito no se actualizo en 8 intentos");
        } catch (err) {
          console.warn("[BV almacen agregar] FAIL: excepcion en fetch", err);
          return false;
        }
        return false;
      },
      async extraerCatalogo() {
        const response = await fetch("/json/articulos.json", { credentials: "include" });
        const mime = String(response.headers.get("content-type") || "").toLowerCase();
        if (!mime.includes("json")) {
          const html = await response.text();
          const doc = new DOMParser().parseFromString(html, "text/html");
          return scrapeProductsFromDoc(doc, response.url || location.href);
        }
        const payload = await response.json();
        return toArray(payload).map((item) => {
          const normalized = normalizeCatalogProduct(item);
          normalized.product_id = normalized.product_id || String(firstDefined(item.cod, item.codigo, item.id) || "");
          normalized.sku = normalized.sku || String(firstDefined(item.cod, item.codigo) || "");
          if (!normalized.url && normalized.product_id) {
            normalized.url = `/index.php?cod=${encodeURIComponent(normalized.product_id)}`;
          }
          return normalized;
        }).filter((item) => item.nombre);
      },
      abrirProducto(producto) {
        const url = producto?.url || (producto?.product_id ? `/index.php?cod=${encodeURIComponent(producto.product_id)}` : "");
        if (url) {
          location.href = url;
          return true;
        }
        return false;
      },
      isOnActionablePage() {
        return Boolean(new URL(location.href).searchParams.get("cod"));
      },
      extraerProductoActual() {
        const current = genericExtractCurrentProduct();
        const code = new URL(location.href).searchParams.get("cod") || current.product_id || current.sku;
        return { ...current, product_id: String(code || ""), sku: String(code || current.sku || "") };
      },
    };
  }

  function createNutrerFoodsAdapter() {
    return {
      async buscarProducto(term) {
        try {
          const response = await fetch(`/buscador/getProductosBuscador/${encodeURIComponent(term)}/0`, { credentials: "include" });
          const text = await response.text();
          let products = [];
          try {
            const payload = JSON.parse(text);
            products = extractNutrerProductsFromPayload(payload);
          } catch {
            const html = text;
            const doc = new DOMParser().parseFromString(html, "text/html");
            products = scrapeNutrerProductsFromDoc(doc, response.url || location.href);
          }
          state.ultimoResultadoBusqueda = products;
          saveState();
          if (products[0]?.url) {
            location.href = products[0].url;
            return true;
          }
        } catch {
          // fallback visual below
        }
        return genericSearch(term);
      },
      prepararCantidad(raw) {
        return genericPrepareQuantity(raw);
      },
      async agregarAlCarrito(raw) {
        const current = genericExtractCurrentProduct();
        const qty = quantityNumber(raw);
        const productId = current.product_id || state.ultimoResultadoBusqueda[0]?.product_id || "";
        if (!productId || !qty) {
          return createWooCommerceAdapter().agregarAlCarrito(raw);
        }
        const form = new URLSearchParams();
        form.set("producto", productId);
        form.set("cantidad", qty);
        try {
          const response = await fetch("/carrito/addProducto", {
            method: "POST",
            credentials: "include",
            headers: { "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8" },
            body: form.toString(),
          });
          if (response.ok) {
            return true;
          }
        } catch {
          // fallback visual below
        }
        return createWooCommerceAdapter().agregarAlCarrito(raw);
      },
      async extraerCatalogo() {
        const products = [];
        const byAgrupador = await fetchNutrerCatalogFromAgrupadores();
        if (byAgrupador.length) {
          products.push(...byAgrupador);
        }
        const terms = Array.from(new Set(
          state.pedido.map((item) => String(item.producto || "").trim()).filter(Boolean).slice(0, 60)
        ));
        for (const term of terms) {
          try {
            const response = await fetch(`/buscador/getProductosBuscador/${encodeURIComponent(term)}/0`, { credentials: "include" });
            const text = await response.text();
            try {
              const payload = JSON.parse(text);
              products.push(...extractNutrerProductsFromPayload(payload));
            } catch {
              const html = text;
              const doc = new DOMParser().parseFromString(html, "text/html");
              products.push(...scrapeNutrerProductsFromDoc(doc, response.url || location.href));
            }
            await sleep(120);
          } catch {
            // continue
          }
        }
        const visibleNow = scrapeNutrerProductsFromDoc(document, location.href);
        if (visibleNow.length) {
          products.push(...visibleNow);
        }
        return uniqueProducts(products);
      },
      abrirProducto(producto) {
        if (producto?.url) {
          location.href = producto.url;
          return true;
        }
        return false;
      },
      isOnActionablePage() {
        return Boolean(
          (location.pathname.includes("/producto") || document.querySelector(".producto-detalle, .producto-single, #producto-detalle"))
          && genericFindAddButton()
        );
      },
      extraerProductoActual() {
        const current = genericExtractCurrentProduct();
        if (!current.product_id && state.ultimoResultadoBusqueda[0]?.product_id) {
          current.product_id = state.ultimoResultadoBusqueda[0].product_id;
        }
        return current;
      },
    };
  }

  function createCvNaturalAdapter() {
    return {
      async buscarProducto(term, options = {}) {
        if (options.mode !== "sku") {
          return cvNaturalVisibleSearch(term);
        }
        try {
          const response = await fetch("/assets/api/index.php?c=search&a=search", {
            method: "POST",
            credentials: "include",
            headers: buildCvNaturalApiHeaders(),
            body: JSON.stringify({ term }),
          });
          const mime = String(response.headers.get("content-type") || "").toLowerCase();
          let products = [];
          if (mime.includes("json")) {
            const payload = await response.json();
            products = bestProductArray(payload).map((item) => {
              const normalized = normalizeCatalogProduct(item);
              normalized.product_id = normalized.product_id || String(firstDefined(item.id, item.product_id) || "");
              normalized.url = normalized.url || inferCvnaturalProductLink(item);
              return normalized;
            }).filter((item) => item.nombre);
          } else {
            const html = await response.text();
            const doc = new DOMParser().parseFromString(html, "text/html");
            products = scrapeProductsFromDoc(doc, response.url || location.href);
          }
              state.ultimoResultadoBusqueda = products;
              saveState();
              if (products.length === 1 && products[0].url) {
                location.href = products[0].url;
                return true;
              }
              if (products.length > 0) {
                notify(`CV Natural encontro ${products.length} resultado(s). Abrir sugerido para revisar.`);
                return true;
              }
              if (options.mode === "sku") {
                notify(`CV Natural no encontro productos por SKU/codigo: ${term}`);
                return false;
              }
            } catch {
              notify("CV Natural no respondio la busqueda interna.");
              return false;
            }
            notify(`CV Natural no encontro productos para: ${term}`);
            return false;
          },
      async prepararCantidad(raw) {
        const qty = Math.max(1, Number(quantityNumber(raw) || "1"));
        const allNumInputs = Array.from(document.querySelectorAll('input[type="number"]'))
          .filter((el) => !el.closest(`#${PANEL_ID}`));
        const input = document.querySelector('input[type="number"].mat-input-element')
          || document.querySelector('.mat-form-field input[type="number"]')
          || document.querySelector('input[type="number"][min="1"]')
          || document.querySelector('input[type="number"][formcontrolname]')
          || (allNumInputs.length === 1 ? allNumInputs[0] : null);
        if (input) {
          setInputLikeUser(input, String(qty));
          return true;
        }
        const plus = findButtonByText(["button"], ["+", "mas"]);
        const minus = findButtonByText(["button"], ["-"]);
        if (!plus && !minus) {
          return false;
        }
        if (minus) {
          for (let index = 0; index < 6; index += 1) {
            minus.click();
            await sleep(80);
          }
        }
        if (plus) {
          for (let index = 1; index < qty; index += 1) {
            plus.click();
            await sleep(80);
          }
          return true;
        }
        return false;
      },
      async agregarAlCarrito(raw) {
        // CV6 fix: CV Natural Angular flow:
        // 1. Pagina muestra boton "Agregar al carrito" (rojo) si producto NO esta en carrito.
        //    Click agrega 1 unidad. Boton cambia a "Editar la cantidad".
        // 2. Para qty>1: click "Editar la cantidad" abre modal con input qty.
        //    Set input + click "Agregar otros productos" (cierra modal).
        const qty = Math.max(1, Number(quantityNumber(raw) || "1"));
        const inPanel = (node) => node && node.closest && node.closest(`#${PANEL_ID}`);
        const findVisible = (selector) => {
          const nodes = Array.from(document.querySelectorAll(selector));
          return nodes.find((node) => !inPanel(node)) || null;
        };

        // Step 1: find current state - Agregar button or Cantidad button
        let agregarBtn = null;
        let cantidadBtn = null;
        for (let attempt = 0; attempt < 15; attempt++) {
          agregarBtn = findVisible('button[aria-label="Agregar al carrito."]:not([disabled])');
          cantidadBtn = findVisible('button[aria-label="Editar la cantidad."]:not([disabled])');
          if (agregarBtn || cantidadBtn) break;
          await sleep(200);
        }
        if (!agregarBtn && !cantidadBtn) return false;

        const baseline = readCartCount();

        // Step 2: if Agregar visible, click it (adds 1 unit, transitions to Cantidad state)
        if (agregarBtn) {
          if (!clickSeguro(agregarBtn, "cv_natural agregar")) return false;
          // Wait for page UI to update to "Editar la cantidad" state
          for (let attempt = 0; attempt < 20; attempt++) {
            await sleep(150);
            cantidadBtn = findVisible('button[aria-label="Editar la cantidad."]:not([disabled])');
            if (cantidadBtn) break;
          }
        }

        // Step 3: if qty>1, open modal and set quantity
        if (qty > 1 && cantidadBtn) {
          if (!clickSeguro(cantidadBtn, "cv_natural editar cantidad")) return false;
          // Wait for modal to appear with qty input
          let modalInput = null;
          for (let attempt = 0; attempt < 25; attempt++) {
            modalInput = document.querySelector('mat-dialog-container input[aria-label="Cantidad de unidades a comprar."]');
            if (modalInput) break;
            await sleep(150);
          }
          if (modalInput) {
            // Respect max attribute (CV Natural's stock limit). max="-1" significa sin limite.
            const rawMax = Number(modalInput.getAttribute("max"));
            const maxVal = (Number.isFinite(rawMax) && rawMax > 0) ? rawMax : Infinity;
            const subtitle = document.querySelector('mat-dialog-container .mat-card-subtitle')?.textContent?.trim() || "";
            const itemNow = state.pedido[state.indice] || {};
            // CV9: decidir cuantos packs via backend (3 capas: regla aprendida -> heuristica -> IA).
            // Cada decision confidence>=0.85 persiste como regla, proxima vez resuelve sin IA.
            let targetQty = Math.min(qty, Math.max(1, maxVal));
            try {
              const decision = await new Promise((resolve) => {
                let settled = false;
                const timer = setTimeout(() => { if (!settled) { settled = true; resolve({ ok: false, error: "timeout 8s" }); } }, 8000);
                chrome.runtime.sendMessage({
                  type: "BV_DECIDE_QUANTITY",
                  item_producto: itemNow.producto || "",
                  item_cantidad: itemNow.cantidad || String(qty),
                  candidate_nombre: subtitle,
                  stock_max: Number.isFinite(maxVal) ? maxVal : 0,
                }, (response) => {
                  if (!settled) { settled = true; clearTimeout(timer); resolve(response || { ok: false, error: "no response" }); }
                });
              });
              const units = Number(decision?.payload?.units_to_buy);
              if (decision?.ok && Number.isFinite(units) && units >= 1) {
                targetQty = Math.min(units, Math.max(1, maxVal));
                console.log(`[BV cv_natural decide] producto="${itemNow.producto}" pedido_qty=${qty} cantidad_texto="${itemNow.cantidad}" candidate="${subtitle}" -> units=${units} clamp=${targetQty} fuente=${decision.payload.source} conf=${decision.payload.confidence} razon="${decision.payload.reasoning}"`);
              } else {
                console.warn(`[BV cv_natural decide] backend no resolvio, uso qty literal ${targetQty}`, decision);
              }
            } catch (err) {
              console.warn(`[BV cv_natural decide] error sendMessage, uso qty literal ${targetQty}`, err);
            }
            setInputLikeUser(modalInput, String(targetQty));
            // Blur to commit Angular form value
            try { modalInput.dispatchEvent(new Event("blur", { bubbles: true })); } catch {}
            await sleep(400);
            // Click "Agregar otros productos" to close modal and confirm
            const closeBtn = document.querySelector(
              'mat-dialog-container button[aria-label="Cierra y continua agregando más productos."]'
            );
            if (closeBtn) {
              clickSeguro(closeBtn, "cv_natural cerrar modal");
            } else {
              // Fallback: cualquier boton de cierre del dialogo. Es un selector generico,
              // asi que pasa si o si por el control de compra.
              const fallback = document.querySelector("mat-dialog-container button[mat-dialog-close]");
              clickSeguro(fallback, "cv_natural cerrar modal (fallback)");
            }
            await sleep(500);
            if (targetQty < qty) {
              notify(`CV Natural: ${raw} pidio ${qty} pero stock max ${maxVal}. Cargo ${targetQty}.`);
            }
          }
        }

        return await waitForCartIncrement(baseline, 6000);
      },
      async extraerCatalogo() {
        try {
          const catalog = await fetchCvNaturalCatalog();
          if (catalog.length >= 100) {
            return catalog;
          }
          const visible = scrapeCvNaturalProductsFromDoc(document, location.href);
          return uniqueProducts([
            ...catalog,
            ...(state.ultimoResultadoBusqueda || []),
            ...visible,
          ]);
        } catch (error) {
          if (String(error?.message || error) === "login_required") {
            notify("No pude usar la API de CV Natural con esta sesion. Sigo en modo visual.");
          }
        }
        return uniqueProducts([
          ...(state.ultimoResultadoBusqueda || []),
          ...scrapeCvNaturalProductsFromDoc(document, location.href),
        ]);
      },
      abrirProducto(producto) {
        if (producto?.url) {
          location.href = producto.url;
          return true;
        }
        return false;
      },
      isOnActionablePage() {
        // CV Natural es Angular SPA. URL /producto/ALGO es signal suficiente.
        // El boton "Agregar" puede no estar montado todavia (Rocket Loader + Angular tardio).
        // El flujo de agregarAlCarrito ya tiene retries propios para esperar el modal.
        return location.pathname.includes("/producto/");
      },
      extraerProductoActual() {
        const current = genericExtractCurrentProduct();
        const urlId = location.pathname.match(/\/producto\/([^/]+)/)?.[1] || "";
        const title = document.querySelector("h1, .product-name, .nombre-producto")?.textContent || current.nombre;
        const price = document.querySelector(".product-price-amount, .price, .precio, .amount")?.textContent || current.precio;
        const description = document.querySelector("mat-expansion-panel, .mat-expansion-panel, .descripcion, .description")?.textContent || "";
        current.nombre = String(title || current.nombre || "").trim();
        current.precio = String(price || current.precio || "").trim();
        current.descripcion = String(description || "").trim();
        if (!current.product_id && urlId) {
          current.product_id = decodeURIComponent(urlId);
        }
        if (!current.product_id && state.ultimoResultadoBusqueda[0]?.product_id) {
          current.product_id = state.ultimoResultadoBusqueda[0].product_id;
        }
        return current;
      },
    };
  }

  function uniqueProducts(products) {
    const lookup = new Map();
    products.forEach((product, index) => {
      const normalized = normalizeCatalogProduct(product);
      if (!normalized.nombre) {
        return;
      }
      const key = normalized.product_id || normalized.sku || `${normalized.nombre}:${index}`;
      if (!lookup.has(key)) {
        lookup.set(key, normalized);
      }
    });
    return Array.from(lookup.values());
  }

  async function searchCurrentItem(options = {}) {
    const item = currentItem();
    if (!item) {
      notify("No hay producto pendiente.");
      return;
    }
    const match = matchForItem(item);
    const mode = options.mode || runtime.searchMode || "auto";
    const explicitMode = Boolean(options.mode);
    const isConfirmed = (m) => m?.url && (m?.estado === "confirmado" || m?.confianza >= 1);
    if (!explicitMode && isConfirmed(match) && shouldOpenConfirmedMatchDirectly(match)) {
      location.href = match.url;
      return;
    }
    const draft = document.querySelector(`#${PREFIX}-query`)?.value || "";
    const term = isUsableSearchValue(draft)
      ? String(draft).trim()
      : mode === "id"
        ? searchIdForItem(item)
        : mode === "sku"
        ? await searchSkuForItemResolved(item)
        : mode === "name"
          ? searchNameForItem(item)
          : searchTermForItem(item);
    if (!term) {
      notify("No encontre una busqueda util para este producto.");
      return;
    }
    const input = document.querySelector(`#${PREFIX}-query`);
    if (input) {
      input.value = term;
    }
    const refreshedMatch = matchForItem(item);
    if (!explicitMode && isConfirmed(refreshedMatch) && shouldOpenConfirmedMatchDirectly(refreshedMatch)) {
      location.href = refreshedMatch.url;
      return;
    }
    const directUrl = directIdentifierUrlForItem(item, term, mode);
    if (directUrl) {
      location.href = directUrl;
      notify(`Abriendo ficha por codigo de proveedor: ${term}`);
      return;
    }
    const ok = await adapter.buscarProducto(term, { ...options, mode });
    notify(ok ? `Buscando ${term}` : "No pude iniciar la busqueda.");
  }

  async function searchCurrentItemBy(mode) {
    setSearchMode(mode);
    const item = currentItem();
    const label = mode === "id" ? "ID" : mode === "sku" ? "SKU" : "nombre";
    if (!item) {
      notify(`Modo ${label} activado. No hay producto pendiente.`);
      return;
    }
    const term = mode === "id" ? searchIdForItem(item) : mode === "sku" ? await searchSkuForItemResolved(item) : searchNameForItem(item);
    if (!term) {
      notify(`Modo ${label} activado, pero no encontre ${mode === "name" ? "nombre" : "codigo"} para este producto.`);
      return;
    }
    const input = document.querySelector(`#${PREFIX}-query`);
    if (input) {
      input.value = term;
    }
    const directUrl = directIdentifierUrlForItem(item, term, mode);
    if (directUrl) {
      if (new URL(directUrl, location.origin).href === location.href) {
        notify(`Modo ${label} activado. Ya estas en la ficha ${term}.`);
        return;
      }
      location.href = directUrl;
      notify(`Abriendo ficha por ${label}: ${term}`);
      return;
    }
    const ok = await adapter.buscarProducto(term, { mode });
    notify(ok ? `Buscando por ${label}: ${term}` : "No pude iniciar la busqueda.");
  }

  async function loadCurrentOrder() {
    const payload = await getCurrentOrderFromLocal();
    if (!payload) {
      notify("No pude traer el pedido desde el asistente local.");
      return;
    }
    if (!(await confirmProviderMismatch(payload, "el pedido activo del dashboard"))) {
      notify("Pedido no cargado.");
      return;
    }
    loadPayloadIntoPanel(payload, payload.panel_text || "");
    notify(state.pedido.length ? `Pedido cargado: ${state.pedido.length} producto(s).` : "El pedido no trajo productos para este panel.");
  }

  function loadPayloadIntoPanel(payload, panelText = "") {
    state.pedido = sortPedidoByMatchGroup(mapPayloadToPedido(payload));
    state.indice = 0;
    state.log = [];
    state.auto = null;
    saveState();
    const input = document.querySelector(`#${PREFIX}-input`);
    if (input) {
      input.value = panelText || payload.panel_text || "";
    }
    refreshAssistantHealth();
    setSearchDraft();
  }

  async function chooseOrderExcel() {
    const input = document.querySelector(`#${PREFIX}-file`);
    input?.click();
  }

  async function handleOrderExcelSelected(event) {
    const file = event.target?.files?.[0];
    event.target.value = "";
    if (!file) {
      return;
    }
    try {
      setActivity("Excel", 1, 2, `Leyendo ${file.name}...`);
      notify(`Leyendo ${file.name}...`);
      const payload = await parseXlsxWithLocal(file);
      if (!(await confirmProviderMismatch(payload, `el Excel ${file.name}`))) {
        clearActivity();
        notify("Excel no cargado.");
        return;
      }
      loadPayloadIntoPanel(payload, payload.panel_text || "");
      clearActivity();
      notify(state.pedido.length ? `Excel cargado: ${state.pedido.length} producto(s).` : "El Excel no trajo productos para este panel.");
    } catch (error) {
      clearActivity();
      notify(`No pude leer el Excel: ${error.message || error}`);
    }
  }

  async function loadDuxCatalogForProvider() {
    try {
      setActivity("Dux", 1, 2, `Buscando productos Dux de ${provider.name}...`);
      notify(`Buscando productos Dux de ${provider.name}...`);
      const payload = await getDuxCatalogFromLocal();
      const products = Array.isArray(payload?.productos) ? payload.productos : [];
      const assigned = products
        .filter(centralCatalogProductMatchesProvider)
        .map(centralCatalogProductToOrderItem)
        .filter((item) => item.producto);
      if (!assigned.length) {
        clearActivity();
        notify(`No encontre productos Dux asignados a ${provider.name}.`);
        return;
      }
      // Preserve confirmed matches from previous load so they survive catalog reload
      const prevMatches = {};
      if (Array.isArray(state.pedido)) {
        for (const old of state.pedido) {
          if (old.match_proveedor?.estado === "confirmado") {
            prevMatches[old.producto] = { match_proveedor: old.match_proveedor, estado: old.estado };
          }
        }
      }
      for (const item of assigned) {
        const prev = prevMatches[item.producto];
        if (prev) {
          item.match_proveedor = prev.match_proveedor;
          item.estado = prev.estado;
        }
      }
      state.pedido = sortPedidoByMatchGroup(assigned);
      state.indice = 0;
      state.log = [];
      state.auto = null;
      saveState();
      setSearchDraft();
      clearActivity();
      notify(`Catalogo Dux cargado para matcheo: ${assigned.length} producto(s).`);
    } catch (error) {
      clearActivity();
      notify(`No pude traer catalogo Dux: ${error.message || error}`);
    }
  }

  async function prepareQuantity() {
    const item = currentItem();
    if (!item) {
      notify("No hay producto pendiente.");
      return;
    }
    const ok = await adapter.prepararCantidad(item.cantidad);
    if (!ok) {
      notify(`No pude preparar la cantidad: ${item.cantidad}`);
      return;
    }
    notify(`Cantidad preparada: ${quantityNumber(item.cantidad) || item.cantidad}`);
  }

  async function addToCart() {
    const item = currentItem();
    if (!item) {
      notify("No hay producto pendiente.");
      return;
    }
    await prepareQuantity();
    const ok = await adapter.agregarAlCarrito(item.cantidad);
    if (!ok) {
      notify("No pude agregar el producto al carrito.");
      return;
    }
    item.estado = "cargado";
    item.url_cargada = location.href;
    logAction("agregar_al_carrito");
    notify("Producto agregado o preparado en carrito.");
  }

  function move(offset) {
    if (!state.pedido.length) {
      return;
    }
    state.indice = Math.max(0, Math.min(state.pedido.length - 1, state.indice + offset));
    saveState();
  }

  function markPending() {
    const item = currentItem();
    if (!item) {
      return;
    }
    item.estado = "agotado_o_no_cargado";
    item.url_revision = location.href;
    state.indice = Math.min(state.indice + 1, Math.max(0, state.pedido.length - 1));
    logAction("marcar_pendiente");
    notify("Producto marcado como pendiente.");
  }

  function autoCandidates() {
    return state.pedido
      .map((item, index) => ({ item, index }))
      .filter(({ item }) => {
        const match = matchForItem(item);
        const estado = normalizeText(`${item.estado || ""} ${match?.estado || ""}`);
        return item.estado !== "cargado"
          && match?.url
          && (estado.includes("confirmad") || estado.includes("equivalencia_confirmada"));
      });
  }

  async function startAutoLoad() {
    const candidates = autoCandidates();
    if (!candidates.length) {
      notify("No hay productos con equivalencia para cargar automaticamente.");
      return;
    }
    const blocked = pendingItems().filter(({ item }) => item.estado !== "cargado").length - candidates.length;
    const ok = await confirmPanel(
      "Iniciar carga automatica",
      `Voy a cargar ${candidates.length} producto(s) confirmados.\nDejo para revisar ${Math.max(0, blocked)} producto(s).\n\nNo voy a comprar nada; solo dejo el carrito preparado.`,
      "Empezar",
      "Cancelar"
    );
    if (!ok) {
      notify("Carga automatica cancelada.");
      return;
    }
    state.auto = {
      active: true,
      queue: candidates.map(({ index }) => index),
      position: 0,
      startedAt: new Date().toISOString(),
    };
    saveState();
    renderActivity();
    notify(`Carga automatica iniciada: ${candidates.length} producto(s).`);
    window.setTimeout(processAutoLoad, 100);
  }

  function stopAutoLoad() {
    state.auto = null;
    saveState();
    clearActivity();
    notify("Carga automatica detenida.");
  }

  async function processAutoLoad() {
    const auto = state.auto;
    if (!auto?.active) {
      return;
    }
    const index = auto.queue?.[auto.position];
    const item = state.pedido[index];
    if (!item) {
      state.auto = null;
      saveState();
      clearActivity();
      notify("Carga automatica terminada.");
      return;
    }
    state.indice = index;
    saveState();
    setActivity("Autocarga", Math.min((Number(auto.position || 0) + 1), Math.max(1, Number(auto.queue?.length || 0))), Math.max(1, Number(auto.queue?.length || 0)), `Autocarga ${Math.min((Number(auto.position || 0) + 1), Math.max(1, Number(auto.queue?.length || 0)))}/${Math.max(1, Number(auto.queue?.length || 0))}: intentando carga`);

    const match = matchForItem(item);
    const targetUrl = match?.url || "";
    const navKey = `${STORAGE_PREFIX}:auto-navigating`;
    const isConfirmedMatch = match?.estado === "confirmado" || Number(match?.confianza) >= 1;
    const canNavigateToMatch = provider.id === "almacen_del_celiaco"
      ? match?.metodo_busqueda !== "nombre"
      : (canOpenConfirmedUrlDirectly() || isConfirmedMatch);
    if (targetUrl && canNavigateToMatch && !sameCleanUrl(location.href, targetUrl)) {
      auto.navRetries = (auto.lastNavPosition === auto.position) ? (auto.navRetries || 0) + 1 : 0;
      auto.lastNavPosition = auto.position;
      if (auto.navRetries >= 2) {
        console.warn(`[BV autoload] nav loop detected pos=${auto.position} target=${targetUrl} current=${location.href}. Skipping nav, attempting add on current page.`);
        saveState();
      } else {
        notify(`Abriendo ficha: ${item.producto}`);
        sessionStorage.setItem(navKey, "1");
        saveState();
        location.href = sameOriginUrl(targetUrl);
        return;
      }
    }

    if (!canOpenConfirmedUrlDirectly() && !(isConfirmedMatch && targetUrl)) {
      const term = searchTermForItem(item);
      if (term) {
        if (auto.lastSearchPosition === auto.position) {
          auto.searchRetries = (auto.searchRetries || 0) + 1;
        } else {
          auto.searchRetries = 0;
          auto.lastSearchPosition = auto.position;
        }
        if (auto.searchRetries >= 2) {
          item.estado = "pendiente";
          item.motivo_pendiente = "No se encontro ficha automaticamente tras busqueda";
          auto.position += 1;
          auto.searchRetries = 0;
          saveState();
          notify(`Quedo pendiente (sin ficha): ${item.producto}`);
          window.setTimeout(processAutoLoad, 500);
          return;
        }
        notify(`Buscando ficha: ${item.producto}`);
        sessionStorage.setItem(navKey, "1");
        await adapter.buscarProducto(term);
        return;
      }
    }

    // CV4 fix: wait for SPA page to be actionable before preparing/adding,
    // pero intentar igual aunque no llegue (Angular puede mentir).
    const actionableStart = Date.now();
    let actionable = false;
    while (Date.now() - actionableStart < 8000) {
      try {
        if (typeof adapter.isOnActionablePage === "function" && adapter.isOnActionablePage()) {
          actionable = true;
          break;
        }
      } catch (err) {
        console.warn("[BV autoload] isOnActionablePage threw", err);
      }
      await sleep(250);
    }
    console.log(`[BV autoload] item=${item.producto} actionable=${actionable} elapsed=${Date.now() - actionableStart}ms url=${location.href}`);

    await adapter.prepararCantidad(item.cantidad);
    // CV5 fix: tras navegar y preparar, esperar un toque extra para que Angular
    // procese el cambio de cantidad antes de buscar el boton agregar.
    await sleep(400);
    const ok = await adapter.agregarAlCarrito(item.cantidad);
    console.log(`[BV autoload] item=${item.producto} agregar=${ok}`);
    if (!ok) {
      item.estado = "pendiente";
      item.motivo_pendiente = "No se pudo cargar automaticamente";
      auto.position += 1;
      saveState();
      notify(`Quedo pendiente: ${item.producto}`);
      window.setTimeout(processAutoLoad, 500);
      return;
    }
    item.estado = "cargado";
    item.url_cargada = location.href;
    logAction("carga_automatica");
    auto.position += 1;
    saveState();
    notify(`Cargado: ${item.producto}`);
    window.setTimeout(processAutoLoad, 700);
  }

  function openSuggestedProduct() {
    const item = currentItem();
    if (!item) {
      notify("No hay producto pendiente.");
      return;
    }
    const match = matchForItem(item);
    if (match?.url) {
      location.href = match.url;
      return;
    }
  const first = state.ultimoResultadoBusqueda[0];
  if (first?.url) {
    location.href = first.url;
    return;
  }
  if (cvNaturalOpenFirstVisibleDetail()) {
    return;
  }
  notify("No encontre una ficha sugerida para abrir.");
}

  function openCart() {
    const target = cartUrlForProvider();
    if (!target) {
      notify("No encontre una ruta de carrito para este proveedor.");
      return;
    }
    location.href = target;
  }

  async function showPanelReport(title, message) {
    return openPanelDialog({ title, message, confirm: false, acceptLabel: "Listo" });
  }

  function localCandidatesText(candidates) {
    const list = Array.isArray(candidates) ? candidates : [];
    if (!list.length) {
      return "Sin candidatos locales.";
    }
    return list.slice(0, 6).map((candidate, index) => {
      const name = candidate.nombre || candidate.producto_proveedor || candidate.product || "Producto";
      const sku = candidate.sku || candidate.product_id || "";
      const score = Number.isFinite(Number(candidate.confianza)) ? ` | confianza ${Math.round(Number(candidate.confianza) * 100)}%` : "";
      return `${index + 1}. ${name}${sku ? ` | ${sku}` : ""}${score}`;
    }).join("\n");
  }

  function applyAiSuggestionToItem(item, payload) {
    const suggestion = payload?.ia?.suggestion || {};
    const candidate = suggestion.candidate || payload?.candidatos_locales?.[0] || null;
    const line = suggestion.resumen || suggestion.reason || (candidate ? `IA sugirio ${candidate.nombre || candidate.producto_proveedor || "un candidato"}.` : "IA no encontro candidato claro.");
    if (candidate) {
      item.match_proveedor = {
        estado: "sugerido_ia",
        confianza: Number(candidate.confianza || suggestion.score || 0),
        requiere_revision: true,
        busqueda_usable: candidate.busqueda_usable || candidate.sku || candidate.nombre || item.producto,
        product_id: candidate.product_id || candidate.product_id_proveedor || "",
        sku: candidate.sku || candidate.sku_proveedor || "",
        nombre: candidate.nombre || candidate.producto_proveedor || "",
        descripcion: candidate.descripcion || candidate.descripcion_proveedor || "",
        url: candidate.url || candidate.url_proveedor || "",
        precio: candidate.precio || candidate.precio_referencia || "",
      };
      item.motivo_pendiente = "sugerido por IA: falta confirmar equivalencia";
    } else {
      item.motivo_pendiente = "IA no encontro candidato claro";
    }
    return { candidate, line };
  }

  // ----- Batch matcheo IA (estado + funciones) -----
  const batchState = {
    propuestas: [],          // raw del backend (cada uno con item, propuesta, candidatos_locales_top5, etc)
    decisiones: new Map(),   // idx -> "ok" | "no" | "skip"
    filter: "alta",          // "alta" | "media" | "baja" | "sin_match" | "todas"
    activeIdx: 0,            // indice activo dentro de la lista filtrada
    counters: { alta: 0, media: 0, baja: 0, sin_match: 0, todas: 0 },
  };

  function batchTierForEntry(entry) {
    return BVShared.batchTier(entry);
  }

  function batchFilteredList() {
    const filtered = batchState.filter === "todas"
      ? batchState.propuestas
      : batchState.propuestas.filter((entry) => batchTierForEntry(entry) === batchState.filter);
    return BVShared.sortBatchEntries(filtered);
  }

  function batchSetFilter(filter) {
    batchState.filter = filter;
    batchState.activeIdx = 0;
    batchRender();
  }

  async function batchGenerateMatches() {
    if (!provider?.id) {
      notify("Falta proveedor activo.");
      return;
    }
    // Primero traer cuantos productos Dux estan asignados a este proveedor
    let duxItems = [];
    try {
      const duxResult = await chrome.runtime.sendMessage({
        type: "BV_DUX_PRODUCTS_BY_PROVIDER",
        proveedor_id: provider.id,
      });
      if (duxResult?.ok) {
        duxItems = duxResult.payload?.productos || [];
      }
    } catch {}
    const pedidoItems = (state.pedido || []).map((p) => ({ producto: p.producto, codigo: p.codigo || "", cantidad: p.cantidad || "" }));

    if (!duxItems.length && !pedidoItems.length) {
      notify("No hay productos Dux asignados a este proveedor ni pedido cargado.");
      return;
    }

    // Elegir fuente. Antes calcular cuantos ya estan confirmados para no asustar con costo inflado.
    const skipMsgDux = duxItems.length ? `\n(El sistema saltea las que ya tengan equivalencia confirmada. Si tenes muchas confirmadas, lo real a procesar es menor.)` : "";

    let useSource = "dux";
    if (duxItems.length && pedidoItems.length) {
      const choice = await confirmPanel(
        "Elegir productos a matchear",
        `OPCION 1: ${duxItems.length} productos Dux asignados a ${provider.name}. RECOMENDADO inversion unica.\nOPCION 2: ${pedidoItems.length} items del pedido cargado. Rapido para el pedido de hoy.${skipMsgDux}\n\nAceptar = OPCION 1. Cancelar = OPCION 2.`,
        `OPCION 1 (${duxItems.length})`,
        `OPCION 2 (${pedidoItems.length})`
      );
      useSource = choice ? "dux" : "pedido";
    } else if (!duxItems.length) {
      useSource = "pedido";
    }

    const items = useSource === "dux" ? duxItems : pedidoItems;
    if (!items.length) {
      notify("Sin items para procesar.");
      return;
    }

    const costEstimateLow = (items.length * 0.0005).toFixed(2);
    const costEstimateHigh = (items.length * 0.001).toFixed(2);

    const goAhead = await confirmPanel(
      "Confirmar matcheo masivo",
      `Fuente: ${useSource === "dux" ? "Productos Dux asignados a " + provider.name : "Pedido actual"}\nItems: ${items.length}\nCosto IA estimado: $${costEstimateLow} - $${costEstimateHigh} USD\nTiempo: ~${Math.ceil(items.length / 4)} segundos a varios minutos\n\nNO graba equivalencias hasta que vos aprobes lote en la tabla de revision.\n\nContinuar?`,
      "Si, generar",
      "Cancelar"
    );
    if (!goAhead) return;
    notify(`Procesando ${items.length} items con IA... puede tardar.`);
    const estimatedSeconds = Math.max(8, Math.ceil(items.length / 4));
    const startMs = Date.now();
    setActivity("IA matcheo", 0, estimatedSeconds, `Esperando IA... 0/${estimatedSeconds}s estimados`);
    const heartbeat = window.setInterval(() => {
      const elapsedSec = Math.floor((Date.now() - startMs) / 1000);
      const pct = Math.min(elapsedSec, estimatedSeconds);
      const tail = elapsedSec > estimatedSeconds ? " (tardando mas de lo estimado, segui esperando)" : "";
      setActivity("IA matcheo", pct, estimatedSeconds, `IA procesando ${items.length} items - ${elapsedSec}s transcurridos${tail}`);
    }, 1000);
    try {
      const result = await chrome.runtime.sendMessage({
        type: "BV_BATCH_SUGGEST",
        proveedor_id: provider.id,
        items,
        use_ia: true,
      });
      window.clearInterval(heartbeat);
      clearActivity();
      if (!result?.ok) {
        notify(`Error batch-suggest: ${result?.error || result?.payload?.error || "sin respuesta"}`);
        return;
      }
      const s = result.payload?.stats || {};
      notify(`Lote listo. Procesados: ${s.total_a_procesar||0}. IA OK: ${s.ia_ok||0}. Conf alta: ${s.conf_alta_95||0} | media: ${s.conf_media_80_95||0} | baja: ${s.conf_baja_menos_80||0}. Ya confirmados (skip): ${s.total_ya_confirmados||0}. Apreta "Revisar lote IA pendiente".`);
    } catch (err) {
      window.clearInterval(heartbeat);
      clearActivity();
      notify(`Error: ${err.message}`);
    }
  }

  async function batchOpenReview() {
    if (!provider?.id) {
      notify("Falta proveedor activo.");
      return;
    }
    try {
      const result = await chrome.runtime.sendMessage({
        type: "BV_BATCH_SOMBRA",
        proveedor_id: provider.id,
      });
      if (!result?.ok) {
        notify(`Error cargando lote: ${result?.error || result?.payload?.error || "sin respuesta"}`);
        return;
      }
      batchState.propuestas = result.payload?.propuestas || [];
      if (!batchState.propuestas.length) {
        notify("No hay propuestas pendientes para este proveedor. Primero apreta 'Generar matcheo masivo IA'.");
        return;
      }
      batchState.decisiones = new Map();
      batchState.filter = "alta";
      batchState.activeIdx = 0;
      batchUpdateCounters();
      document.querySelector(`#${PREFIX}-batch-overlay`).dataset.open = "true";
      batchRender();
    } catch (err) {
      notify(`Error: ${err.message}`);
    }
  }

  function batchCloseOverlay() {
    document.querySelector(`#${PREFIX}-batch-overlay`).dataset.open = "false";
  }

  function resetBatchStateLocal() {
    batchState.propuestas = [];
    batchState.decisiones = new Map();
    batchState.filter = "alta";
    batchState.activeIdx = 0;
    batchState.counters = { alta: 0, media: 0, baja: 0, sin_match: 0, todas: 0 };
    const overlay = document.querySelector(`#${PREFIX}-batch-overlay`);
    if (overlay) overlay.dataset.open = "false";
    const tableEl = document.querySelector(`#${PREFIX}-batch-table`);
    if (tableEl) tableEl.innerHTML = "";
    document.querySelectorAll(`#${PREFIX}-batch-overlay [data-counter]`).forEach((el) => {
      el.textContent = "0";
    });
  }

  async function manualAssignFlow({ productoBV, codigoBV, onSuccess }) {
    if (!provider?.id) {
      notify("Falta proveedor activo.");
      return false;
    }
    const productoSafe = String(productoBV || "").trim();
    if (!productoSafe) {
      notify("Falta el producto Buena Vida a vincular.");
      return false;
    }
    const sku = window.prompt(
      `Asignar equivalencia manual\n\nProducto Buena Vida: ${productoSafe}\n\nIngresa SKU o codigo del proveedor (${provider.name || provider.id}):`,
      ""
    );
    if (!sku || !String(sku).trim()) return false;
    const skuClean = String(sku).trim();
    let nombreOverride = "";
    let urlOverride = "";
    try {
      const result = await chrome.runtime.sendMessage({
        type: "BV_LOOKUP_SKU",
        proveedor_id: provider.id,
        sku: skuClean,
      });
      if (!result?.ok) {
        notify(`Error lookup: ${result?.error || result?.payload?.error || "sin respuesta"}`);
        return false;
      }
      if (result.payload?.found) {
        const prod = result.payload.producto || {};
        const ok = await confirmPanel(
          "Confirmar equivalencia manual",
          `Vincular:\n\nBuena Vida: ${productoSafe}\n\ncon\n\nProveedor (${provider.name || provider.id}):\nSKU: ${skuClean}\nNombre: ${prod.nombre || "(sin nombre)"}\nURL: ${prod.url || "(sin url)"}\n\nConfirmar?`,
          "Si, vincular",
          "Cancelar"
        );
        if (!ok) return false;
      } else {
        const nombreManual = window.prompt(
          `SKU ${skuClean} NO esta en el catalogo aprendido de ${provider.name || provider.id}.\n\nTipea el NOMBRE del producto en el proveedor (o Cancelar):`,
          ""
        );
        if (!nombreManual || !String(nombreManual).trim()) return false;
        nombreOverride = String(nombreManual).trim();
        const urlManual = window.prompt(
          `URL del producto (opcional, podes dejar vacio):`,
          ""
        );
        urlOverride = String(urlManual || "").trim();
      }
    } catch (err) {
      notify(`Error lookup: ${err.message}`);
      return false;
    }
    try {
      const result = await chrome.runtime.sendMessage({
        type: "BV_ASSIGN_MANUAL",
        proveedor_id: provider.id,
        producto_buena_vida: productoSafe,
        codigo_buena_vida: String(codigoBV || "").trim(),
        sku_proveedor: skuClean,
        nombre_proveedor_override: nombreOverride,
        url_proveedor_override: urlOverride,
      });
      if (!result?.ok) {
        notify(`Error asignar: ${result?.error || result?.payload?.error || "sin respuesta"}`);
        return false;
      }
      notify(`Equivalencia confirmada: ${productoSafe} -> SKU ${skuClean}.`);
      if (typeof onSuccess === "function") onSuccess(result.payload);
      return true;
    } catch (err) {
      notify(`Error asignar: ${err.message}`);
      return false;
    }
  }

  async function manualAssignFromBatchRow(propIdx) {
    const entry = batchState.propuestas.find((p) => p.idx === propIdx);
    if (!entry) return;
    const ok = await manualAssignFlow({
      productoBV: entry.item?.producto || "",
      codigoBV: entry.item?.codigo || "",
      onSuccess: () => {
        batchState.decisiones.set(propIdx, "ok");
        batchState.propuestas = batchState.propuestas.filter((p) => p.idx !== propIdx);
        batchUpdateCounters();
        batchRender();
      },
    });
    if (!ok) return;
  }

  async function manualAssignFromPanel() {
    const item = currentItem();
    if (!item) {
      notify("Cargar un pedido primero (o seleccionar item activo).");
      return;
    }
    await manualAssignFlow({
      productoBV: item.producto || item.nombre || "",
      codigoBV: item.codigo_buena_vida || item.codigo || "",
    });
  }

  async function clearBatchReview() {
    if (!provider?.id) {
      notify("Falta proveedor activo.");
      return;
    }
    const ok = await confirmPanel(
      "Limpiar tabla de revision",
      `Voy a archivar la tabla de revision actual del proveedor ${provider.name || provider.id}.\n\nLos archivos se renombran a .archived_<fecha>.jsonl (no se borran, son recuperables).\n\nDespues, podes correr "Pedir sugerencias IA" de nuevo con tabla virgen.\n\nContinuar?`,
      "Si, limpiar",
      "Cancelar"
    );
    if (!ok) return;
    try {
      const result = await chrome.runtime.sendMessage({
        type: "BV_CLEAR_SOMBRA",
        proveedor_id: provider.id,
      });
      if (!result?.ok) {
        notify(`Error limpiar tabla: ${result?.error || result?.payload?.error || "sin respuesta"}`);
        return;
      }
      const moved = result.payload?.archived || [];
      resetBatchStateLocal();
      notify(`Tabla de revision limpia. Archivos archivados: ${moved.length}.`);
    } catch (err) {
      notify(`Error: ${err.message}`);
    }
  }

  function batchUpdateCounters() {
    const c = { alta: 0, media: 0, baja: 0, sin_match: 0, todas: batchState.propuestas.length };
    for (const p of batchState.propuestas) {
      c[batchTierForEntry(p)]++;
    }
    batchState.counters = c;
  }

  function batchRender() {
    const overlay = document.querySelector(`#${PREFIX}-batch-overlay`);
    if (!overlay || overlay.dataset.open !== "true") return;
    const list = batchFilteredList();
    const container = overlay.querySelector(`#${PREFIX}-batch-table`);
    if (!list.length) {
      container.innerHTML = `<div style="padding:30px;text-align:center;color:#888">No hay propuestas en este filtro.</div>`;
    } else {
      container.innerHTML = list.map((p, i) => {
        const conf = Number(p.propuesta?.confianza || 0);
        const tier = batchTierForEntry(p);
        const noMatch = tier === "sin_match";
        const decision = batchState.decisiones.get(p.idx) || "";
        const isActive = i === batchState.activeIdx;
        const pName = p.item?.producto || "";
        const candName = p.propuesta?.nombre || "(IA sin match)";
        const motivo = noMatch ? BVShared.batchNoMatchReason(p) : (p.propuesta?.motivo || "Sin explicacion de la IA.");
        return `
          <div class="batch-row" data-list-idx="${i}" data-prop-idx="${p.idx}" data-active="${isActive ? 'true' : 'false'}" data-decision="${decision}">
            <div class="col-bv">${escapeHtml(pName)}<div class="row-meta">${escapeHtml(p.item?.cantidad || '')}</div></div>
            <div class="col-prov">${escapeHtml(candName)}<div class="row-meta">${escapeHtml(motivo).slice(0,140)}</div></div>
            <div class="col-conf" data-tier="${tier}">${noMatch ? "Sin match" : `${(conf*100).toFixed(0)}%`}</div>
            <div class="col-acciones">
              <button class="btn-no" data-action="no" data-on="${decision==='no'?'true':'false'}" title="Flecha izquierda">NO</button>
              <button class="btn-skip" data-action="skip" data-on="${decision==='skip'?'true':'false'}" title="Espacio">Saltar</button>
              <button class="btn-ok" data-action="ok" data-on="${decision==='ok'?'true':'false'}" title="Flecha derecha" ${noMatch ? "disabled" : ""}>OK</button>
              <button class="btn-manual" data-action="manual" title="Asignar equivalencia manual ingresando SKU">Manual</button>
            </div>
          </div>`;
      }).join("");
      // Wire clicks
      container.querySelectorAll(".batch-row").forEach((row) => {
        row.addEventListener("click", (event) => {
          const btn = event.target.closest("button[data-action]");
          if (btn) {
            const propIdx = Number(row.dataset.propIdx);
            if (btn.dataset.action === "manual") {
              manualAssignFromBatchRow(propIdx);
              event.stopPropagation();
              return;
            }
            batchSetDecision(propIdx, btn.dataset.action);
            event.stopPropagation();
            return;
          }
          batchState.activeIdx = Number(row.dataset.listIdx);
          batchRender();
        });
      });
      // Scroll into active
      const activeRow = container.querySelector(`.batch-row[data-active='true']`);
      if (activeRow) activeRow.scrollIntoView({ block: "nearest" });
    }
    // Toolbar counters + active filter
    overlay.querySelectorAll(`[data-batch-filter]`).forEach((b) => {
      b.dataset.active = (b.dataset.batchFilter === batchState.filter) ? "true" : "false";
    });
    Object.keys(batchState.counters).forEach((k) => {
      const span = overlay.querySelector(`[data-counter='${k}']`);
      if (span) span.textContent = batchState.counters[k];
    });
    overlay.querySelectorAll(`[data-bulk]`).forEach((button) => {
      button.disabled = batchState.filter === "sin_match";
      button.title = batchState.filter === "sin_match" ? "Los productos sin match no se pueden aprobar." : "";
    });
    // Counters
    const okCount = Array.from(batchState.decisiones.values()).filter((v) => v === "ok").length;
    const noCount = Array.from(batchState.decisiones.values()).filter((v) => v === "no").length;
    const skipCount = Array.from(batchState.decisiones.values()).filter((v) => v === "skip").length;
    const head = document.querySelector(`#${PREFIX}-batch-counters`);
    if (head) head.textContent = `Total: ${batchState.propuestas.length} | Aprobadas: ${okCount} | Rechazadas: ${noCount} | Saltadas: ${skipCount}`;
    const progress = document.querySelector(`#${PREFIX}-batch-progress`);
    if (progress) progress.textContent = `${batchState.activeIdx+1} de ${list.length} (filtro: ${batchState.filter})`;
    const confirmBtn = document.querySelector(`#${PREFIX}-batch-confirm-all`);
    if (confirmBtn) confirmBtn.textContent = `Grabar aprobadas (${okCount})`;
  }

  function batchSetDecision(propIdx, action) {
    if (!["ok","no","skip"].includes(action)) return;
    const entry = batchState.propuestas.find((proposal) => proposal.idx === propIdx);
    if (action === "ok" && BVShared.batchIsNoMatch(entry)) {
      notify("Un producto sin match no se puede aprobar. Marcalo NO o Saltar.");
      return;
    }
    batchState.decisiones.set(propIdx, action);
    // Avanzar al siguiente en la lista filtrada
    const list = batchFilteredList();
    if (batchState.activeIdx < list.length - 1) {
      batchState.activeIdx++;
    }
    batchRender();
  }

  function batchBulkAction(kind) {
    if (kind === "approve-filter") {
      // Aprueba TODAS las visibles del filtro actual, incluso las que estaban en NO/SKIP (sobreescribe).
      const list = batchFilteredList();
      const confirmar = window.confirm(`Aprobar TODAS las ${list.length} propuestas visibles del filtro "${batchState.filter}"? Esto va a sobrescribir cualquier decision previa en ese filtro.`);
      if (!confirmar) return;
      for (const p of list) batchState.decisiones.set(p.idx, "ok");
      batchRender();
      return;
    }
    if (kind === "approve-undecided") {
      // Aprueba TODAS las del filtro actual que NO tienen decision todavia. Respeta OK/NO/SKIP previos.
      const list = batchFilteredList();
      const sinDecidir = list.filter((p) => !batchState.decisiones.has(p.idx));
      if (!sinDecidir.length) {
        notify("No hay propuestas sin decidir en este filtro.");
        return;
      }
      const confirmar = window.confirm(`Aprobar ${sinDecidir.length} propuestas SIN DECIDIR del filtro "${batchState.filter}"? Las que ya marcaste NO/SKIP/OK no se tocan.`);
      if (!confirmar) return;
      for (const p of sinDecidir) batchState.decisiones.set(p.idx, "ok");
      batchRender();
      return;
    }
  }

  function batchKeyHandler(event) {
    const overlay = document.querySelector(`#${PREFIX}-batch-overlay`);
    if (!overlay || overlay.dataset.open !== "true") return;
    const list = batchFilteredList();
    if (!list.length) return;
    const activePropIdx = list[batchState.activeIdx]?.idx;
    if (activePropIdx == null) return;
    switch (event.key) {
      case "ArrowRight": event.preventDefault(); batchSetDecision(activePropIdx, "ok"); break;
      case "ArrowLeft": event.preventDefault(); batchSetDecision(activePropIdx, "no"); break;
      case " ": event.preventDefault(); batchSetDecision(activePropIdx, "skip"); break;
      case "ArrowDown":
      case "Enter": event.preventDefault();
        if (batchState.activeIdx < list.length - 1) { batchState.activeIdx++; batchRender(); }
        break;
      case "ArrowUp": event.preventDefault();
        if (batchState.activeIdx > 0) { batchState.activeIdx--; batchRender(); }
        break;
      case "Escape": event.preventDefault(); batchCloseOverlay(); break;
    }
  }

  async function batchConfirmAll() {
    console.log("[BV batch] confirm clicked. provider:", provider?.id);
    if (!provider?.id) {
      alert("BV ERROR: provider.id vacio. No puedo grabar.");
      return;
    }
    const decisiones = [];
    for (const [propIdx, accion] of batchState.decisiones.entries()) {
      const entry = batchState.propuestas.find((p) => p.idx === propIdx);
      if (!entry) continue;
      decisiones.push({ idx: propIdx, accion, sombra_entry: entry });
    }
    console.log("[BV batch] decisiones armadas:", decisiones.length);
    if (!decisiones.length) {
      alert("BV: no hay decisiones tomadas todavia. Aprobas algo primero.");
      return;
    }
    const okCount = decisiones.filter((d) => d.accion === "ok").length;
    const noCount = decisiones.filter((d) => d.accion === "no").length;
    // Usar window.confirm nativo: aparece arriba de todo, no depende del overlay.
    const goAhead = window.confirm(
      `GRABAR APROBACIONES BUENA VIDA\n\nProveedor: ${provider.name || provider.id}\nA grabar:\n  - ${okCount} equivalencias confirmadas\n  - ${noCount} rechazos\n\nNo se puede deshacer facil. Continuar?`
    );
    if (!goAhead) { console.log("[BV batch] usuario cancelo"); return; }
    notify(`Grabando ${okCount} equivalencias... espera el resultado.`);
    try {
      console.log("[BV batch] enviando sendMessage BV_CONFIRM_BATCH...");
      const result = await chrome.runtime.sendMessage({
        type: "BV_CONFIRM_BATCH",
        proveedor_id: provider.id,
        decisiones,
      });
      console.log("[BV batch] respuesta:", result);
      if (!result?.ok) {
        const errMsg = result?.error || result?.payload?.error || "sin respuesta";
        alert(`BV ERROR confirm-batch: ${errMsg}\n\nMira la consola DevTools.`);
        notify(`Error confirm-batch: ${errMsg}`);
        return;
      }
      const p = result.payload || {};
      const msg = `LISTO. Aprobadas: ${p.aprobadas||0} | Rechazadas: ${p.rechazadas||0} | Saltadas: ${p.saltadas||0}`;
      alert(`BV: ${msg}`);
      notify(msg);
      batchCloseOverlay();
      try { await refreshAssistantHealth(); } catch {}
    } catch (err) {
      console.error("[BV batch] error:", err);
      alert(`BV ERROR JS: ${err.message}\n\nMira consola DevTools.`);
      notify(`Error: ${err.message}`);
    }
  }

  // ----- end batch matcheo -----

  async function suggestCurrentWithAi() {
    const item = currentItem();
    if (!item) {
      notify("No hay producto pendiente.");
      return;
    }
    try {
      notify("Consultando IA para sugerir equivalencia...");
      const result = await chrome.runtime.sendMessage({ type: "BV_AI_SUGGEST_EQUIVALENCE", item });
      if (!result?.ok) {
        throw new Error(result?.payload?.error || result?.error || "No se pudo consultar IA.");
      }
      const payload = result.payload;
      const ai = payload.ia || {};
      const candidatesText = localCandidatesText(payload.candidatos_locales || []);
      if (!ai.configured) {
        await showPanelReport("IA sugerir", `IA no configurada todavia.\n\nMientras tanto, mejores candidatos locales:\n${candidatesText}`);
        notify("IA no configurada. Mostre candidatos locales.");
        return;
      }
      if (!ai.ok) {
        await showPanelReport("IA sugerir", `La IA no pudo responder bien.\n${ai.error || "Sin detalle"}\n\nCandidatos locales:\n${candidatesText}`);
        notify("La IA no pudo sugerir. Mostre candidatos locales.");
        return;
      }
      const { candidate, line } = applyAiSuggestionToItem(item, payload);
      saveState();
      renderStatus();
      await showPanelReport("IA sugerir", `${line}\n\nCandidatos locales:\n${candidatesText}\n\nNo se cargo nada. Abrir sugerido y confirmar equivalencia si Tati lo valida.`);
      notify(candidate ? "IA sugirio un producto. Abrir sugerido para revisarlo." : "IA no encontro candidato claro.");
    } catch (error) {
      notify(`No pude consultar IA: ${error.message}`);
    }
  }

  async function reviewPendingWithAi() {
    if (!state.pedido.length) {
      notify("Primero trae el pedido desde el asistente.");
      return;
    }
    const pendientes = pendingItems();
    if (!pendientes.length) {
      notify("No quedan pendientes para revisar con IA.");
      renderStatus();
      return;
    }
    const ok = await confirmPanel(
      "IA revisar pendientes",
      `Voy a pedirle a la IA sugerencias para ${pendientes.length} pendiente(s).\n\nNo voy a cargar nada ni confirmar equivalencias. Solo dejo sugerencias para revisar.`,
      "Revisar",
      "Cancelar"
    );
    if (!ok) {
      return;
    }
    const originalIndex = state.indice;
    let suggested = 0;
    let failed = 0;
    for (let position = 0; position < pendientes.length; position += 1) {
      const { item, index } = pendientes[position];
      state.indice = index;
      saveState();
      setActivity("IA pendientes", position + 1, pendientes.length, `IA revisando ${position + 1}/${pendientes.length}: ${item.producto}`);
      notify(`IA revisando ${position + 1}/${pendientes.length}: ${item.producto}`);
      try {
        const result = await chrome.runtime.sendMessage({ type: "BV_AI_SUGGEST_EQUIVALENCE", item });
        if (!result?.ok) {
          throw new Error(result?.payload?.error || result?.error || "No se pudo consultar IA.");
        }
        const payload = result.payload;
        const ai = payload.ia || {};
        if (!ai.configured) {
          item.motivo_pendiente = "IA no configurada";
          failed += 1;
        } else if (!ai.ok) {
          item.motivo_pendiente = `IA sin respuesta: ${ai.error || "sin detalle"}`;
          failed += 1;
        } else {
          const { candidate } = applyAiSuggestionToItem(item, payload);
          if (candidate) {
            suggested += 1;
          } else {
            failed += 1;
          }
        }
      } catch (error) {
        item.motivo_pendiente = `IA error: ${error.message}`;
        failed += 1;
      }
      saveState();
      renderStatus();
      await sleep(700);
    }
    clearActivity();
    state.indice = Math.min(originalIndex, Math.max(0, state.pedido.length - 1));
    saveState();
    renderStatus();
    notify(`IA termino pendientes. Sugeridos: ${suggested}. Sin candidato/error: ${failed}.`);
  }

  function formatMoney(value) {
    const number = Number(value);
    if (!Number.isFinite(number)) {
      return "";
    }
    return `$ ${number.toLocaleString("es-AR", { maximumFractionDigits: 2 })}`;
  }

  function auditCartText(payload) {
    const hallazgos = payload?.hallazgos || [];
    const observaciones = payload?.observaciones || [];
    const aiSuggestion = payload?.ia?.suggestion || {};
    const lines = [
      "Auditoria de carrito",
      `Productos revisados: ${payload?.auditados || 0}`,
      `Hallazgos: ${hallazgos.length}`,
      `Observaciones: ${observaciones.length}`,
    ];

    if (aiSuggestion.resumen) {
      lines.push("", `IA: ${aiSuggestion.resumen}`);
    }
    const actions = Array.isArray(aiSuggestion.acciones) ? aiSuggestion.acciones : [];
    if (actions.length) {
      lines.push("", "Recomendaciones IA:");
      actions.slice(0, 6).forEach((action, index) => {
        lines.push(
          `${index + 1}. ${action.producto || "Producto"}: ${action.recomendacion || "revisar"}${Number.isFinite(Number(action.ahorro_estimado)) ? ` | ahorro aprox ${formatMoney(action.ahorro_estimado)}` : ""}${action.riesgo ? ` | ${action.riesgo}` : ""}`
        );
      });
    } else if (hallazgos.length) {
      lines.push("", "Mejores alternativas calculadas:");
      hallazgos.slice(0, 6).forEach((finding, index) => {
        const best = finding.alternativas?.[0] || {};
        lines.push(
          `${index + 1}. ${finding.producto_buena_vida}: ${best.nombre || "alternativa"} (${formatMoney(best.costo_total)}) vs actual ${formatMoney(finding.actual?.costo_total)}`
        );
      });
    } else if (observaciones.length) {
      lines.push("", "Packs equivalentes sin ahorro claro:");
      observaciones.slice(0, 6).forEach((finding, index) => {
        const best = finding.alternativas?.[0] || {};
        lines.push(
          `${index + 1}. ${finding.producto_buena_vida}: ${best.nombre || "alternativa"} (${formatMoney(best.costo_total)}) cuesta igual que lo actual`
        );
      });
    } else {
      lines.push("", "No encontre una alternativa claramente mas barata con el catalogo actual.");
    }
    lines.push("", "No cambie el carrito. Tati decide si corrige algo.");
    return lines.join("\n");
  }

  async function auditCartWithAi() {
    if (!state.pedido.length) {
      notify("Primero trae el pedido desde el asistente.");
      return;
    }
    const cargados = state.pedido.filter((item) => item.estado === "cargado" && matchForItem(item)?.nombre);
    if (!cargados.length) {
      notify("Todavia no hay productos cargados con equivalencia para auditar.");
      return;
    }
    try {
      notify(`IA auditando carrito: ${cargados.length} producto(s)...`);
      const result = await chrome.runtime.sendMessage({ type: "BV_AI_AUDIT_CART", items: state.pedido });
      if (!result?.ok) {
        throw new Error(result?.payload?.error || result?.error || "No se pudo auditar.");
      }
      const text = auditCartText(result.payload);
      await showPanelReport("IA auditar carrito", text);
      addLogEntry({
        accion: "ia_audita_carrito",
        estado: `${result.payload?.hallazgos?.length || 0} hallazgos`,
      });
      saveState();
      notify(`Auditoria lista: ${result.payload?.hallazgos?.length || 0} hallazgo(s).`);
    } catch (error) {
      notify(`No pude auditar carrito: ${error.message}`);
    }
  }

  function sameCleanUrl(left, right) {
    try {
      const normalize = (u) => {
        const url = new URL(u, location.origin);
        const productQuery = provider.id === "almacen_del_celiaco" && url.searchParams.get("cod")
          ? `?cod=${url.searchParams.get("cod")}`
          : "";
        return `${url.protocol}//${url.hostname.replace(/^www\./, "")}${url.pathname}${productQuery}`.replace(/\/+$/, "");
      };
      const a = normalize(left);
      const b = normalize(right);
      // match.url may lack slug (/producto/990) while location has full slug (/producto/990/nombre...)
      return a === b || a.startsWith(b + "/") || b.startsWith(a + "/");
    } catch {
      return left === right;
    }
  }

  function sameOriginUrl(url) {
    try {
      const target = new URL(url, location.origin);
      const curr = new URL(location.href);
      const targetBase = target.hostname.replace(/^www\./, "");
      const currBase = curr.hostname.replace(/^www\./, "");
      if (targetBase === currBase) {
        target.hostname = curr.hostname;
      }
      return target.toString();
    } catch {
      return url;
    }
  }

  function setActivity(label, current, total, detail = "") {
    runtime.activity = { label, current, total, detail };
    renderActivity();
  }

  function clearActivity() {
    runtime.activity = null;
    renderActivity();
  }

  function renderActivity() {
    const wrap = document.querySelector(`#${PREFIX}-activity`);
    const fill = document.querySelector(`#${PREFIX}-activity-fill`);
    const text = document.querySelector(`#${PREFIX}-activity-text`);
    if (!wrap || !fill || !text) {
      return;
    }

    const auto = state.auto?.active
      ? {
          label: "Autocarga",
          current: Math.min((Number(state.auto.position || 0) + 1), Math.max(1, Number(state.auto.queue?.length || 0))),
          total: Math.max(1, Number(state.auto.queue?.length || 0)),
          detail: `Autocarga ${Math.min((Number(state.auto.position || 0) + 1), Math.max(1, Number(state.auto.queue?.length || 0)))}/${Math.max(1, Number(state.auto.queue?.length || 0))}: intentando carga`,
        }
      : null;

    const source = runtime.activity || auto;
    if (!source) {
      wrap.dataset.visible = "false";
      fill.style.width = "0%";
      text.textContent = "";
      return;
    }

    const total = Math.max(1, Number(source.total || 0));
    const current = Math.max(0, Number(source.current || 0));
    const percent = Math.max(4, Math.min(100, Math.round((current / total) * 100)));
    wrap.dataset.visible = "true";
    fill.style.width = `${percent}%`;
    text.textContent = source.detail || `${source.label}: ${current}/${total}`;
  }

  function scheduleAutoLoad() {
    if (!state.auto?.active) {
      return;
    }
    const navKey = `${STORAGE_PREFIX}:auto-navigating`;
    const wasNavigation = sessionStorage.getItem(navKey);
    sessionStorage.removeItem(navKey);
    if (!wasNavigation) {
      state.auto = null;
      saveState();
      return;
    }
    window.setTimeout(processAutoLoad, 600);
  }

  function closePanelDialog(result) {
    const dialog = document.querySelector(`#${PREFIX}-dialog`);
    if (dialog) {
      dialog.dataset.open = "false";
    }
    const resolver = runtime.dialogResolver;
    runtime.dialogResolver = null;
    if (resolver) {
      resolver(result);
    }
  }

  function openPanelDialog({ title, message, confirm = false, acceptLabel = "Aceptar", cancelLabel = "Cancelar" }) {
    const dialog = document.querySelector(`#${PREFIX}-dialog`);
    if (!dialog) {
      return Promise.resolve(false);
    }
    const titleNode = dialog.querySelector("[data-role='title']");
    const bodyNode = dialog.querySelector("[data-role='body']");
    const acceptButton = dialog.querySelector("[data-role='accept']");
    const cancelButton = dialog.querySelector("[data-role='cancel']");
    if (!titleNode || !bodyNode || !acceptButton || !cancelButton) {
      return Promise.resolve(false);
    }
    titleNode.textContent = title || "Buena Vida";
    bodyNode.textContent = message || "";
    acceptButton.textContent = acceptLabel;
    cancelButton.textContent = cancelLabel;
    cancelButton.style.display = confirm ? "" : "none";
    dialog.dataset.open = "true";
    return new Promise((resolve) => {
      runtime.dialogResolver = resolve;
    });
  }

  function confirmPanel(title, message, acceptLabel = "Aceptar", cancelLabel = "Cancelar") {
    return openPanelDialog({ title, message, confirm: true, acceptLabel, cancelLabel });
  }

  function setSearchDraft(force = false) {
    const input = document.querySelector(`#${PREFIX}-query`);
    if (!input) {
      return;
    }
    if (!force && input === document.activeElement) {
      return;
    }
    const item = currentItem();
    input.value = item ? searchTermForItem(item) : "";
  }

  function renderOperationLog() {
    const box = document.querySelector(`#${PREFIX}-log`);
    if (!box) {
      return;
    }
    const recent = state.log.slice(-8).reverse();
    if (!recent.length) {
      box.innerHTML = '<span class="small">Sin movimientos todavia.</span>';
      return;
    }
    box.innerHTML = recent
      .map((entry) => {
        const label = entry.producto_pedido || entry.producto || entry.accion || "Movimiento";
        const detail = entry.motivo || entry.cantidad_cargada || entry.cantidad || entry.estado || "";
        return `<div class="log-row"><strong>${escapeHtml(label)}</strong><span>${escapeHtml(entry.accion || "")}${detail ? ` - ${escapeHtml(detail)}` : ""}</span></div>`;
      })
      .join("");
  }

  function isOnActionablePage() {
    if (typeof adapter.isOnActionablePage === "function") {
      return Boolean(adapter.isOnActionablePage());
    }
    return Boolean(genericFindQuantityInput() && genericFindAddButton());
  }

  function updateRiskyActionButtons() {
    const actionable = isOnActionablePage();
    if (!actionable) {
      const qty = !!genericFindQuantityInput();
      const add = !!genericFindAddButton();
      console.log(`[BV ${provider.id}] addToCart disabled: qty_input=${qty} add_button=${add} url=${location.href}`);
    }
    for (const selector of [`#${PREFIX}-prepare`, `#${PREFIX}-add`]) {
      const button = document.querySelector(selector);
      if (button) {
        button.disabled = !actionable;
      }
    }
    const confirmButton = document.querySelector(`#${PREFIX}-confirm`);
    if (confirmButton) {
      const canUndo = Boolean(currentItem()?.equivalence_undo?.server);
      confirmButton.textContent = canUndo ? "Deshacer equivalencia" : "Confirmar equiv.";
      confirmButton.disabled = false;
    }

    const guard = document.querySelector(`#${PREFIX}-page-guard`);
    if (!guard) {
      return;
    }
    if (actionable) {
      guard.textContent = "Ficha de producto detectada";
      guard.dataset.ready = "true";
      return;
    }
    if ((state.ultimoResultadoBusqueda || []).length === 1) {
      guard.textContent = "Unico resultado detectado. Abrir sugerido para revisar";
      guard.dataset.ready = "false";
      return;
    }
    guard.textContent = "Abrir ficha exacta antes de cargar";
    guard.dataset.ready = "false";
  }

  function renderPanelMode() {
    const hasOrder = state.pedido.length > 0;
    const actionable = isOnActionablePage();
    setVisible(`${PREFIX}-search-wrap`, hasOrder);
    setVisible(`${PREFIX}-order-tools`, hasOrder);
    setVisible(`${PREFIX}-product-tools`, hasOrder);
    setVisible(`${PREFIX}-review-wrap`, hasOrder);
    setVisible(`${PREFIX}-support-wrap`, true);
    setVisible(`${PREFIX}-stop-auto`, Boolean(state.auto?.active));
    const productTools = document.querySelector(`#${PREFIX}-product-tools`);
    if (productTools) {
      productTools.dataset.ready = actionable ? "true" : "false";
    }
    const autoBtn = document.querySelector(`#${PREFIX}-auto`);
    if (autoBtn) {
      if (state.auto?.active) {
        autoBtn.textContent = "PARAR pedido automatico";
        autoBtn.style.background = "#cf1322";
        autoBtn.style.color = "#fff";
      } else {
        autoBtn.textContent = "Pedido automatico";
        autoBtn.style.background = "";
        autoBtn.style.color = "";
      }
    }
  }

  function renderHealthSummary() {
    const node = document.querySelector(`#${PREFIX}-meta`);
    if (!node) {
      return;
    }
    if (!runtime.health?.ok) {
      node.textContent = "Asistente local sin respuesta.";
      return;
    }
    const providerCatalogField = `catalogo_${provider.id}_productos`;
    const providerEquivalenceField = `equivalencias_${provider.id}_confirmadas`;
    const providerCatalog = Number(runtime.health[providerCatalogField] || state.ultimoCatalogo?.length || 0);
    const centralCatalog = Number(runtime.health.catalogo_proveedor_productos || 0);
    const providerEquivalences = Number(runtime.health[providerEquivalenceField] || 0);
    const globalEquivalences = Number(runtime.health.equivalencias_confirmadas || 0);
    node.textContent = `Dux BV: ${centralCatalog} | Cat. prov.: ${providerCatalog} | Equiv. prov.: ${providerEquivalences} | Global: ${globalEquivalences}`;
  }

  async function refreshAssistantHealth() {
    runtime.health = await getHealthFromLocal();
    await hydrateProviderEquivalenceCount();
    renderHealthSummary();
  }

  async function hydrateProviderEquivalenceCount() {
    if (!runtime.health?.ok || !provider.id) {
      return;
    }
    const field = `equivalencias_${provider.id}_confirmadas`;
    if (Number(runtime.health[field] || 0) > 0) {
      return;
    }
    const providerQueries = [provider.id, provider.name, ...(provider.aliases || [])].filter(Boolean);
    for (const providerQuery of providerQueries) {
      const payload = await getFromLocal(`/api/equivalences?provider=${encodeURIComponent(providerQuery)}`);
      const rows = Array.isArray(payload?.equivalencias) ? payload.equivalencias : [];
      const confirmed = rows.filter((row) => {
        const status = String(row?.estado || "").toLowerCase();
        return status === "confirmado" || (row?.usable_directo && !row?.requiere_revision);
      });
      if (confirmed.length) {
        runtime.health[field] = confirmed.length;
        return;
      }
    }
  }

  async function exportLog() {
    const payload = {
      proveedor: provider.name,
      motor: provider.engine,
      pedido: state.pedido,
      log: state.log,
    };
    await copyJsonToClipboard(payload, "Resultado copiado.");
  }

  async function clearAssistant() {
    state.pedido = [];
    state.indice = 0;
    state.log = [];
    state.auto = null;
    state.ultimoCatalogo = [];
    state.ultimoResultadoBusqueda = [];
    saveState();
    const input = document.querySelector(`#${PREFIX}-input`);
    if (input) {
      input.value = "";
    }
    resetBatchStateLocal();
    if (provider?.id) {
      try {
        const result = await chrome.runtime.sendMessage({
          type: "BV_CLEAR_SOMBRA",
          proveedor_id: provider.id,
        });
        const moved = result?.payload?.archived?.length || 0;
        notify(`Asistente limpiado. Tabla revision tambien limpia (${moved} archivos archivados).`);
      } catch (err) {
        notify(`Asistente limpiado local. Backend tabla revision fallo: ${err.message}`);
      }
    } else {
      notify("Asistente limpiado.");
    }
  }

  function setPanelVisible(visible) {
    const panel = document.querySelector(`#${PANEL_ID}`);
    localStorage.setItem(PANEL_VISIBLE_KEY, visible ? "true" : "false");
    if (panel) {
      panel.style.display = visible ? "block" : "none";
    }
  }

  function togglePanelVisible() {
    const panel = document.querySelector(`#${PANEL_ID}`);
    const current = panel ? panel.style.display !== "none" : localStorage.getItem(PANEL_VISIBLE_KEY) !== "false";
    setPanelVisible(!current);
  }

  function setupPanelToggleMessage() {
    if (typeof chrome === "undefined" || !chrome.runtime?.onMessage) {
      return;
    }
    chrome.runtime.onMessage.addListener((message) => {
      if (message?.type === "BV_TOGGLE_PANEL") {
        togglePanelVisible();
      }
      return false;
    });
  }

  async function updateCatalog() {
    try {
      setActivity("Catalogo", 1, 3, "Buscando productos del catalogo...");
      notify("Buscando productos del catalogo...");
      const products = uniqueProducts(await adapter.extraerCatalogo((info) => {
        const pages = Number(info?.pagesSeen || 0);
        const found = Number(info?.productsSoFar || 0);
        const ep = info?.entrypointIndex && info?.entrypointTotal
          ? `entrada ${info.entrypointIndex}/${info.entrypointTotal}`
          : "buscando";
        setActivity("Catalogo", 1, 3, `${ep} - ${pages} pag, ${found} productos hasta ahora`);
      }));
      if (!products.length) {
        clearActivity();
        notify("No encontre productos para guardar en catalogo.");
        return;
      }
      setActivity("Catalogo", 2, 3, `Guardando ${products.length} producto(s)...`);
      state.ultimoCatalogo = products;
      saveState();
      const payload = { provider: provider.id, productos: products };
      const saved = await postToLocal("/api/catalog/save", payload);
      if (saved) {
        clearActivity();
        notify(`Catalogo actualizado: ${saved.cantidad || products.length} productos.`);
        logAction("actualizar_catalogo", { catalogo_guardado: products.length });
        return;
      }
      downloadJson(`catalogo_${provider.id}_aprendido.json`, {
        ok: true,
        proveedor: provider.id.toUpperCase(),
        cantidad: products.length,
        actualizado_en: new Date().toISOString(),
        productos: products,
      });
      await copyJsonToClipboard(payload, "No pude hablar con la app local. Deje el catalogo descargado y copiado.");
      logAction("actualizar_catalogo_fallback", { catalogo_guardado: products.length });
    } catch (error) {
      notify(`No pude actualizar catalogo: ${error.message || error}`);
    } finally {
      clearActivity();
    }
  }

  async function undoEquivalence(item) {
    const undo = item?.equivalence_undo;
    if (!undo?.server) {
      notify("No hay una reversion segura disponible para esta equivalencia.");
      return;
    }
    const ok = await confirmPanel(
      "Deshacer equivalencia",
      `Se restaurara el estado anterior de:\n\n${item.producto}\n\nEl servidor creara un backup antes de modificar las equivalencias.`,
      "Deshacer",
      "Cancelar"
    );
    if (!ok) return;
    const result = await postToLocal("/api/equivalences/undo", undo.server);
    if (!result?.ok) {
      notify("No se pudo deshacer. La equivalencia actual no fue modificada.");
      return;
    }
    const previous = undo.previous_ui || {};
    item.estado = previous.estado || "pendiente";
    if (previous.match_proveedor) item.match_proveedor = previous.match_proveedor;
    else delete item.match_proveedor;
    if (previous.match) item.match = previous.match;
    else delete item.match;
    if (previous.motivo_pendiente) item.motivo_pendiente = previous.motivo_pendiente;
    else delete item.motivo_pendiente;
    delete item.equivalence_undo;
    saveState();
    logAction("deshacer_equivalencia");
    notify("Equivalencia deshecha. Se restauro el estado anterior.");
  }

  async function confirmEquivalence() {
    const item = currentItem();
    if (!item) {
      notify("No hay producto pendiente.");
      return;
    }
    if (item.equivalence_undo?.server) {
      await undoEquivalence(item);
      return;
    }
    const product = adapter.extraerProductoActual();
    if (!product?.nombre && !product?.url) {
      notify("No pude leer el producto actual para confirmar equivalencia.");
      return;
    }
    const providerProductId = product.product_id || (provider.id === "cv_natural" ? cvNaturalProductIdFromUrl(product.url || location.href) : "");
    const providerSku = provider.id === "cv_natural" && product.sku && product.sku === providerProductId ? "" : (product.sku || "");
    const usableSearch = provider.id === "cv_natural"
      ? (providerProductId || providerSku || product.nombre || item.producto)
      : (providerSku || providerProductId || product.nombre || item.producto);
    const payload = {
      proveedor: provider.name.toUpperCase(),
      codigo_buena_vida: item.codigo_buena_vida || "",
      producto_buena_vida: item.producto || "",
      sku_proveedor: providerSku,
      product_id_proveedor: providerProductId,
      producto_proveedor: product.nombre || "",
      descripcion_proveedor: product.descripcion || "",
      url_proveedor: product.url || location.href,
      precio_referencia: product.precio || "",
      busqueda_usable: usableSearch,
      origen: "confirmado_desde_asistente_web",
    };
    const confirmed = await confirmPanel(
      "Confirmar equivalencia",
      `Producto Buena Vida:\n${payload.producto_buena_vida}\n\nProducto proveedor:\n${payload.producto_proveedor}\n\nCodigo: ${payload.product_id_proveedor || payload.sku_proveedor || "sin codigo"}\nURL: ${payload.url_proveedor}`,
      "Confirmar",
      "Cancelar"
    );
    if (!confirmed) return;
    const previousUi = {
      estado: item.estado,
      match_proveedor: item.match_proveedor ? JSON.parse(JSON.stringify(item.match_proveedor)) : null,
      match: item.match ? JSON.parse(JSON.stringify(item.match)) : null,
      motivo_pendiente: item.motivo_pendiente || "",
    };
    const saved = await postToLocal("/api/equivalences/save", payload);
    if (saved) {
      item.estado = "equivalencia_confirmada";
      item.match_proveedor = {
        estado: "confirmado",
        confianza: 1,
        requiere_revision: false,
        busqueda_usable: payload.busqueda_usable,
        product_id: payload.product_id_proveedor,
        sku: payload.sku_proveedor,
        nombre: payload.producto_proveedor,
        descripcion: payload.descripcion_proveedor,
        url: payload.url_proveedor,
        precio: payload.precio_referencia,
      };
      if (saved.undo) {
        item.equivalence_undo = { server: saved.undo, previous_ui: previousUi };
      }
      saveState();
      logAction("confirmar_equivalencia", { producto_proveedor: payload.producto_proveedor });
      notify("Equivalencia confirmada y guardada.");
      return;
    }
    notify("No pude guardar la equivalencia. No se modifico ningun dato.");
  }

  function notify(message) {
    const status = document.querySelector(`#${PREFIX}-status`);
    if (status) {
      status.textContent = message;
      status.style.transition = "background-color 0.35s ease";
      status.style.padding = "6px 8px";
      status.style.borderRadius = "6px";
      status.style.fontWeight = "700";
      status.style.backgroundColor = "#fff2a8";
      status.style.color = "#1f2933";
      window.clearTimeout(runtime.notifyFadeTimer);
      runtime.notifyFadeTimer = window.setTimeout(() => {
        status.style.backgroundColor = "transparent";
        status.style.fontWeight = "400";
        status.style.color = "#42524b";
      }, 1800);
    }
    try { console.warn(`[BV ${provider.id}]`, message); } catch {}
  }

  function shouldAutoUpdateCatalog() {
    return String(location.hash || "").includes("bv-auto=update-catalog");
  }

  function clearAutoUpdateCatalogFlag() {
    if (!shouldAutoUpdateCatalog()) {
      return;
    }
    const cleanUrl = `${location.pathname}${location.search}`;
    history.replaceState(null, "", cleanUrl);
  }

  function scheduleAutoCatalogUpdate() {
    if (!shouldAutoUpdateCatalog()) {
      return;
    }
    clearAutoUpdateCatalogFlag();
    window.setTimeout(async () => {
      notify("Campana de catalogos iniciada desde el dashboard...");
      await updateCatalog();
    }, 1400);
  }

  function renderStatus() {
    const progress = document.querySelector(`#${PREFIX}-progress`);
    const currentBox = document.querySelector(`#${PREFIX}-current`);
    const coverage = document.querySelector(`#${PREFIX}-match-coverage`);
    if (!progress || !currentBox || !coverage) {
      return;
    }
    const current = currentItem();
    const loaded = state.pedido.filter((item) => item.estado === "cargado").length;
    const pending = pendingItems().length;
    const { counts, percentages, widths, total } = matchCoverage();
    const fueraCount = state.pedido.filter((item) => matchForItem(item)?.probable_fuera_de_catalogo).length;
    progress.textContent = state.pedido.length ? `${Math.min(state.indice + 1, state.pedido.length)} / ${state.pedido.length}` : "Sin pedido";
    coverage.dataset.visible = total ? "true" : "false";
    coverage.innerHTML = total
      ? `<div class="match-coverage-bar" aria-label="Confirmadas ${percentages[0]}%, sugerencias ${percentages[1]}%, sin match ${percentages[2]}%">
          <span class="confirmed" style="width:${widths[0]}%"></span>
          <span class="suggested" style="width:${widths[1]}%"></span>
          <span class="unmatched" style="width:${widths[2]}%"></span>
        </div>
        <div class="match-coverage-legend">
          <span class="confirmed">Confirmadas ${percentages[0]}% (${counts[0]})</span>
          <span class="suggested">Sugerencias ${percentages[1]}% (${counts[1]})</span>
          <span class="unmatched">Sin match ${percentages[2]}% (${counts[2]})</span>
        </div>
        ${fueraCount ? `<div class="match-coverage-warning">OJO: ${fueraCount} producto(s) con equivalencia a items que pueden no estar mas en el catalogo del proveedor.</div>` : ""}`
      : "";
    const currentMatch = current ? matchForItem(current) : null;
    const fueraTag = currentMatch?.probable_fuera_de_catalogo
      ? `<div class="fuera-de-catalogo-tag">OJO: el producto del proveedor puede no estar mas en el catalogo. Verificar antes de cargar.</div>`
      : "";
    currentBox.innerHTML = current
      ? `<strong>${escapeHtml(current.producto)}</strong><br><span>${escapeHtml(current.cantidad)}</span><br><small>${escapeHtml(current.estado)}</small><br><span class="small">Cargados al carrito: ${loaded} | Falta cargar al carrito: ${pending}</span>${fueraTag}`
      : "Pega un pedido para empezar.";
    renderPanelMode();
    renderHealthSummary();
  renderActivity();
  updateRiskyActionButtons();
  updateSearchModeButtons();
  setSearchDraft();
  renderOperationLog();
  ensureCurrentMatchHydrated();
}

  function buildPanel() {
    if (document.querySelector(`#${PANEL_ID}`)) {
      return;
    }

    const panel = document.createElement("section");
    panel.id = PANEL_ID;
    panel.innerHTML = `
      <style>
        #${PANEL_ID},#${PANEL_ID} *{box-sizing:border-box!important;font-family:Arial,sans-serif!important;letter-spacing:0!important;text-transform:none!important}
        #${PANEL_ID}{position:fixed!important;right:18px!important;bottom:18px!important;z-index:2147483647!important;width:342px!important;max-width:342px!important;max-height:82vh!important;overflow:auto!important;background:#fff!important;color:#1f2933!important;border:1px solid #c9d6c5!important;box-shadow:0 18px 44px rgba(0,0,0,.18)!important;border-radius:8px!important;font:13px/1.4 Arial,sans-serif!important}
        #${PANEL_ID} header{display:flex!important;justify-content:space-between!important;align-items:center!important;padding:10px 12px!important;background:${provider.themeColor}!important;color:#fff!important;font-weight:700!important}
        #${PANEL_ID} main{padding:12px!important}
        #${PANEL_ID} .subtitle{font-size:11px!important;text-transform:uppercase!important;letter-spacing:.04em!important;opacity:.85!important}
        #${PANEL_ID} .small{font-size:12px!important;color:#53635a!important}
        #${PANEL_ID} textarea{width:100%!important;min-height:84px!important;box-sizing:border-box!important;resize:vertical!important;border:1px solid #cdd5cb!important;border-radius:6px!important;padding:8px!important;font:12px/1.35 Consolas,monospace!important;color:#1f2933!important;background:#fff!important}
        #${PANEL_ID} input{width:100%!important;min-height:38px!important;border:1px solid #cdd5cb!important;border-radius:6px!important;padding:8px!important;font:12px/1.35 Arial,sans-serif!important;color:#1f2933!important;background:#fff!important}
        #${PANEL_ID} select{width:100%!important;min-height:34px!important;border:1px solid #cdd5cb!important;border-radius:6px!important;padding:6px!important;font:12px/1.35 Arial,sans-serif!important;color:#1f2933!important;background:#fff!important}
        #${PANEL_ID} button{display:inline-flex!important;align-items:center!important;justify-content:center!important;min-height:38px!important;width:100%!important;border:0!important;border-radius:6px!important;padding:7px 8px!important;background:${provider.themeColor}!important;color:#fff!important;cursor:pointer!important;font-weight:700!important;font-size:12px!important;line-height:1.2!important;text-align:center!important;white-space:normal!important}
        #${PANEL_ID} button.secondary{background:#eef3ec!important;color:#334433!important}
        #${PANEL_ID} button.secondary[data-active='true']{background:${provider.themeColor}!important;color:#fff!important}
        #${PANEL_ID} button.warning{background:#b7791f!important;color:#fff!important}
        #${PANEL_ID} .grid{display:grid!important;grid-template-columns:1fr 1fr!important;gap:7px!important;margin-top:8px!important}
        #${PANEL_ID} .compact-grid{margin-top:6px!important}
        #${PANEL_ID} .mode-grid{display:grid!important;grid-template-columns:1fr 1fr 1fr!important;gap:5px!important;margin-top:5px!important}
        #${PANEL_ID} .mode-grid button{min-height:28px!important;padding:4px 5px!important;font-size:11px!important;border-radius:5px!important}
        #${PANEL_ID} .top-gap{margin-top:8px!important}
        #${PREFIX}-meta{margin-top:8px!important}
        #${PREFIX}-activity[data-visible='false'],#${PREFIX}-search-wrap[data-visible='false'],#${PREFIX}-order-tools[data-visible='false'],#${PREFIX}-product-tools[data-visible='false'],#${PREFIX}-review-wrap[data-visible='false'],#${PREFIX}-support-wrap[data-visible='false'],#${PREFIX}-stop-auto[data-visible='false']{display:none!important}
        #${PREFIX}-activity{margin-top:8px!important}
        #${PANEL_ID} .activity-bar{height:8px!important;border-radius:999px!important;background:#dfe8dc!important;overflow:hidden!important}
        #${PANEL_ID} .activity-bar span{display:block!important;height:100%!important;width:0!important;background:${provider.themeColor}!important}
        #${PREFIX}-match-coverage[data-visible='false']{display:none!important}
        #${PREFIX}-match-coverage{margin:8px 0!important}
        #${PANEL_ID} .match-coverage-bar{display:flex!important;width:100%!important;height:12px!important;overflow:hidden!important;border-radius:999px!important;background:#e5e7eb!important}
        #${PANEL_ID} .match-coverage-bar span{display:block!important;height:100%!important}
        #${PANEL_ID} .match-coverage-bar .confirmed{background:#52c41a!important}
        #${PANEL_ID} .match-coverage-bar .suggested{background:#fadb14!important}
        #${PANEL_ID} .match-coverage-bar .unmatched{background:#ff4d4f!important}
        #${PANEL_ID} .match-coverage-legend{display:grid!important;grid-template-columns:1fr 1fr 1fr!important;gap:4px!important;margin-top:5px!important;font-size:10px!important;font-weight:700!important;text-align:center!important}
        #${PANEL_ID} .match-coverage-legend .confirmed{color:#389e0d!important}
        #${PANEL_ID} .match-coverage-legend .suggested{color:#ad8b00!important}
        #${PANEL_ID} .match-coverage-legend .unmatched{color:#cf1322!important}
        #${PANEL_ID} .match-coverage-warning{margin-top:6px!important;padding:6px 8px!important;background:#fffbe6!important;border:1px solid #ffe58f!important;border-radius:6px!important;color:#7a5b1f!important;font-size:11px!important;font-weight:700!important;text-align:center!important}
        #${PANEL_ID} .fuera-de-catalogo-tag{margin-top:6px!important;padding:6px 8px!important;background:#fffbe6!important;border:1px solid #ffe58f!important;border-radius:6px!important;color:#7a5b1f!important;font-size:11px!important;font-weight:700!important}
        #${PREFIX}-current{border:1px solid #e2e8df!important;border-radius:6px!important;padding:8px!important;margin:8px 0!important;background:#f8faf7!important;color:#1f2933!important}
        #${PREFIX}-page-guard{margin-top:8px!important;padding:8px!important;border-radius:6px!important;background:#f6efe0!important;color:#7a5b1f!important}
        #${PREFIX}-page-guard[data-ready='true']{background:#e8f4e7!important;color:#35613a!important}
        #${PREFIX}-status{margin-top:8px!important;color:#42524b!important;font-size:12px!important}
        #${PREFIX}-find-results{display:none!important;max-height:240px!important;overflow:auto!important;border:1px solid #d8e1d5!important;border-radius:6px!important;background:#f8faf7!important;padding:6px!important}
        #${PREFIX}-find-results[data-open='true']{display:block!important}
        #${PANEL_ID} .find-row{display:grid!important;grid-template-columns:auto 1fr!important;gap:6px!important;align-items:center!important;padding:6px 8px!important;margin-top:4px!important;background:#fff!important;border:1px solid #d8e1d5!important;border-radius:5px!important;cursor:pointer!important;color:#243229!important;text-align:left!important}
        #${PANEL_ID} .find-row:hover{background:#eaf3e3!important}
        #${PANEL_ID} .find-row strong{font-size:12px!important;color:#1f2933!important}
        #${PANEL_ID} .find-row .find-meta{font-size:11px!important;color:#5b6b62!important}
        #${PANEL_ID} .find-row .find-group{font-size:10px!important;font-weight:700!important;padding:2px 6px!important;border-radius:3px!important;background:#eef3ec!important;color:#395239!important}
        #${PANEL_ID} .find-row .find-group[data-group='0']{background:#d9f7be!important;color:#237804!important}
        #${PANEL_ID} .find-row .find-group[data-group='1']{background:#fff7e6!important;color:#ad6800!important}
        #${PANEL_ID} .find-row .find-group[data-group='2']{background:#fff1f0!important;color:#a8071a!important}
        #${PANEL_ID} details{margin-top:8px!important}
        #${PANEL_ID} details summary{cursor:pointer!important;font-weight:700!important;color:#1f2933!important}
        #${PREFIX}-log{margin-top:8px!important;display:grid!important;gap:6px!important}
        #${PANEL_ID} .log-row{display:flex!important;flex-direction:column!important;gap:2px!important;padding:7px 8px!important;border:1px solid #d8e1d5!important;border-radius:6px!important;background:#f8faf7!important}
        #${PREFIX}-dialog{display:none!important;position:fixed!important;inset:0!important;background:rgba(15,23,18,.35)!important;align-items:center!important;justify-content:center!important;padding:18px!important;z-index:2147483647!important}
        #${PREFIX}-dialog[data-open='true']{display:flex!important}
        #${PANEL_ID} .dialog-card{width:min(320px,100%)!important;background:#fff!important;border-radius:8px!important;box-shadow:0 20px 50px rgba(0,0,0,.22)!important;padding:14px!important;color:#1f2933!important}
        #${PANEL_ID} .dialog-body{white-space:pre-wrap!important;margin:8px 0 12px!important;font-size:12px!important;line-height:1.45!important}
        #${PANEL_ID} .dialog-actions{display:grid!important;grid-template-columns:1fr 1fr!important;gap:8px!important}
        #${PREFIX}-batch-overlay{display:none!important;position:fixed!important;inset:0!important;background:rgba(15,23,18,.55)!important;align-items:center!important;justify-content:center!important;padding:20px!important;z-index:2147483647!important}
        #${PREFIX}-batch-overlay[data-open='true']{display:flex!important}
        #${PREFIX}-batch-overlay .batch-card{width:min(940px,98vw)!important;max-height:92vh!important;background:#fff!important;border-radius:10px!important;box-shadow:0 24px 60px rgba(0,0,0,.3)!important;display:flex!important;flex-direction:column!important;overflow:hidden!important;font:13px/1.4 Arial,sans-serif!important}
        #${PREFIX}-batch-overlay header{display:flex!important;align-items:center!important;gap:10px!important;padding:10px 14px!important;border-bottom:1px solid #e3e8de!important;background:#f4f7f1!important}
        #${PREFIX}-batch-overlay header strong{flex:1!important;font-size:14px!important}
        #${PREFIX}-batch-overlay .batch-toolbar{display:flex!important;gap:6px!important;padding:8px 14px!important;border-bottom:1px solid #eee!important;flex-wrap:wrap!important;align-items:center!important}
        #${PREFIX}-batch-overlay .batch-toolbar button{font-size:11px!important;padding:5px 10px!important}
        #${PREFIX}-batch-overlay .batch-toolbar button[data-active='true']{background:#1f2933!important;color:#fff!important;border-color:#1f2933!important}
        #${PREFIX}-batch-overlay .batch-shortcuts-help{padding:5px 14px!important;background:#f0f5ec!important;border-bottom:1px solid #e3e8de!important;font-size:11px!important;color:#555!important;text-align:center!important}
        #${PREFIX}-batch-table{flex:1!important;overflow:auto!important;padding:0!important}
        #${PREFIX}-batch-table .batch-row{display:grid!important;grid-template-columns:1fr 1fr 60px 165px!important;gap:10px!important;padding:9px 14px!important;border-bottom:1px solid #f0f0f0!important;align-items:center!important;cursor:pointer!important}
        #${PREFIX}-batch-table .batch-row[data-active='true']{background:#fffbe6!important;border-left:4px solid #faad14!important;padding-left:10px!important}
        #${PREFIX}-batch-table .batch-row[data-decision='ok']{background:#f6ffed!important}
        #${PREFIX}-batch-table .batch-row[data-decision='no']{background:#fff1f0!important;text-decoration:line-through!important;opacity:.65!important}
        #${PREFIX}-batch-table .batch-row[data-decision='skip']{background:#fafafa!important;opacity:.55!important}
        #${PREFIX}-batch-table .col-bv{font-weight:600!important;color:#1f2933!important}
        #${PREFIX}-batch-table .col-prov{color:#395239!important}
        #${PREFIX}-batch-table .col-conf{text-align:center!important;font-weight:700!important;border-radius:4px!important;padding:3px 0!important}
        #${PREFIX}-batch-table .col-conf[data-tier='alta']{background:#d9f7be!important;color:#237804!important}
        #${PREFIX}-batch-table .col-conf[data-tier='media']{background:#fff7e6!important;color:#ad6800!important}
        #${PREFIX}-batch-table .col-conf[data-tier='baja']{background:#fff1f0!important;color:#a8071a!important}
        #${PREFIX}-batch-table .col-conf[data-tier='sin_match']{background:#f5f5f5!important;color:#595959!important}
        #${PREFIX}-batch-table .col-acciones{display:grid!important;grid-template-columns:repeat(4,1fr)!important;gap:4px!important}
        #${PREFIX}-batch-table .col-acciones button{font-size:11px!important;padding:4px 0!important;border-radius:4px!important;cursor:pointer!important;border:1px solid #d9d9d9!important;background:#fff!important}
        #${PREFIX}-batch-table .col-acciones button:disabled,#${PREFIX}-batch-overlay .batch-toolbar button:disabled{opacity:.4!important;cursor:not-allowed!important}
        #${PREFIX}-batch-table .col-acciones .btn-ok[data-on='true']{background:#52c41a!important;color:#fff!important;border-color:#52c41a!important}
        #${PREFIX}-batch-table .col-acciones .btn-no[data-on='true']{background:#f5222d!important;color:#fff!important;border-color:#f5222d!important}
        #${PREFIX}-batch-table .col-acciones .btn-skip[data-on='true']{background:#bfbfbf!important;color:#fff!important;border-color:#bfbfbf!important}
        #${PREFIX}-batch-table .col-acciones .btn-manual{background:#fff7e6!important;border-color:#fa8c16!important;color:#874d00!important;font-weight:600!important}
        #${PREFIX}-batch-table .row-meta{grid-column:1/-1!important;font-size:11px!important;color:#666!important;padding-top:4px!important}
        #${PREFIX}-batch-overlay footer{display:flex!important;gap:10px!important;align-items:center!important;padding:10px 14px!important;border-top:1px solid #e3e8de!important;background:#fafafa!important}
        #${PREFIX}-batch-overlay footer #${PREFIX}-batch-progress{flex:1!important}
      </style>
      <header>
        <div>
          <div>Buena Vida - ${provider.name}</div>
          <div class="subtitle">Modo ${provider.engine}</div>
        </div>
        <span id="${PREFIX}-progress">Sin pedido</span>
      </header>
      <main>
        <button id="${PREFIX}-load-current" style="width:100%">Traer pedido desde asistente</button>
        <div class="grid compact-grid">
          <button id="${PREFIX}-choose-excel" class="secondary">Elegir Excel</button>
          <button id="${PREFIX}-load-dux-provider" class="secondary">Dux proveedor</button>
        </div>
        <input id="${PREFIX}-file" type="file" accept=".xlsx,.xls" style="display:none!important">
        <div id="${PREFIX}-meta" class="small"></div>
        <div id="${PREFIX}-match-coverage" data-visible="false"></div>
        <div id="${PREFIX}-activity" data-visible="false">
          <div class="activity-bar"><span id="${PREFIX}-activity-fill"></span></div>
          <div id="${PREFIX}-activity-text" class="small"></div>
        </div>
        <div id="${PREFIX}-current"></div>
        <div id="${PREFIX}-search-wrap" data-visible="false">
          <label class="small" for="${PREFIX}-query">Buscar como</label>
          <input id="${PREFIX}-query" type="text" placeholder="Texto de busqueda">
          <div class="mode-grid">
            <button id="${PREFIX}-search-name" class="secondary">Nombre</button>
            <button id="${PREFIX}-search-sku" class="secondary">SKU</button>
            <button id="${PREFIX}-search-id" class="secondary">ID</button>
          </div>
          <div class="grid compact-grid">
            <button id="${PREFIX}-search">Buscar producto</button>
            <button id="${PREFIX}-open-match" class="secondary">Abrir sugerido</button>
          </div>
        </div>
        <div id="${PREFIX}-page-guard" class="small" data-ready="false"></div>
        <section id="${PREFIX}-order-tools" data-visible="false">
          <div class="grid">
            <input id="${PREFIX}-find-in-order" type="search" placeholder="Buscar producto en el pedido..." style="grid-column:1/-1;margin-bottom:4px">
            <div id="${PREFIX}-find-results" data-open="false" style="grid-column:1/-1"></div>
            <button id="${PREFIX}-save" class="secondary" style="grid-column:1/-1">Guardar pedido pegado</button>
            <button id="${PREFIX}-auto" style="grid-column:1/-1">Pedido automatico</button>
            <button id="${PREFIX}-prev" class="secondary">Anterior</button>
            <button id="${PREFIX}-next" class="secondary">Siguiente</button>
          </div>
        </section>
        <section id="${PREFIX}-product-tools" data-visible="false" data-ready="false">
          ${provider.id === "almacen_del_celiaco" ? `<label class="small" for="${PREFIX}-equivalence-search-method">Al confirmar, buscar despues por</label>
          <select id="${PREFIX}-equivalence-search-method">
            <option value="codigo" selected>Codigo (recomendado)</option>
            <option value="nombre">Nombre</option>
            <option value="url">URL</option>
          </select>` : ""}
          <div class="grid">
            <button id="${PREFIX}-prepare" class="secondary">Preparar cantidad</button>
            <button id="${PREFIX}-add">Agregar carrito</button>
            <button id="${PREFIX}-confirm" class="secondary">Confirmar equiv.</button>
            <button id="${PREFIX}-pending" class="warning">Marcar pendiente</button>
          </div>
        </section>
        <section id="${PREFIX}-review-wrap" data-visible="false">
          <details>
            <summary>IA y revision</summary>
            <div class="grid top-gap">
              <button id="${PREFIX}-ai-suggest" class="secondary" style="grid-column:1/-1">IA sugerir</button>
              <button id="${PREFIX}-ai-review" class="secondary" style="grid-column:1/-1">IA revisar pendientes</button>
              <button id="${PREFIX}-ai-audit-cart" class="secondary" style="grid-column:1/-1">IA auditar carrito</button>
              <button id="${PREFIX}-batch-generate" class="secondary" style="grid-column:1/-1;background:#fff7e6;border-color:#d48806">Pedir sugerencias IA</button>
              <button id="${PREFIX}-batch-review" class="secondary" style="grid-column:1/-1;background:#e6f7ff;border-color:#1890ff">Tabla de revision y confirmacion</button>
              <button id="${PREFIX}-manual-assign" class="secondary" style="grid-column:1/-1;background:#fff7e6;border-color:#fa8c16">Asignar equivalencia manual al item activo</button>
              <button id="${PREFIX}-batch-clear" class="secondary" style="grid-column:1/-1;background:#fff1f0;border-color:#cf1322">Limpiar tabla de revision</button>
            </div>
          </details>
        </section>
        <section id="${PREFIX}-support-wrap" data-visible="true">
          <details>
            <summary>Soporte</summary>
            <div class="grid top-gap">
              <button id="${PREFIX}-catalog" class="secondary" style="grid-column:1/-1">Actualizar catalogo</button>
              <button id="${PREFIX}-cart" class="secondary" style="grid-column:1/-1">Ver carrito</button>
              <button id="${PREFIX}-stop-auto" class="secondary" style="grid-column:1/-1" data-visible="false">Detener autocarga</button>
              <button id="${PREFIX}-export" class="secondary" style="grid-column:1/-1">Copiar resultado</button>
            </div>
            <textarea id="${PREFIX}-input" placeholder="Producto | Cantidad o pega JSON del pedido" style="margin-top:8px"></textarea>
            <button id="${PREFIX}-clear" class="secondary" style="width:100%;margin-top:8px;">Borrar asistente</button>
          </details>
        </section>
        <details id="${PREFIX}-log-wrap">
          <summary>Movimientos</summary>
          <div id="${PREFIX}-log"></div>
        </details>
        <div id="${PREFIX}-status"></div>
        <div id="${PREFIX}-dialog" data-open="false">
          <div class="dialog-card">
            <strong data-role="title">Buena Vida</strong>
            <div class="dialog-body" data-role="body"></div>
            <div class="dialog-actions">
              <button type="button" class="secondary" data-role="cancel">Cancelar</button>
              <button type="button" data-role="accept">Aceptar</button>
            </div>
          </div>
        </div>
        <div id="${PREFIX}-batch-overlay" data-open="false">
          <div class="batch-card">
            <header>
              <strong>Tabla de revision y confirmacion</strong>
              <span id="${PREFIX}-batch-counters" class="small"></span>
              <button type="button" class="secondary" id="${PREFIX}-batch-close">X cerrar</button>
            </header>
            <div class="batch-toolbar">
              <button type="button" class="secondary" data-batch-filter="alta">>= 95% <span data-counter="alta">0</span></button>
              <button type="button" class="secondary" data-batch-filter="media">80-95% <span data-counter="media">0</span></button>
              <button type="button" class="secondary" data-batch-filter="baja">< 80% <span data-counter="baja">0</span></button>
              <button type="button" class="secondary" data-batch-filter="sin_match">Sin match <span data-counter="sin_match">0</span></button>
              <button type="button" class="secondary" data-batch-filter="todas">Todas <span data-counter="todas">0</span></button>
              <span style="flex:1"></span>
              <button type="button" class="secondary" data-bulk="approve-filter" style="background:#d9f7be;border-color:#52c41a">Aprobar TODAS visibles</button>
              <button type="button" class="secondary" data-bulk="approve-undecided" style="background:#bae7ff;border-color:#1890ff">Aprobar las sin decidir</button>
            </div>
            <div class="batch-shortcuts-help"><- NO | espacio Saltar | -> OK | flecha arriba/abajo o Enter para mover | Esc cierra</div>
            <div id="${PREFIX}-batch-table"></div>
            <footer>
              <span class="small" id="${PREFIX}-batch-progress">0 de 0</span>
              <button type="button" class="secondary" id="${PREFIX}-batch-cancel">Cancelar</button>
              <button type="button" id="${PREFIX}-batch-confirm-all">Grabar aprobadas (0)</button>
            </footer>
          </div>
        </div>
      </main>`;

    document.body.appendChild(panel);

    document.querySelector(`#${PREFIX}-save`).addEventListener("click", () => {
      const input = document.querySelector(`#${PREFIX}-input`);
      state.pedido = sortPedidoByMatchGroup(parsePedido(input.value));
      state.indice = 0;
      state.log = [];
      saveState();
      setSearchDraft();
      notify(state.pedido.length ? "Pedido guardado." : "No encontre productos para guardar.");
    });
    const findInput = document.querySelector(`#${PREFIX}-find-in-order`);
    if (findInput) {
      findInput.addEventListener("input", (event) => renderFindResults(event.target.value));
    }
    document.querySelector(`#${PREFIX}-load-current`).addEventListener("click", loadCurrentOrder);
    document.querySelector(`#${PREFIX}-choose-excel`).addEventListener("click", chooseOrderExcel);
    document.querySelector(`#${PREFIX}-file`).addEventListener("change", handleOrderExcelSelected);
    document.querySelector(`#${PREFIX}-load-dux-provider`).addEventListener("click", loadDuxCatalogForProvider);
    document.querySelector(`#${PREFIX}-auto`).addEventListener("click", () => {
      if (state.auto?.active) {
        stopAutoLoad();
      } else {
        startAutoLoad();
      }
    });
    document.querySelector(`#${PREFIX}-stop-auto`).addEventListener("click", stopAutoLoad);
    document.querySelector(`#${PREFIX}-search`).addEventListener("click", searchCurrentItem);
    document.querySelector(`#${PREFIX}-search-name`).addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      searchCurrentItemBy("name").catch((error) => notify(`Error buscando por nombre: ${error?.message || error}`));
    });
    document.querySelector(`#${PREFIX}-search-sku`).addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      searchCurrentItemBy("sku").catch((error) => notify(`Error buscando por SKU: ${error?.message || error}`));
    });
    document.querySelector(`#${PREFIX}-search-id`).addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      searchCurrentItemBy("id").catch((error) => notify(`Error buscando por ID: ${error?.message || error}`));
    });
    document.querySelector(`#${PREFIX}-open-match`).addEventListener("click", openSuggestedProduct);
    document.querySelector(`#${PREFIX}-prepare`).addEventListener("click", prepareQuantity);
    document.querySelector(`#${PREFIX}-add`).addEventListener("click", addToCart);
    document.querySelector(`#${PREFIX}-catalog`).addEventListener("click", updateCatalog);
    document.querySelector(`#${PREFIX}-cart`).addEventListener("click", openCart);
    document.querySelector(`#${PREFIX}-confirm`).addEventListener("click", confirmEquivalence);
    document.querySelector(`#${PREFIX}-prev`).addEventListener("click", () => move(-1));
    document.querySelector(`#${PREFIX}-next`).addEventListener("click", () => move(1));
    document.querySelector(`#${PREFIX}-pending`).addEventListener("click", markPending);
    document.querySelector(`#${PREFIX}-export`).addEventListener("click", exportLog);
    document.querySelector(`#${PREFIX}-ai-suggest`).addEventListener("click", suggestCurrentWithAi);
    document.querySelector(`#${PREFIX}-ai-review`).addEventListener("click", reviewPendingWithAi);
    document.querySelector(`#${PREFIX}-ai-audit-cart`).addEventListener("click", auditCartWithAi);
    document.querySelector(`#${PREFIX}-batch-generate`).addEventListener("click", batchGenerateMatches);
    document.querySelector(`#${PREFIX}-batch-review`).addEventListener("click", batchOpenReview);
    document.querySelector(`#${PREFIX}-batch-clear`).addEventListener("click", clearBatchReview);
    document.querySelector(`#${PREFIX}-manual-assign`).addEventListener("click", manualAssignFromPanel);
    document.querySelector(`#${PREFIX}-batch-close`).addEventListener("click", batchCloseOverlay);
    document.querySelector(`#${PREFIX}-batch-cancel`).addEventListener("click", batchCloseOverlay);
    document.querySelector(`#${PREFIX}-batch-confirm-all`).addEventListener("click", batchConfirmAll);
    document.querySelectorAll(`#${PREFIX}-batch-overlay [data-batch-filter]`).forEach((btn) => {
      btn.addEventListener("click", (event) => batchSetFilter(event.currentTarget.dataset.batchFilter));
    });
    document.querySelectorAll(`#${PREFIX}-batch-overlay [data-bulk]`).forEach((btn) => {
      btn.addEventListener("click", (event) => batchBulkAction(event.currentTarget.dataset.bulk));
    });
    document.addEventListener("keydown", batchKeyHandler);
    document.querySelector(`#${PREFIX}-clear`).addEventListener("click", clearAssistant);
    document.querySelector(`#${PREFIX}-dialog [data-role='accept']`).addEventListener("click", () => closePanelDialog(true));
    document.querySelector(`#${PREFIX}-dialog [data-role='cancel']`).addEventListener("click", () => closePanelDialog(false));
    document.querySelector(`#${PREFIX}-dialog`).addEventListener("click", (event) => {
      if (event.target?.id === `${PREFIX}-dialog`) {
        closePanelDialog(false);
      }
    });
    refreshAssistantHealth();
    if (localStorage.getItem(PANEL_VISIBLE_KEY) === "false") {
      panel.style.display = "none";
    }
    updateSearchModeButtons();
    renderStatus();
    runPendingCvNaturalVisibleSearch();
    scheduleAutoCatalogUpdate();
    scheduleAutoLoad();
  }

  setupPanelToggleMessage();
  buildPanel();
})();
