(function () {
  "use strict";

  const STORAGE_KEY = "buenaVidaPepinoPedido";
  const INDEX_KEY = "buenaVidaPepinoIndice";
  const LOG_KEY = "buenaVidaPepinoLog";
  const MATCHES_KEY = "buenaVidaPepinoEquivalencias";
  const AUTO_KEY = "buenaVidaPepinoAutoCarga";
  const QUANTITY_DECISIONS_KEY = "buenaVidaPepinoCantidadDecisiones";
  const PANEL_VISIBLE_KEY = "buenaVidaPepinoPanelVisible";
  const SEARCH_MODE_KEY = "buenaVidaPepinoSearchMode";
  const SCRIPT_VERSION = "pepino-2026-04-23-1715";
  const shared = globalThis.BVPepinoShared || {};
  const sharedNormalizeText = shared.normalizeText || ((value) => String(value || "").toLowerCase().trim());
  const sharedSimplifySearchText = shared.simplifySearchText || ((value) => String(value || "").trim());
  const sharedNormalizeUnit = shared.normalizeUnit || (() => "");
  const sharedToBaseAmount = shared.toBaseAmount || (() => null);
  const sharedRequestedQuantity = shared.requestedQuantity || (() => null);
  const sharedPackageSizeFromTitle = shared.packageSizeFromTitle || (() => null);
  const sharedQuantityForProviderInput =
    shared.quantityForProviderInput || (() => ({ ok: false, message: "Faltan helpers compartidos." }));
  const STOP_WORDS = new Set([
    "pura",
    "puro",
    "x",
    "por",
    "de",
    "del",
    "la",
    "el",
    "los",
    "las",
    "1k",
    "1kg",
    "kg",
    "gr",
    "g",
    "cc",
    "ml",
    "lt",
    "litro",
    "litros",
  ]);
  const state = {
    pedido: loadJson(STORAGE_KEY, []),
    indice: Number(localStorage.getItem(INDEX_KEY) || 0),
    log: loadJson(LOG_KEY, []),
    equivalencias: loadJson(MATCHES_KEY, {}),
    quantityDecisions: loadJson(QUANTITY_DECISIONS_KEY, {}),
  };
  const runtime = {
    autoBusy: false,
    health: null,
    renderQueued: false,
    dialogResolver: null,
    activity: null,
    searchMode: localStorage.getItem(SEARCH_MODE_KEY) || "auto",
  };

  function loadJson(key, fallback) {
    try {
      return JSON.parse(localStorage.getItem(key) || "null") || fallback;
    } catch {
      return fallback;
    }
  }

  function loadAuto() {
    return loadJson(AUTO_KEY, null);
  }

  function saveAuto(auto) {
    if (auto) {
      localStorage.setItem(AUTO_KEY, JSON.stringify(auto));
    } else {
      localStorage.removeItem(AUTO_KEY);
    }
  }

  function clearAuto() {
    localStorage.removeItem(AUTO_KEY);
  }

  function saveState() {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state.pedido));
    localStorage.setItem(INDEX_KEY, String(state.indice));
    localStorage.setItem(LOG_KEY, JSON.stringify(state.log));
    localStorage.setItem(MATCHES_KEY, JSON.stringify(state.equivalencias));
    localStorage.setItem(QUANTITY_DECISIONS_KEY, JSON.stringify(state.quantityDecisions));
    renderStatus();
  }

  function normalizeText(value) {
    return sharedNormalizeText(value);
  }

  function payloadProviderLabels(payload) {
    const provider = payload?.contract?.proveedor || {};
    const summary = payload?.summary || {};
    const order = payload?.order || payload?.pedido || {};
    return [
      provider.id,
      provider.nombre,
      provider.nombre_pedido,
      summary.proveedor,
      order.proveedor,
      payload?.order?.proveedor,
    ].filter(Boolean);
  }

  function payloadMatchesPepino(payload) {
    const labels = payloadProviderLabels(payload).map(normalizeText);
    return !labels.length || labels.some((label) => label.includes("pepino"));
  }

  async function confirmProviderMismatch(payload, sourceLabel) {
    if (payloadMatchesPepino(payload)) return true;
    const pedidoProveedor = payloadProviderLabels(payload).find(Boolean) || "otro proveedor";
    return confirmPanel(
      "Pedido de otro proveedor",
      `Estas en Pepino, pero ${sourceLabel} parece ser de ${pedidoProveedor}.\n\nLo podes cargar igual si queres usar esos productos con Pepino, pero te aviso para no mezclar pedidos por error.`,
      "Cargar igual",
      "Cancelar"
    );
  }

  function centralCatalogProductMatchesPepino(product) {
    return [product?.proveedor, product?.proveedor_2, product?.proveedor_dux, product?.proveedor_principal]
      .some((value) => normalizeText(value).includes("pepino"));
  }

  function centralCatalogProductToOrderItem(product) {
    return {
      producto: product.producto || product.nombre || product.descripcion || "",
      codigo: product.codigo || product.cod_item || product.sku || "",
      cantidad: "",
      observaciones: "traido desde catalogo Dux para matcheo manual",
      busqueda: "",
      match: null,
      estado: "pendiente",
    };
  }

  function currentItem() {
    return state.pedido[state.indice] || null;
  }

  function searchTextForItem(item) {
    if (runtime.searchMode === "sku") return searchSkuForItem(item) || searchNameForItem(item);
    if (runtime.searchMode === "name") return searchNameForItem(item) || searchSkuForItem(item);
    const product = item?.producto || "";
    if (item?.match?.sku) return item.match.sku;
    if (item?.match?.busqueda_usable) return item.match.busqueda_usable;
    if (item?.busqueda) return item.busqueda;
    if (state.equivalencias[product]?.busqueda) return state.equivalencias[product].busqueda;
    return simplifySearchText(product);
  }

  function searchNameForItem(item) {
    const candidates = [item?.match?.nombre, item?.match?.producto_proveedor, item?.producto, item?.match?.busqueda_usable];
    return String(candidates.find((value) => String(value || "").trim()) || "").trim();
  }

  function searchSkuForItem(item) {
    const candidates = [item?.match?.sku, item?.match?.sku_proveedor, item?.match?.product_id, item?.codigo, item?.match?.busqueda_usable];
    return String(candidates.find((value) => String(value || "").trim()) || "").trim();
  }

  function setSearchMode(mode) {
    runtime.searchMode = mode;
    localStorage.setItem(SEARCH_MODE_KEY, mode);
    updateSearchModeButtons();
    setSearchDraft();
  }

  function updateSearchModeButtons() {
    const nameButton = document.querySelector("#bv-pepino-search-name");
    const skuButton = document.querySelector("#bv-pepino-search-sku");
    if (nameButton) nameButton.dataset.active = runtime.searchMode === "name" ? "true" : "false";
    if (skuButton) skuButton.dataset.active = runtime.searchMode === "sku" ? "true" : "false";
  }

  function simplifySearchText(product) {
    const rawTokens = normalizeText(product)
      .replace(/[^a-z0-9\s]/g, " ")
      .split(/\s+/)
      .filter(Boolean);

    const kept = rawTokens.filter((token) => !STOP_WORDS.has(token) && !/^\d+$/.test(token));
    if (kept.length <= 2) return kept.join(" ") || product;

    const distinctive = kept.filter((token) => token.length > 2);
    return (distinctive.length ? distinctive : kept).slice(0, 4).join(" ");
  }

  function setSearchDraft() {
    const item = currentItem();
    const input = document.querySelector("#bv-pepino-query");
    if (!input) return;
    input.value = item ? searchTextForItem(item) : "";
  }

  function mapPayloadToPedido(payload) {
    const items = payload?.contract?.items || payload?.order?.productos || [];
    const pedido = [];
    const descartados = [];
    items.forEach((item, index) => {
      const mapped = {
        producto: item.producto_interno || item.producto || "",
        codigo: item.sku_interno || item.codigo || item.match_proveedor?.codigo_buena_vida || "",
        cantidad: item.cantidad?.texto || item.cantidad_a_pedir?.texto || "",
        observaciones: item.observaciones || "",
        busqueda: item.busqueda_sugerida || item.busqueda_usable || "",
        match: item.match_proveedor || null,
        estado: "pendiente",
      };
      if (mapped.producto) {
        pedido.push(mapped);
      } else {
        descartados.push({
          index,
          cantidad: mapped.cantidad,
          observaciones: mapped.observaciones,
        });
      }
    });
    return { pedido, descartados };
  }

  async function traerPedido() {
    try {
      notify("Buscando pedido cargado en el asistente local...");
      const result = await chrome.runtime.sendMessage({ type: "BV_GET_CURRENT_ORDER" });
      if (!result?.ok) {
        const message = result?.payload?.error || result?.error || "No hay pedido cargado.";
        throw new Error(message);
      }
      const payload = result.payload;
      if (!(await confirmProviderMismatch(payload, "el pedido activo del dashboard"))) {
        notify("Pedido no cargado.");
        return;
      }

      const mapped = mapPayloadToPedido(payload);
      state.pedido = mapped.pedido;
      state.indice = 0;
      state.log = [];
      if (mapped.descartados.length) {
        state.log.push({
          fecha: new Date().toISOString(),
          accion: "pedido_descartado_sin_producto",
          proveedor: "pepino",
          cantidad: mapped.descartados.length,
          indices: mapped.descartados.map((item) => item.index),
        });
      }
      saveState();
      setSearchDraft();
      refreshAssistantHealth();
      if (mapped.descartados.length) {
        notify(`Pedido recibido: ${state.pedido.length} productos. Ojo: ${mapped.descartados.length} renglón(es) vinieron sin nombre y quedaron para revisión.`);
        return;
      }
      notify(`Pedido recibido: ${state.pedido.length} productos.`);
    } catch (error) {
      const message = String(error?.message || "");
      if (message.toLowerCase().includes("servidor local")) {
        notify("No encontré el asistente local Buena Vida. Revisá que esté abierto.");
        return;
      }
      notify("No encontré un pedido activo. Primero cargalo en el asistente Buena Vida.");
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
        if (result?.ok && result.payload) return result.payload;
        throw new Error(result?.payload?.error || result?.error || "No pude leer el Excel.");
      } catch {
        // Si Chrome acaba de recargar la extension, intento directo contra el asistente local.
      }
    }
    const response = await fetch(`http://127.0.0.1:8765/api/parse-xlsx?filename=${encodeURIComponent(file.name || "pedido.xlsx")}`, {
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
        if (result?.ok && result.payload) return result.payload;
      } catch {
        // fallback directo
      }
    }
    const response = await fetch("http://127.0.0.1:8765/api/catalog/dux", { cache: "no-store" });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || payload?.ok === false) {
      throw new Error(payload?.error || "No pude traer catalogo Dux.");
    }
    return payload;
  }

  async function refreshDuxCatalogFromLocal() {
    if (typeof chrome !== "undefined" && chrome.runtime?.sendMessage) {
      try {
        const result = await chrome.runtime.sendMessage({ type: "BV_REFRESH_DUX_CATALOG" });
        if (result?.ok && result.payload) return result.payload;
      } catch {
        // fallback directo
      }
    }
    const response = await fetch("http://127.0.0.1:8765/api/catalog/dux/refresh", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    });
    const payload = await response.json().catch(() => ({}));
    if (!response.ok || payload?.ok === false) {
      throw new Error(payload?.error || "No pude actualizar Dux.");
    }
    return payload;
  }

  async function chooseOrderExcel() {
    document.querySelector("#bv-pepino-file")?.click();
  }

  async function handleOrderExcelSelected(event) {
    const file = event.target?.files?.[0];
    event.target.value = "";
    if (!file) return;
    try {
      notify(`Leyendo ${file.name}...`);
      const payload = await parseXlsxWithLocal(file);
      if (!(await confirmProviderMismatch(payload, `el Excel ${file.name}`))) {
        notify("Excel no cargado.");
        return;
      }
      const mapped = mapPayloadToPedido(payload);
      state.pedido = mapped.pedido;
      state.indice = 0;
      state.log = [];
      saveState();
      setSearchDraft();
      refreshAssistantHealth();
      notify(`Excel cargado: ${state.pedido.length} productos.`);
    } catch (error) {
      notify(`No pude leer el Excel: ${error.message || error}`);
    }
  }

  async function loadDuxCatalogForPepino() {
    try {
      notify("Buscando productos Dux de Pepino...");
      let payload = await getDuxCatalogFromLocal();
      let products = Array.isArray(payload.productos) ? payload.productos : [];
      let assigned = products
        .filter(centralCatalogProductMatchesPepino)
        .map(centralCatalogProductToOrderItem)
        .filter((item) => item.producto);

      if (assigned.length < 300) {
        notify(`Dux local tiene ${assigned.length} productos Pepino. Actualizando Dux...`);
        payload = await refreshDuxCatalogFromLocal();
        products = Array.isArray(payload.productos) ? payload.productos : [];
        assigned = products
          .filter(centralCatalogProductMatchesPepino)
          .map(centralCatalogProductToOrderItem)
          .filter((item) => item.producto);
      }

      state.pedido = assigned;
      state.indice = 0;
      state.log = [];
      saveState();
      setSearchDraft();
      notify(state.pedido.length ? `Catalogo Dux Pepino cargado: ${state.pedido.length} productos.` : "No encontre productos Dux asignados a Pepino.");
    } catch (error) {
      notify(`No pude traer Dux: ${error.message || error}`);
    }
  }

  function findSearchInput() {
    return (
      document.querySelector('input[name="search"]') ||
      document.querySelector(".oe_search_box") ||
      document.querySelector('input[type="search"]')
    );
  }

  function absoluteUrl(value) {
    return new URL(value, location.origin).href;
  }

  function collectCategoryUrls(doc = document) {
    const urls = new Set([absoluteUrl("/shop")]);
    doc.querySelectorAll("[data-link-href^='/shop/category/']").forEach((node) => {
      urls.add(absoluteUrl(node.getAttribute("data-link-href")));
    });
    doc.querySelectorAll("a[href*='/shop/category/']").forEach((node) => {
      urls.add(absoluteUrl(node.getAttribute("href")));
    });
    return Array.from(urls);
  }

  function extractProductsFromDoc(doc, pageUrl) {
    return Array.from(doc.querySelectorAll(".o_wsale_product_btn[data-product_id]"))
      .map((node) => {
        const wrapper =
          node.closest("form") ||
          node.closest(".o_wsale_product_grid_wrapper") ||
          node.closest(".oe_product") ||
          node.parentElement;
        const nameLink =
          wrapper?.querySelector('a[itemprop="name"]') ||
          wrapper?.querySelector(".o_wsale_products_item_title a") ||
          wrapper?.querySelector("a[href*='/shop/']");
        const img = wrapper?.querySelector("img");
        const priceNode = wrapper?.querySelector("[itemprop='price']");
        return {
          product_id: node.dataset.product_id || "",
          sku: node.dataset.product_sku || "",
          nombre: node.dataset.product_name || nameLink?.textContent?.trim() || "",
          precio: Number(node.dataset.product_price || priceNode?.textContent || 0) || "",
          moneda: node.dataset.product_currency || "",
          url: nameLink?.href || "",
          imagen: img?.src || "",
          imagen_alt: img?.alt || "",
          pagina_origen: pageUrl,
        };
      })
      .filter((product) => product.product_id && product.nombre);
  }

  function collectPagerUrls(doc, pageUrl) {
    const current = new URL(pageUrl);
    const urls = new Set();
    doc.querySelectorAll(".products_pager a[href], a.page-link[href]").forEach((node) => {
      const href = node.getAttribute("href") || "";
      if (!href || href.includes("#")) return;
      const url = new URL(href, location.origin);
      if (url.origin !== location.origin) return;
      if (!url.pathname.startsWith("/shop")) return;
      if (url.href !== current.href) urls.add(url.href);
    });
    return Array.from(urls);
  }

  async function fetchDoc(url) {
    const response = await fetch(url, { credentials: "include", cache: "no-store" });
    const html = await response.text();
    return new DOMParser().parseFromString(html, "text/html");
  }

  async function updateCatalog() {
    const button = document.querySelector("#bv-pepino-catalog");
    if (button) button.disabled = true;

    try {
      const queue = collectCategoryUrls();
      const seen = new Set();
      const productsById = new Map();
      const maxUrls = 260;
      let lastSavedCount = 0;

      setActivity("Catalogo Pepino", 0, maxUrls);
      notify(`Actualizando catalogo: ${queue.length} categorias detectadas...`);

      while (queue.length && seen.size < maxUrls) {
        const url = queue.shift();
        if (!url || seen.has(url)) continue;
        seen.add(url);

        setActivity("Catalogo Pepino", seen.size, maxUrls, `Paginas ${seen.size}/${maxUrls} | productos ${productsById.size}`);
        notify(`Catalogo: pagina ${seen.size}, productos ${productsById.size}`);
        const doc = await fetchDoc(url);

        for (const product of extractProductsFromDoc(doc, url)) {
          productsById.set(product.product_id || product.sku || product.url, product);
        }

        for (const nextUrl of collectPagerUrls(doc, url)) {
          if (!seen.has(nextUrl) && queue.length < maxUrls) queue.push(nextUrl);
        }

        if (seen.size % 10 === 0 && productsById.size !== lastSavedCount) {
          await saveCatalogChunk(Array.from(productsById.values()));
          lastSavedCount = productsById.size;
        }

        await new Promise((resolve) => setTimeout(resolve, 180));
      }

      const productos = Array.from(productsById.values());
      const result = await saveCatalogChunk(productos);

      refreshAssistantHealth();
      clearActivity();
      notify(`Catalogo guardado: ${result.payload.cantidad} productos.`);
    } catch (error) {
      clearActivity();
      notify(`No pude actualizar catalogo: ${error.message}`);
    } finally {
      clearActivity();
      if (button) button.disabled = false;
    }
  }

  async function saveCatalogChunk(productos) {
    const result = await chrome.runtime.sendMessage({ type: "BV_SAVE_PEPINO_CATALOG", productos });
    if (!result?.ok) throw new Error(result?.payload?.error || result?.error || "No se pudo guardar catalogo.");
    return result;
  }

  function searchCurrentItem() {
    const item = currentItem();
    if (!item) return notify("No hay producto pendiente.");

    const input = findSearchInput();
    if (!input) return notify("No encontre la barra de busqueda.");

    input.focus();
    const queryInput = document.querySelector("#bv-pepino-query");
    const query =
      runtime.searchMode === "sku"
        ? searchSkuForItem(item) || searchNameForItem(item)
        : runtime.searchMode === "name"
          ? searchNameForItem(item) || searchSkuForItem(item)
          : (queryInput?.value || searchTextForItem(item)).trim();
    if (!query) return notify("No encontre una busqueda util para este producto.");
    if (queryInput) queryInput.value = query;
    input.value = query;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));

    const form = input.closest("form");
    if (form) {
      form.submit();
    } else {
      const button = document.querySelector(".oe_search_button, button[type='submit']");
      if (button) button.click();
    }
  }

  function searchCurrentItemBy(mode) {
    setSearchMode(mode);
    const item = currentItem();
    if (!item) return notify(`Modo ${mode === "sku" ? "SKU" : "nombre"} activado. No hay producto pendiente.`);
    const query = mode === "sku" ? searchSkuForItem(item) : searchNameForItem(item);
    if (!query) return notify(mode === "sku" ? "Modo SKU activado, pero no encontre codigo para este producto." : "Modo nombre activado, pero no encontre nombre para buscar.");
    const queryInput = document.querySelector("#bv-pepino-query");
    if (queryInput) queryInput.value = query;
    searchCurrentItem();
    notify(`Buscando por ${mode === "sku" ? "SKU" : "nombre"}: ${query}`);
  }

  function openSuggestedProduct() {
    const item = currentItem();
    if (!item) return notify("No hay producto pendiente.");

    if (!item.match?.url) {
      return notify("Este producto no tiene sugerencia directa. Usar Buscar producto.");
    }

    location.href = item.match.url;
  }

  function isProductDetailPage() {
    const path = location.pathname.replace(/\/+$/, "");
    const isShopHomeOrSearch = path === "/shop";
    const isShopPager = path.startsWith("/shop/page/");
    const isCategory = path.startsWith("/shop/category");
    const isCart = path === "/shop/cart";
    const isCheckout = path === "/shop/checkout";
    const isPayment = path === "/shop/payment";
    const isProductUrl = /^\/shop\/[^/]+-\d+$/.test(path);
    if (isProductUrl) return true;

    const hasProductGrid =
      document.querySelectorAll(".o_wsale_product_grid_wrapper, .oe_product_cart").length > 1 ||
      Boolean(document.querySelector(".o_wsale_products_grid_table_wrapper"));

    return path.startsWith("/shop/") && !isShopHomeOrSearch && !isShopPager && !isCategory && !isCart && !isCheckout && !isPayment && !hasProductGrid;
  }

  function productCards() {
    let nodes = Array.from(document.querySelectorAll(".o_wsale_product_grid_wrapper"));
    if (!nodes.length) nodes = Array.from(document.querySelectorAll(".oe_product_cart"));

    const seen = new Set();
    return nodes
      .map((node) => {
        const wrapper = node.closest(".o_wsale_product_grid_wrapper") || node;
        const dataNode = wrapper.querySelector(".o_wsale_product_btn[data-product_id], [data-product_id]");
        const nameLink = wrapper.querySelector('a[itemprop="name"], .o_wsale_products_item_title a, a[href*="/shop/"]');
        const qtyInput = wrapper.querySelector("input.js_quantity, input.quantity, input[type='number']");
        const addButton = Array.from(wrapper.querySelectorAll(".json-add2cart, a.btn, button.btn, button, a")).find((candidate) => {
          const text = normalizeText(candidate.textContent);
          return text.includes("agregar") || text.includes("anadir") || text.includes("aÃ±adir");
        });
        return {
          wrapper,
          dataNode,
          sku: attr(dataNode, "data-product_sku") || attr(dataNode, "data-product-sku") || "",
          productId: attr(dataNode, "data-product_id") || attr(dataNode, "data-product-id") || "",
          name: attr(dataNode, "data-product_name") || attr(dataNode, "data-product-name") || nameLink?.textContent?.trim() || "",
          url: nameLink?.href || "",
          qtyInput,
          addButton,
        };
      })
      .filter((card) => card.dataNode || card.name || card.qtyInput || card.addButton)
      .filter((card) => {
        const key = card.productId || card.sku || card.url || card.name;
        if (!key || seen.has(key)) return false;
        seen.add(key);
        return true;
      });
  }

  function attr(node, name) {
    return node?.getAttribute?.(name) || "";
  }

  function matchingSingleResultCard() {
    if (isProductDetailPage()) return null;
    const cards = productCards();
    if (cards.length !== 1) return null;

    const item = currentItem();
    const expectedSku = normalizeText(item?.match?.sku || document.querySelector("#bv-pepino-query")?.value || "");
    const cardSku = normalizeText(cards[0].sku || "");
    if (expectedSku && cardSku && expectedSku === cardSku) return cards[0];

    if (!expectedSku && state.pedido.length) return null;
    return null;
  }

  function canUseCurrentPageForCartActions() {
    if (matchingSingleResultCard()) return true;
    if (!isProductDetailPage()) return false;
    const text = visiblePageText();
    if (text.includes("no esta autorizado") || text.includes("estos registros estan restringidos") || text.includes("403") || text.includes("prohibido")) {
      return false;
    }
    return Boolean(findQuantityInput() && findAddButton());
  }

  function requireProductDetail(actionName) {
    if (canUseCurrentPageForCartActions()) return true;
    const cards = productCards();
    const expectedSku = currentItem()?.match?.sku || document.querySelector("#bv-pepino-query")?.value || "";
    const foundSku = cards.map((card) => card.sku).filter(Boolean).join(", ");
    notify(`${actionName}: abrir ficha exacta o unico SKU. Esperado: ${expectedSku || "-"}; encontrados: ${foundSku || cards.length}.`);
    return false;
  }

  function findQuantityInput() {
    const singleCard = matchingSingleResultCard();
    if (singleCard?.qtyInput) return singleCard.qtyInput;
    if (!isProductDetailPage()) return null;

    const selectors = [
      "input.js_quantity",
      "input.quantity",
      "input[name='add_qty']",
      "input[type='number']",
    ];

    const pickCandidate = (root) => {
      if (!root?.querySelectorAll) return null;
      const candidates = selectors
        .flatMap((selector) => Array.from(root.querySelectorAll(selector)))
        .filter((node, index, list) => list.indexOf(node) === index)
        .filter((node) => node instanceof HTMLInputElement && node.type !== "hidden" && !node.disabled);

      return candidates.find((node) => isVisibleNode(node)) || candidates[0] || null;
    };

    const addButton = findAddButton();
    const roots = [
      addButton?.closest("form"),
      addButton?.closest("#product_details"),
      addButton?.closest(".css_quantity"),
      addButton?.closest(".js_main_product"),
      document.querySelector("#product_details"),
      document,
    ];

    for (const root of roots) {
      const found = pickCandidate(root);
      if (found) return found;
    }
    return null;
  }

  function findQuantityButton(input, direction) {
    const wanted = direction > 0 ? ["+", "mas", "sumar", "increase"] : ["-", "menos", "restar", "decrease"];
    const container =
      input?.closest(".css_quantity") ||
      input?.closest(".input-group") ||
      input?.closest("#product_details") ||
      input?.parentElement;
    const candidates = Array.from((container || document).querySelectorAll("button, a")).filter(isVisibleNode);
    return candidates.find((node) => {
      const text = normalizeText(node.textContent || node.getAttribute("aria-label") || node.title || "");
      const html = normalizeText(node.innerHTML || "");
      return wanted.some((word) => text.includes(word) || html.includes(word));
    });
  }

  async function setProviderQuantity(input, expectedValue) {
    const expected = String(expectedValue).replace(",", ".").trim();
    const setter = Object.getOwnPropertyDescriptor(window.HTMLInputElement.prototype, "value")?.set;

    input.focus();
    if (setter) setter.call(input, expected);
    else input.value = expected;
    input.setAttribute("value", expected);

    // Odoo necesita estos eventos para registrar cantidades distintas de 1.
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
    input.blur();
    input.dispatchEvent(new Event("blur", { bubbles: true }));

    await delay(400);
    const currentInput = findQuantityInput() || input;
    return inputValueMatches(currentInput, expected);
  }

  function findAddButton() {
    const singleCard = matchingSingleResultCard();
    if (singleCard?.addButton) return singleCard.addButton;
    if (!isProductDetailPage()) return null;
    const selectors = [
      "#add_to_cart",
      ".a-submit",
      ".js_add_cart_json",
      ".json-add2cart",
      "button[type='submit']",
      "a.btn",
      "button.btn",
    ];

    for (const selector of selectors) {
      const candidates = Array.from(document.querySelectorAll(selector));
      const found = candidates.find((node) => {
        const text = normalizeText(node.textContent);
        return text.includes("agregar") || text.includes("anadir") || text.includes("aÃ±adir");
      });
      if (found) return found;
    }
    return null;
  }

  function visiblePageText() {
    const productArea =
      document.querySelector("#product_details") ||
      document.querySelector("#wrapwrap") ||
      document.querySelector("main") ||
      document.body;
    return normalizeText(productArea.innerText || productArea.textContent || "");
  }

  function unavailableReason() {
    if (!canUseCurrentPageForCartActions()) return "";
    const text = visiblePageText();
    if (text.includes("agotado")) return "producto agotado en Pepino";
    if (text.includes("reciba una notificacion") || text.includes("guardar para mas tarde")) {
      return "producto sin stock en Pepino";
    }
    return "";
  }

  function markItemPendingWithReason(item, motivo, action = "pendiente") {
    if (!item) return;
    item.estado = "pendiente";
    item.motivo_pendiente = motivo;
    item.url_revision = location.href;
    addLogEntry({
      accion: action,
      producto_pedido: item.producto,
      cantidad: item.cantidad,
      motivo,
      pagina: location.href,
      titulo_pagina: document.title,
    });
    saveState();
  }

  function isVisibleNode(node) {
    if (!node || !(node instanceof Element)) return false;
    if (node.closest("#bv-pepino-panel")) return false;
    const style = window.getComputedStyle(node);
    return (
      style.display !== "none" &&
      style.visibility !== "hidden" &&
      style.opacity !== "0" &&
      Boolean(node.offsetWidth || node.offsetHeight || node.getClientRects().length)
    );
  }

  function numberFromText(text) {
    const match = String(text || "").match(/\b([0-9]{1,4})\b/);
    return match ? Number(match[1]) : null;
  }

  function readCartCount() {
    const selectors = [
      ".my_cart_quantity",
      ".o_wsale_my_cart .badge",
      ".o_wsale_my_cart .my_cart_quantity",
      "a[href*='/shop/cart'] .badge",
      "a[href*='/shop/cart'] .my_cart_quantity",
      ".o_wsale_my_cart",
      "a[href*='/shop/cart']",
    ];

    for (const selector of selectors) {
      const nodes = Array.from(document.querySelectorAll(selector)).filter(isVisibleNode);
      for (const node of nodes) {
        const value = numberFromText(node.textContent);
        if (Number.isFinite(value)) return value;
      }
    }
    return null;
  }

  function cartSuccessSignature() {
    const selectors = [
      ".toast",
      ".toast-body",
      ".o_notification",
      ".o_notification_content",
      ".alert",
      ".modal",
      ".popover",
      ".dropdown-menu",
      ".js_cart_lines",
    ];
    const patterns = [
      "articulos agregados a su carrito",
      "articulo agregado a su carrito",
      "agregados a su carrito",
      "agregado a su carrito",
      "ya agrego",
      "se agrego",
      "en su carrito",
    ];

    for (const selector of selectors) {
      const nodes = Array.from(document.querySelectorAll(selector)).filter(isVisibleNode);
      for (const node of nodes) {
        const text = normalizeText(node.textContent);
        if (patterns.some((pattern) => text.includes(pattern))) return text.slice(0, 400);
      }
    }
    return "";
  }

  function buttonDisabled(button) {
    if (!button) return true;
    return (
      button.disabled ||
      button.getAttribute("aria-disabled") === "true" ||
      button.classList.contains("disabled") ||
      button.classList.contains("o_we_disabled")
    );
  }

  async function waitForButtonReady(buttonOrResolver, timeoutMs = 3000) {
    const started = Date.now();
    while (Date.now() - started < timeoutMs) {
      const button = typeof buttonOrResolver === "function" ? buttonOrResolver() : buttonOrResolver;
      if (button && isVisibleNode(button) && !buttonDisabled(button)) return button;
      await delay(150);
    }
    const button = typeof buttonOrResolver === "function" ? buttonOrResolver() : buttonOrResolver;
    return button && isVisibleNode(button) && !buttonDisabled(button) ? button : null;
  }

  function clickLikeHuman(node) {
    if (!node) return false;
    node.scrollIntoView({ block: "center", inline: "center" });
    node.focus();
    for (const type of ["pointerdown", "mousedown", "pointerup", "mouseup"]) {
      node.dispatchEvent(
        new MouseEvent(type, {
          bubbles: true,
          cancelable: true,
          view: window,
          buttons: type.includes("down") ? 1 : 0,
        })
      );
    }
    return true;
  }

  async function waitForCartConfirmation(beforeCount, beforeSignature, timeoutMs = 20000) {
    const started = Date.now();
    while (Date.now() - started < timeoutMs) {
      await delay(300);
      const unavailable = unavailableReason();
      if (unavailable) {
        return { ok: false, afterCount: readCartCount(), reason: unavailable, unavailable: true };
      }
      const afterCount = readCartCount();
      if (Number.isFinite(beforeCount) && Number.isFinite(afterCount) && afterCount > beforeCount) {
        return { ok: true, afterCount, reason: `carrito ${beforeCount} -> ${afterCount}` };
      }

      const signature = cartSuccessSignature();
      if (signature && signature !== beforeSignature) {
        return {
          ok: true,
          afterCount,
          reason: Number.isFinite(afterCount) ? `aviso de Pepino, carrito ${afterCount}` : "aviso de Pepino",
        };
      }
    }

    const afterCount = readCartCount();
    const reason =
      Number.isFinite(beforeCount) && Number.isFinite(afterCount)
        ? `no vi subir el carrito (${beforeCount} -> ${afterCount})`
        : "no detecte aviso ni numerito del carrito";
    return { ok: false, afterCount, reason };
  }

  function pageProductFromDom(item) {
    const singleCard = matchingSingleResultCard();
    if (singleCard) {
      return {
        proveedor: "PEPINO",
        codigo_buena_vida: item.codigo || item.match?.codigo_buena_vida || "",
        producto_buena_vida: item.producto,
        sku_proveedor: singleCard.sku || item.match?.sku || "",
        product_id_proveedor: singleCard.productId || item.match?.product_id || "",
        producto_proveedor: singleCard.name || item.match?.nombre || "",
      url_proveedor: cleanProviderUrl(singleCard.url || location.href),
        precio_referencia: item.match?.precio || "",
        busqueda_usable: document.querySelector("#bv-pepino-query")?.value || searchTextForItem(item),
        package_size: packageSizeForStorage(singleCard.name || item.match?.nombre || ""),
      };
    }

    const dataNode =
      document.querySelector("[data-product_id]") ||
      document.querySelector("[data-product-id]") ||
      document.querySelector("[data-product_sku]") ||
      document.querySelector("[data-product-sku]");
    const hiddenProduct = document.querySelector("input[name='product_id'], input[name='product_template_id']");
    const skuFromPage = document.body.textContent?.match(/\[([A-Z0-9_-]{4,})\]/)?.[1] || "";
    const title =
      document.querySelector("h1[itemprop='name']")?.textContent?.trim() ||
      document.querySelector("h1")?.textContent?.trim() ||
      document.title.replace(/\s*\|.*$/, "").trim();
    const priceText =
      document.querySelector("[itemprop='price']")?.textContent?.trim() ||
      document.querySelector(".oe_price")?.textContent?.trim() ||
      "";

    return {
      proveedor: "PEPINO",
      codigo_buena_vida: item.codigo || item.match?.codigo_buena_vida || "",
      producto_buena_vida: item.producto,
      sku_proveedor:
        dataNode?.dataset.product_sku ||
        dataNode?.dataset.productSku ||
        item.match?.sku ||
        skuFromPage ||
        "",
      product_id_proveedor:
        dataNode?.dataset.product_id ||
        dataNode?.dataset.productId ||
        hiddenProduct?.value ||
        item.match?.product_id ||
        "",
      producto_proveedor: title || item.match?.nombre || "",
      url_proveedor: cleanProviderUrl(location.href),
      precio_referencia: priceText || item.match?.precio || "",
      busqueda_usable: document.querySelector("#bv-pepino-query")?.value || searchTextForItem(item),
      package_size: packageSizeForStorage(title || item.match?.nombre || ""),
    };
  }

  async function saveConfirmedEquivalence(item, equivalencia) {
    const result = await chrome.runtime.sendMessage({ type: "BV_SAVE_EQUIVALENCE", equivalencia });
    if (!result?.ok) {
      throw new Error(result?.payload?.error || result?.error || "No se pudo guardar.");
    }

    item.match = {
      estado: "confirmado",
      confianza: 1,
      requiere_revision: false,
      busqueda_usable: equivalencia.busqueda_usable,
      product_id: equivalencia.product_id_proveedor,
      sku: equivalencia.sku_proveedor,
      nombre: equivalencia.producto_proveedor,
      url: equivalencia.url_proveedor,
      precio: equivalencia.precio_referencia,
      package_size: equivalencia.package_size || null,
      codigo_buena_vida: equivalencia.codigo_buena_vida,
      producto_buena_vida: equivalencia.producto_buena_vida,
      origen: "confirmado_por_usuario",
    };
    state.equivalencias[item.producto] = {
      busqueda: equivalencia.busqueda_usable,
      url: equivalencia.url_proveedor,
      titulo: equivalencia.producto_proveedor,
    };
    item.busqueda = equivalencia.busqueda_usable;
    item.estado = "equivalencia_confirmada";
    delete item.motivo_pendiente;
    refreshAssistantHealth();
    return result.payload?.equivalencia || equivalencia;
  }

  async function confirmEquivalence() {
    const item = currentItem();
    if (!item) return notify("No hay producto pendiente.");
    if (!requireProductDetail("Confirmar equivalencia")) return;

    try {
      const equivalencia = pageProductFromDom(item);
      await saveConfirmedEquivalence(item, equivalencia);
      saveState();
      notify("Equivalencia confirmada y aprendida.");
    } catch (error) {
      notify(`No pude confirmar equivalencia: ${error.message}`);
    }
  }

  function quantityNumber(raw) {
    const match = String(raw || "").match(/([0-9]+(?:[,.][0-9]+)?)/);
    if (!match) return "";
    return match[1].replace(",", ".");
  }

  function requestedQuantity(raw) {
    return sharedRequestedQuantity(raw);
  }

  function normalizeUnit(unit) {
    return sharedNormalizeUnit(unit);
  }

  function toBaseAmount(value, unit) {
    return sharedToBaseAmount(value, unit);
  }

  function currentProductTitle() {
    const singleCard = matchingSingleResultCard();
    if (singleCard?.name) return singleCard.name;
    return (
      document.querySelector("h1[itemprop='name']")?.textContent?.trim() ||
      document.querySelector("h1")?.textContent?.trim() ||
      document.title.replace(/\s*\|.*$/, "").trim()
    );
  }

  function packageSizeFromTitle(title) {
    return sharedPackageSizeFromTitle(title);
  }

  function packageSizeForStorage(title) {
    const packageSize = packageSizeFromTitle(title);
    if (!packageSize) return null;
    return {
      value: packageSize.value,
      family: packageSize.family,
      multiplier: packageSize.multiplier,
      title: packageSize.title,
    };
  }

  function quantityDecisionKey(item, requested, packageSize) {
    const sku = item?.match?.sku || item?.match?.product_id || item?.match?.nombre || currentProductTitle();
    return [
      normalizeText(item?.producto || ""),
      normalizeText(sku),
      normalizeText(requested?.text || ""),
      packageSize?.family || "",
      String(packageSize?.value || ""),
      String(packageSize?.multiplier || ""),
    ].join("|");
  }

  function learnedQuantityDecision(item, requested, packageSize) {
    return state.quantityDecisions[quantityDecisionKey(item, requested, packageSize)] || null;
  }

  function rememberQuantityDecision(item, prepared) {
    if (!prepared?.decisionKey) return;
    state.quantityDecisions[prepared.decisionKey] = {
      value: prepared.value,
      producto: item?.producto || "",
      cantidad_pedido: item?.cantidad || "",
      producto_proveedor: currentProductTitle(),
      decision: prepared.message,
      fecha: new Date().toISOString(),
    };
    addLogEntry({
      accion: "aprende_cantidad",
      producto_pedido: item?.producto || "",
      cantidad: item?.cantidad || "",
      cantidad_cargada: prepared.value,
      motivo: "Tati acepto conversion de cantidad",
      pagina: location.href,
      titulo_pagina: document.title,
    });
  }

  async function askQuantityDecision(item, prepared) {
    if (!prepared?.requiresConfirmation) return true;
    const ok = await confirmPanel(
      "Revisar cantidad",
      `${item.producto}\n\n` +
        `El pedido de Buena Vida es ${item.cantidad}.\n` +
        `Pepino vende: ${prepared.packageTitle || currentProductTitle()}.\n\n` +
        `El asistente propone cargar ${prepared.value} unidad(es).\n` +
        `Eso puede comprar un poco de mas o de menos segun la presentacion.\n\n` +
        "Aceptar = cargar y aprender esta decision.\n" +
        "Cancelar = frenar aca para hacerlo a mano.",
      "Aceptar y aprender",
      "Revisar a mano"
    );
    if (ok) {
      rememberQuantityDecision(item, prepared);
      prepared.requiresConfirmation = false;
      prepared.learnedNow = true;
    }
    return ok;
  }

  function quantityForProviderInput(item) {
    const title = currentProductTitle();
    const requested = requestedQuantity(item.cantidad);
    const packageSize = packageSizeFromTitle(title);
    const learned = requested && packageSize ? learnedQuantityDecision(item, requested, packageSize) : null;
    const computed = sharedQuantityForProviderInput({
      requestedText: item.cantidad,
      currentTitle: title,
      learnedValue: learned?.value || null,
    });
    if (!computed.ok) return computed;
    return {
      ...computed,
      decisionKey: requested && packageSize ? quantityDecisionKey(item, requested, packageSize) : "",
    };
  }

  function inputValueMatches(input, expected) {
    const actual = String(input?.value || "").replace(",", ".").trim();
    return actual === String(expected).replace(",", ".").trim();
  }

  function addLogEntry(entry) {
    state.log.push({ fecha: new Date().toISOString(), ...entry });
    if (state.log.length > 80) {
      state.log = state.log.slice(state.log.length - 80);
    }
  }

  function renderOperationLog() {
    const box = document.querySelector("#bv-pepino-log");
    if (!box) return;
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

  async function prepareQuantity() {
    const item = currentItem();
    if (!item) {
      notify("No hay producto pendiente.");
      return false;
    }
    if (!requireProductDetail("Preparar cantidad")) return false;
    const unavailable = unavailableReason();
    if (unavailable) {
      notify(`${unavailable}. Lo dejo pendiente.`);
      return false;
    }

    const input = findQuantityInput();
    if (!input) {
      notify("No encontre cantidad. Puede estar agotado.");
      return false;
    }

    const prepared = quantityForProviderInput(item);
    if (!prepared.ok) {
      notify(prepared.message);
      return null;
    }

    const quantityReady = await setProviderQuantity(input, prepared.value);
    if (!quantityReady) {
      notify("La pagina cambio la cantidad despues de prepararla. Revisar manualmente.");
      return null;
    }
    notify(prepared.message);
    return prepared;
  }

  async function performSharedCartAdd(item, isAuto = false, hooks = {}) {
    let button = await waitForButtonReady(() => findAddButton(), 4000);
    if (!button) {
      return { ok: false, reason: "No encontre el boton Agregar al carrito" };
    }

    const prepared = await prepareQuantity();
    if (!prepared) {
      return { ok: false, reason: "No se pudo preparar cantidad" };
    }

    if (prepared.requiresConfirmation && !(await askQuantityDecision(item, prepared))) {
      return { ok: false, paused: true, prepared, reason: "Tati eligio revisar cantidad a mano" };
    }

    const currentInput = findQuantityInput();
    if (!inputValueMatches(currentInput, prepared.value)) {
      return {
        ok: false,
        prepared,
        reason: "La cantidad no quedo preparada como esperaba. Revisar manualmente.",
      };
    }

    button = await waitForButtonReady(() => findAddButton(), 6000);
    if (!button) {
      return { ok: false, prepared, reason: "Pepino no dejo listo el boton Agregar despues de cambiar cantidad" };
    }

    if (!inputValueMatches(findQuantityInput(), prepared.value)) {
      return {
        ok: false,
        prepared,
        reason: "Pepino cambio la cantidad antes del click. Revisar manualmente.",
      };
    }

    const beforeCount = readCartCount();
    const beforeSignature = cartSuccessSignature();
    notify(
      isAuto
        ? `Autocarga: agregando ${item.producto} y esperando Pepino`
        : `Agregando y esperando confirmacion: ${item.producto}`
    );

    if (typeof hooks.beforeClick === "function") {
      await hooks.beforeClick({ button, prepared, beforeCount, beforeSignature });
    }

    clickLikeHuman(button);
    button.click();

    const confirmation = await waitForCartConfirmation(beforeCount, beforeSignature);
    return {
      ok: confirmation.ok,
      confirmation,
      prepared,
      reason: confirmation.reason,
      unavailable: confirmation.unavailable,
    };
  }

  async function addToCart() {
    const item = currentItem();
    if (!item) return notify("No hay producto pendiente.");
    if (!requireProductDetail("Agregar carrito")) return;
    const unavailable = unavailableReason();
    if (unavailable) {
      markItemPendingWithReason(item, unavailable, "producto_sin_stock");
      notify(`${unavailable}. Queda pendiente.`);
      return;
    }

    const result = await performSharedCartAdd(item, false);

    if (!result.ok) {
      if (result.unavailable) {
        markItemPendingWithReason(item, result.reason, "producto_sin_stock");
        notify(`${result.reason}. Queda pendiente.`);
        return;
      }
      item.estado = "pendiente";
      item.motivo_pendiente = result.paused ? result.reason : `no pude confirmar carga: ${result.reason}`;
      addLogEntry({
        accion: result.paused ? "carga_pausada" : "agregar_no_confirmado",
        producto_pedido: item.producto,
        cantidad: item.cantidad,
        cantidad_cargada: result.prepared?.value || "",
        motivo: result.reason,
        pagina: location.href,
        titulo_pagina: document.title,
      });
      saveState();
      notify(result.paused ? "Frene aca para revisar la cantidad a mano." : `No avance: ${result.reason}. Revisar carrito antes de seguir.`);
      return;
    }

    addLogEntry({
      accion: "agregar_al_carrito",
      producto_pedido: item.producto,
      cantidad: item.cantidad,
      cantidad_cargada: result.prepared.value,
      motivo: result.confirmation.reason,
      pagina: location.href,
      titulo_pagina: document.title,
    });
    item.estado = "cargado";
    item.url_cargada = location.href;
    delete item.motivo_pendiente;
    saveState();
    notify(`Carga confirmada: ${item.producto}`);
  }

  function isConfirmedMatch(item) {
    if (!item?.match?.url) return false;
    return (
      item.match.estado === "confirmado" ||
      item.match.origen === "confirmado_por_usuario" ||
      Number(item.match.confianza || 0) >= 1
    );
  }

  function isProductDetailUrl(rawUrl) {
    if (!rawUrl) return false;
    try {
      const url = new URL(rawUrl, location.origin);
      const path = url.pathname.replace(/\/+$/, "");
      if (url.origin !== location.origin) return false;
      if (path === "/shop" || path === "/shop/cart" || path === "/shop/checkout" || path === "/shop/payment") return false;
      if (path.startsWith("/shop/page/") || path.startsWith("/shop/category")) return false;
      return /^\/shop\/[^/]+-\d+$/.test(path);
    } catch {
      return false;
    }
  }

  function isAutoSafeMatch(item) {
    if (!item?.match?.url || !item?.match?.sku) return false;
    if (!isProductDetailUrl(item.match.url)) return false;
    if (isConfirmedMatch(item)) return true;
    return item.match.estado === "sugerido_alto" && item.match.requiere_revision === false;
  }

  function skuUsageCounts() {
    const counts = new Map();
    for (const item of state.pedido) {
      const sku = normalizeText(item?.match?.sku || "");
      if (!sku) continue;
      counts.set(sku, (counts.get(sku) || 0) + 1);
    }
    return counts;
  }

  function duplicateSkuReason(item, counts = skuUsageCounts()) {
    const sku = normalizeText(item?.match?.sku || "");
    if (sku && (counts.get(sku) || 0) > 1) {
      return `SKU duplicado en el pedido: ${item.match.sku}`;
    }
    return "";
  }

  function autoCandidates() {
    const counts = skuUsageCounts();
    return state.pedido
      .map((item, index) => ({ item, index }))
      .filter(({ item }) => item.estado !== "cargado" && isAutoSafeMatch(item) && !duplicateSkuReason(item, counts));
  }

  function autoBlockedReasons() {
    const counts = skuUsageCounts();
    return state.pedido
      .map((item, index) => {
        if (item.estado === "cargado") return null;
        if (!item?.match?.url) return { index, producto: item.producto, motivo: "sin equivalencia" };
        const duplicate = duplicateSkuReason(item, counts);
        if (duplicate) return { index, producto: item.producto, motivo: duplicate };
        if (!isAutoSafeMatch(item)) return { index, producto: item.producto, motivo: "match requiere revision" };
        return null;
      })
      .filter(Boolean);
  }

  function inferredPendingReason(item, counts = skuUsageCounts()) {
    if (!item) return "producto inexistente";
    if (item.motivo_pendiente) return item.motivo_pendiente;
    if (item.estado === "cargado") return "";
    if (!item.match?.url) return "sin equivalencia confirmada";
    const duplicate = duplicateSkuReason(item, counts);
    if (duplicate) return duplicate;
    if (!isAutoSafeMatch(item)) return "equivalencia sugerida: falta confirmar";
    return "pendiente de cargar o revisar en carrito";
  }

  async function startAutoLoadConfirmed() {
    const candidates = autoCandidates();
    const blocked = autoBlockedReasons();
    if (!candidates.length) {
      notify("No hay productos confirmados pendientes para autocargar.");
      return;
    }

    const ok = await confirmPanel(
      "Iniciar autocarga",
      `Voy a cargar ${candidates.length} producto(s) seguros.\n` +
        `Dejo para revisar ${blocked.length} producto(s).\n\n` +
        "Seguro = confirmado o sugerido alto, sin SKU duplicado. Si una cantidad no convierte exacta, queda pendiente.",
      "Empezar",
      "Cancelar"
    );
    if (!ok) return;

    saveAuto({
      active: true,
      queue: candidates.map(({ index }) => index),
      position: 0,
      added: [],
      skipped: [],
      startedAt: new Date().toISOString(),
    });
    processAutoLoad();
  }

  function stopAutoLoad() {
    const auto = loadAuto();
    clearAuto();
    clearActivity();
    notify(auto?.active ? "Autocarga detenida." : "No habia autocarga activa.");
    updateRiskyActionButtons();
  }

  function traceAuto(auto, phase, item, details = "") {
    const message = details ? `${phase}: ${details}` : phase;
    auto.phase = phase;
    auto.phaseAt = new Date().toISOString();
    saveAuto(auto);
    setActivity("Autocarga", auto.position + 1, auto.queue?.length || 1, `Autocarga ${auto.position + 1}/${auto.queue?.length || 0}: ${message}`);
    notify(`Autocarga ${auto.position + 1}/${auto.queue?.length || 0}: ${message}`);
    addLogEntry({
      accion: "autocarga_paso",
      producto_pedido: item?.producto || "",
      motivo: message,
      pagina: location.href,
    });
    saveState();
  }

  function sameProductUrl(a, b) {
    if (!a || !b) return false;
    const left = new URL(a, location.origin);
    const right = new URL(b, location.origin);
    if (left.origin !== right.origin) return false;

    const leftPath = left.pathname.replace(/\/+$/, "");
    const rightPath = right.pathname.replace(/\/+$/, "");
    if (leftPath === rightPath) return true;

    const leftId = leftPath.match(/-(\d+)$/)?.[1] || "";
    const rightId = rightPath.match(/-(\d+)$/)?.[1] || "";
    if (leftId && rightId && leftId === rightId) return true;

    return false;
  }

  function cleanProviderUrl(rawUrl) {
    if (!rawUrl) return "";
    try {
      const url = new URL(rawUrl, location.origin);
      return `${url.origin}${url.pathname}`;
    } catch {
      return String(rawUrl || "").split("?")[0].split("#")[0];
    }
  }

  function delay(ms) {
    return new Promise((resolve) => setTimeout(resolve, ms));
  }

  async function processAutoLoad() {
    if (runtime.autoBusy) return;
    runtime.autoBusy = true;
    try {
      await processAutoLoadStep();
    } finally {
      runtime.autoBusy = false;
    }
  }

  async function processAutoLoadStep() {
    const auto = loadAuto();
    if (!auto?.active) return;

    const queue = Array.isArray(auto.queue) ? auto.queue : [];
    if (auto.position >= queue.length) {
      const added = auto.added?.length || 0;
      const skipped = auto.skipped?.length || 0;
      saveAuto(null);
      clearActivity();
      notify(`Autocarga terminada. Cargados: ${added}. No mapeados aun: ${skipped}.`);
      updateRiskyActionButtons();
      return;
    }

    const index = queue[auto.position];
    const item = state.pedido[index];
    const inflight = auto.inflight;

    if (inflight?.index === index) {
      const afterCount = readCartCount();
      const signature = cartSuccessSignature();
      const countMoved =
        Number.isFinite(inflight.beforeCount) && Number.isFinite(afterCount) && afterCount > inflight.beforeCount;
      const signatureMoved = Boolean(signature && signature !== inflight.beforeSignature);

      if (countMoved || signatureMoved) {
        addLogEntry({
          accion: "autocarga_confirmada",
          producto_pedido: item?.producto || inflight.producto || "",
          cantidad: item?.cantidad || "",
          cantidad_cargada: inflight.preparedValue || "",
          motivo: countMoved
            ? `carrito ${inflight.beforeCount} -> ${afterCount}`
            : Number.isFinite(afterCount)
              ? `aviso de Pepino, carrito ${afterCount}`
              : "aviso de Pepino",
          pagina: location.href,
          titulo_pagina: document.title,
        });
        if (item) {
          item.estado = "cargado";
          item.url_cargada = location.href;
          delete item.motivo_pendiente;
        }
        delete auto.inflight;
        auto.added = [...(auto.added || []), { index, producto: item?.producto || inflight.producto || "", cantidad: inflight.preparedValue || "" }];
        auto.position += 1;
        saveAuto(auto);
        saveState();
        notify(`Autocarga confirmada: ${item?.producto || inflight.producto || ""}`);
        await delay(300);
        window.setTimeout(processAutoLoad, 0);
        return;
      }

      const unavailable = unavailableReason();
      if (unavailable) {
        if (item) {
          item.estado = "pendiente";
          item.motivo_pendiente = unavailable;
          item.url_revision = location.href;
        }
        addLogEntry({
          accion: "autocarga_sin_stock",
          producto_pedido: item?.producto || inflight.producto || "",
          cantidad: item?.cantidad || "",
          cantidad_cargada: inflight.preparedValue || "",
          motivo: unavailable,
          pagina: location.href,
          titulo_pagina: document.title,
        });
        delete auto.inflight;
        auto.skipped = [...(auto.skipped || []), { index, producto: item?.producto || inflight.producto || "", motivo: unavailable }];
        auto.position += 1;
        saveAuto(auto);
        saveState();
        notify(`Sin stock: ${item?.producto || inflight.producto || ""}. Sigo con el proximo.`);
        await delay(300);
        window.setTimeout(processAutoLoad, 0);
        return;
      }

      const clickedAt = Date.parse(inflight.clickedAt || "") || Date.now();
      if (Date.now() - clickedAt < 15000) {
        return;
      }

      if (item) {
        item.estado = "pendiente";
        item.motivo_pendiente = "Pepino no confirmo la carga despues del click";
      }
      addLogEntry({
        accion: "autocarga_fallida",
        producto_pedido: item?.producto || inflight.producto || "",
        cantidad: item?.cantidad || "",
        cantidad_cargada: inflight.preparedValue || "",
        motivo: "Pepino no confirmo la carga despues del click",
        pagina: location.href,
        titulo_pagina: document.title,
      });
      delete auto.inflight;
      saveAuto(null);
      saveState();
      notify("Autocarga frenada por falta de confirmacion despues del click. Revisar manualmente.");
      updateRiskyActionButtons();
      return;
    }

    const duplicateReason = duplicateSkuReason(item);
    if (!item || item.estado === "cargado" || !isAutoSafeMatch(item) || duplicateReason) {
      const motivo = duplicateReason || "sin equivalencia segura";
      if (item) {
        item.estado = "pendiente";
        item.motivo_pendiente = motivo;
      }
      auto.skipped = [
        ...(auto.skipped || []),
        {
          index,
          producto: item?.producto || "",
          motivo,
        },
      ];
      auto.position += 1;
      saveAuto(auto);
      saveState();
      window.setTimeout(processAutoLoad, 0);
      return;
    }

    state.indice = index;
    saveState();

    const targetUrl = item.match.url;
    if (!isProductDetailUrl(targetUrl)) {
      const motivo = "url confirmada invalida para autocarga";
      item.estado = "pendiente";
      item.motivo_pendiente = motivo;
      item.url_revision = targetUrl || location.href;
      auto.skipped = [...(auto.skipped || []), { index, producto: item.producto, motivo }];
      auto.position += 1;
      saveAuto(auto);
      saveState();
      notify(`Salteado: ${item.producto}. ${motivo}.`);
      window.setTimeout(processAutoLoad, 0);
      return;
    }
    const alreadyOnTarget = sameProductUrl(location.href, targetUrl);
    if (alreadyOnTarget && !canUseCurrentPageForCartActions()) {
      const motivo = "ficha sin controles de carga o sin permiso";
      item.estado = "pendiente";
      item.motivo_pendiente = motivo;
      item.url_revision = location.href;
      auto.skipped = [...(auto.skipped || []), { index, producto: item.producto, motivo }];
      auto.position += 1;
      saveAuto(auto);
      saveState();
      notify(`Salteado: ${item.producto}. ${motivo}.`);
      window.setTimeout(processAutoLoad, 0);
      return;
    }
    if (!canUseCurrentPageForCartActions() || !alreadyOnTarget) {
      traceAuto(auto, "abriendo ficha", item, item.producto);
      location.href = targetUrl;
      return;
    }

    traceAuto(auto, "ficha lista", item, currentProductTitle());

    const unavailable = unavailableReason();
    if (unavailable) {
      auto.skipped = [
        ...(auto.skipped || []),
        {
          index,
          producto: item.producto,
          motivo: unavailable,
        },
      ];
      item.estado = "pendiente";
      item.motivo_pendiente = unavailable;
      item.url_revision = location.href;
      addLogEntry({
        accion: "autocarga_sin_stock",
        producto_pedido: item.producto,
        cantidad: item.cantidad,
        motivo: unavailable,
        pagina: location.href,
        titulo_pagina: document.title,
      });
      auto.position += 1;
      saveAuto(auto);
      saveState();
      notify(`Sin stock: ${item.producto}. Sigo con el proximo.`);
      await delay(300);
      window.setTimeout(processAutoLoad, 0);
      return;
    }

    traceAuto(auto, "intentando carga", item, "logica compartida");
    const result = await performSharedCartAdd(item, true, {
      beforeClick: async ({ prepared, beforeCount, beforeSignature }) => {
        auto.inflight = {
          index,
          producto: item.producto,
          preparedValue: prepared.value,
          beforeCount,
          beforeSignature,
          clickedAt: new Date().toISOString(),
          url: location.href,
        };
        saveAuto(auto);
        traceAuto(auto, "click listo", item, `cantidad ${prepared.value}`);
      },
    });
    delete auto.inflight;
    saveAuto(auto);
    traceAuto(auto, "resultado carga", item, result.ok ? result.confirmation?.reason || "confirmado" : result.reason || "fallo");

    if (!result.ok) {
      const motivo = result.reason || "Fallo desconocido en carga compartida";
      item.estado = "pendiente";
      item.motivo_pendiente = motivo;

      if (result.unavailable) {
        item.url_revision = location.href;
        addLogEntry({
          accion: "autocarga_sin_stock",
          producto_pedido: item.producto,
          cantidad: item.cantidad,
          cantidad_cargada: result.prepared?.value || "",
          motivo,
          pagina: location.href,
          titulo_pagina: document.title,
        });
        auto.skipped = [...(auto.skipped || []), { index, producto: item.producto, motivo }];
        auto.position += 1;
        saveAuto(auto);
        saveState();
        notify(`Sin stock: ${item.producto}. Sigo con el proximo.`);
        await delay(300);
        window.setTimeout(processAutoLoad, 0);
        return;
      }

      addLogEntry({
        accion: result.paused ? "autocarga_pausada" : "autocarga_fallida",
        producto_pedido: item.producto,
        cantidad: item.cantidad,
        cantidad_cargada: result.prepared?.value || "",
        motivo,
        pagina: location.href,
        titulo_pagina: document.title,
      });
      saveAuto(null);
      saveState();
      notify(result.paused ? `Autocarga frenada: ${motivo}.` : `Autocarga frenada por error: ${motivo}. Revisar manualmente.`);
      updateRiskyActionButtons();
      return;
    }

    addLogEntry({
      accion: "autocarga_confirmada",
      producto_pedido: item.producto,
      cantidad: item.cantidad,
      cantidad_cargada: result.prepared.value,
      motivo: result.confirmation.reason,
      pagina: location.href,
      titulo_pagina: document.title,
    });
    item.estado = "cargado";
    item.url_cargada = location.href;
    delete item.motivo_pendiente;
    auto.added = [...(auto.added || []), { index, producto: item.producto, cantidad: result.prepared.value }];
    auto.position += 1;
    saveAuto(auto);
    saveState();

    notify(`Autocarga confirmada: ${item.producto}`);
    await delay(500);
    window.setTimeout(processAutoLoad, 0);
  }

  function markPending() {
    const item = currentItem();
    if (!item) return;

    item.estado = "pendiente";
    item.motivo_pendiente = "marcado pendiente manualmente";
    item.url_revision = location.href;
    addLogEntry({
      accion: "marcar_pendiente",
      producto_pedido: item.producto,
      cantidad: item.cantidad,
      pagina: location.href,
      titulo_pagina: document.title,
    });
    saveState();
    notify(`Marcado pendiente: ${item.producto}`);
    if (state.indice < state.pedido.length - 1) {
      nextItem();
    }
  }

  function nextItem() {
    if (state.indice < state.pedido.length - 1) {
      state.indice += 1;
      saveState();
      setSearchDraft();
    } else {
      notify("Llegaste al final del pedido.");
    }
  }

  function previousItem() {
    if (state.indice > 0) {
      state.indice -= 1;
      saveState();
      setSearchDraft();
    }
  }

  function openCart() {
    location.href = "https://distribuidorapepino.com.ar/shop/cart";
  }

  function pendingItems() {
    const counts = skuUsageCounts();
    return state.pedido
      .map((item, index) => ({ item, index, motivo: inferredPendingReason(item, counts) }))
      .filter(({ item }) => !["cargado", "equivalencia_confirmada", "confirmado", "tratado"].includes(String(item.estado || "")));
  }

  function goToPending(index) {
    state.indice = index;
    saveState();
    setSearchDraft();
    notify(`Pendiente seleccionado: ${currentItem()?.producto || ""}`);
  }

  async function acceptSuggestion(index) {
    const item = state.pedido[index];
    if (!item?.match?.nombre || !item.match?.url) {
      notify("Ese pendiente no tiene sugerencia para aceptar.");
      return;
    }

    const ok = await confirmPanel(
      "Confirmar equivalencia",
      `Aceptar y aprender esta equivalencia?\n\n${item.producto}\n=> ${item.match.nombre}\n\nNo carga carrito; solo confirma el match.`,
      "Confirmar",
      "Cancelar"
    );
    if (!ok) return;

    const equivalencia = {
      proveedor: "PEPINO",
      codigo_buena_vida: item.codigo || item.match.codigo_buena_vida || "",
      producto_buena_vida: item.producto,
      sku_proveedor: item.match.sku || "",
      product_id_proveedor: item.match.product_id || "",
      producto_proveedor: item.match.nombre || "",
      url_proveedor: item.match.url || "",
      precio_referencia: item.match.precio || "",
      busqueda_usable: item.match.busqueda_usable || item.match.sku || item.match.nombre || searchTextForItem(item),
      package_size: item.match.package_size || packageSizeForStorage(item.match.nombre || ""),
      origen_confirmacion: "aceptado_desde_lista_pendientes",
    };

    try {
      await saveConfirmedEquivalence(item, equivalencia);
      saveState();
      showPendingSummary();
      notify(`Equivalencia aceptada: ${item.producto}`);
    } catch (error) {
      notify(`No pude aceptar sugerencia: ${error.message}`);
    }
  }

  function rejectSuggestion(index) {
    const item = state.pedido[index];
    if (!item) return;

    item.match = null;
    item.motivo_pendiente = "sugerencia rechazada: elegir otra equivalencia";
    item.estado = "pendiente";
    state.indice = index;
    saveState();
    setSearchDraft();
    showPendingSummary();
    notify(`Sugerencia rechazada: ${item.producto}`);
  }

  function chooseAnotherSuggestion(index) {
    const item = state.pedido[index];
    if (!item) return;
    state.indice = index;
    saveState();
    setSearchDraft();
    const input = document.querySelector("#bv-pepino-query");
    if (input) input.focus();
    searchCurrentItem();
    notify(`Buscando otra opcion para: ${item.producto}`);
  }

  function showPendingSummary() {
    if (!state.pedido.length) {
      notify("Primero trae el pedido desde el asistente.");
      return;
    }

    const summary = document.querySelector("#bv-pepino-pending-list");
    if (!summary) return;

    const pendientes = pendingItems();

    const cargados = state.pedido.filter((item) => item.estado === "cargado").length;
    if (!pendientes.length) {
      summary.dataset.open = "true";
      summary.innerHTML = `<strong>No quedan pendientes.</strong><br><span class="small">Cargados: ${cargados}/${state.pedido.length}</span>`;
      notify("No quedan pendientes.");
      return;
    }

    summary.dataset.open = "true";
    summary.innerHTML = `
      <div class="pending-head">
        <strong>No mapeados aun: ${pendientes.length}</strong>
        <span class="small">Cargados: ${cargados}/${state.pedido.length}</span>
      </div>
      ${pendientes
        .map(({ item, index, motivo }) => {
          const sugerido = item.match?.nombre ? `<br><span class="small">Sug.: ${escapeHtml(item.match.nombre)}</span>` : "";
          const actions = item.match?.nombre
            ? `
              <span class="pending-actions">
                <span data-action="accept" data-index="${index}">Aceptar</span>
                <span data-action="reject" data-index="${index}">Rechazar</span>
                <span data-action="choose" data-index="${index}">Elegir otra</span>
              </span>
            `
            : `
              <span class="pending-actions">
                <span data-action="choose" data-index="${index}">Elegir otra</span>
              </span>
            `;
          return `
            <button class="pending-row" type="button" data-index="${index}">
              <strong>${index + 1}. ${escapeHtml(item.producto)}</strong>
              <span>${escapeHtml(item.cantidad || "sin cantidad")}</span>
              ${sugerido}
              <small>${escapeHtml(motivo)}</small>
              ${actions}
            </button>
          `;
        })
        .join("")}
    `;
    summary.querySelectorAll(".pending-row").forEach((button) => {
      button.addEventListener("click", () => goToPending(Number(button.dataset.index)));
    });
    summary.querySelectorAll("[data-action]").forEach((node) => {
      node.addEventListener("click", (event) => {
        event.stopPropagation();
        const index = Number(node.dataset.index);
        if (node.dataset.action === "accept") acceptSuggestion(index);
        if (node.dataset.action === "reject") rejectSuggestion(index);
        if (node.dataset.action === "choose") chooseAnotherSuggestion(index);
      });
    });
    notify(`No mapeados aun: ${pendientes.length}. Cargados: ${cargados}/${state.pedido.length}.`);
  }

  function aiCandidateFromSuggestion(payload) {
    const suggestion = payload?.ia?.suggestion || {};
    const candidates = payload?.candidatos_locales || [];
    const sku = normalizeText(suggestion.sku || "");
    const productId = normalizeText(suggestion.product_id || "");
    const name = normalizeText(suggestion.nombre || "");
    return (
      candidates.find((candidate) => sku && normalizeText(candidate.sku) === sku) ||
      candidates.find((candidate) => productId && normalizeText(candidate.product_id) === productId) ||
      candidates.find((candidate) => name && normalizeText(candidate.nombre) === name) ||
      null
    );
  }

  function localCandidatesText(candidates) {
    if (!candidates?.length) return "Sin candidatos locales.";
    return candidates
      .slice(0, 5)
      .map((candidate, index) => {
        const sku = candidate.sku ? ` | SKU ${candidate.sku}` : "";
        const score = candidate.score_local ? ` | local ${Math.round(candidate.score_local * 100)}%` : "";
        return `${index + 1}. ${candidate.nombre}${sku}${score}`;
      })
      .join("\n");
  }

  function applyAiSuggestionToItem(item, payload) {
    const ai = payload.ia || {};
    const suggestion = ai.suggestion || {};
    const candidate = aiCandidateFromSuggestion(payload);
    const confidence = Number(suggestion.confianza || 0);

    const line = suggestion.sku || suggestion.product_id || suggestion.nombre
      ? `Sugerencia IA: ${suggestion.nombre || candidate?.nombre || "sin nombre"}\nSKU: ${suggestion.sku || candidate?.sku || "sin SKU"}\nConfianza: ${Math.round(confidence * 100)}%\nMotivo: ${suggestion.motivo || "sin motivo"}\nRevision cantidad: ${suggestion.cantidad_revision || "revisar"}`
      : `La IA marco sin_match.\nMotivo: ${suggestion.motivo || suggestion.raw || "sin motivo"}`;

    if (candidate) {
      item.match = {
        estado: "sugerido_ia",
        confianza: confidence || 0.6,
        requiere_revision: true,
        busqueda_usable: candidate.sku || candidate.nombre,
        product_id: candidate.product_id || "",
        sku: candidate.sku || "",
        nombre: candidate.nombre || "",
        url: candidate.url || "",
        precio: candidate.precio || "",
        package_size: packageSizeForStorage(candidate.nombre || ""),
        codigo_buena_vida: item.codigo || "",
        producto_buena_vida: item.producto,
        origen: "ia_pendientes",
      };
      item.motivo_pendiente = "sugerido por IA: falta confirmar equivalencia";
    } else {
      item.motivo_pendiente = "IA no encontro candidato claro";
    }

    return { candidate, line, suggestion };
  }

  async function suggestCurrentWithAi() {
    const item = currentItem();
    if (!item) return notify("No hay producto pendiente.");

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
      showPendingSummary();

      await showPanelReport(
        "IA sugerir",
        `${line}\n\nCandidatos locales:\n${candidatesText}\n\nNo se cargo nada. Abrir sugerido y confirmar equivalencia si Tati lo valida.`
      );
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
      showPendingSummary();
      return;
    }

    const ok = await confirmPanel(
      "IA revisar pendientes",
      `Voy a pedirle a la IA sugerencias para ${pendientes.length} pendiente(s).\n\n` +
        "No voy a cargar nada ni confirmar equivalencias. Solo dejo sugerencias para revisar.",
      "Revisar",
      "Cancelar"
    );
    if (!ok) return;

    const originalIndex = state.indice;
    let suggested = 0;
    let failed = 0;

    for (let position = 0; position < pendientes.length; position += 1) {
      const { item, index } = pendientes[position];
      state.indice = index;
      saveState();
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
          if (candidate) suggested += 1;
          else failed += 1;
        }
      } catch (error) {
        item.motivo_pendiente = `IA error: ${error.message}`;
        failed += 1;
      }

      saveState();
      showPendingSummary();
      await delay(700);
    }

    state.indice = Math.min(originalIndex, state.pedido.length - 1);
    saveState();
    showPendingSummary();
    notify(`IA termino pendientes. Sugeridos: ${suggested}. Sin candidato/error: ${failed}.`);
  }

  function formatMoney(value) {
    const number = Number(value);
    if (!Number.isFinite(number)) return "";
    return `$ ${number.toLocaleString("es-AR", { maximumFractionDigits: 2 })}`;
  }

  function auditCartText(payload) {
    const hallazgos = payload?.hallazgos || [];
    const observaciones = payload?.observaciones || [];
    const aiSuggestion = payload?.ia?.suggestion || {};
    const lines = [
      `Auditoria Pepino`,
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
          `${index + 1}. ${action.producto || "Producto"}: ${action.recomendacion || "revisar"}${
            Number.isFinite(Number(action.ahorro_estimado)) ? ` | ahorro aprox ${formatMoney(action.ahorro_estimado)}` : ""
          }${action.riesgo ? ` | ${action.riesgo}` : ""}`
        );
      });
    } else if (hallazgos.length) {
      lines.push("", "Mejores alternativas calculadas:");
      hallazgos.slice(0, 6).forEach((finding, index) => {
        const best = finding.alternativas?.[0] || {};
        lines.push(
          `${index + 1}. ${finding.producto_buena_vida}: ${best.nombre || "alternativa"} ` +
            `(${formatMoney(best.costo_total)}) vs actual ${formatMoney(finding.actual?.costo_total)}`
        );
      });
    } else if (observaciones.length) {
      lines.push("", "Packs equivalentes sin ahorro claro:");
      observaciones.slice(0, 6).forEach((finding, index) => {
        const best = finding.alternativas?.[0] || {};
        lines.push(
          `${index + 1}. ${finding.producto_buena_vida}: ${best.nombre || "alternativa"} ` +
            `(${formatMoney(best.costo_total)}) cuesta igual que lo actual`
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
    const cargados = state.pedido.filter((item) => item.estado === "cargado" && item.match?.nombre);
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

  function notify(message) {
    const status = document.querySelector("#bv-pepino-status");
    if (status) status.textContent = message;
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
    const wrap = document.querySelector("#bv-pepino-activity");
    const fill = document.querySelector("#bv-pepino-activity-fill");
    const text = document.querySelector("#bv-pepino-activity-text");
    if (!wrap || !fill || !text) return;
    if (!runtime.activity) {
      wrap.dataset.visible = "false";
      fill.style.width = "0%";
      text.textContent = "";
      return;
    }
    const total = Math.max(1, Number(runtime.activity.total || 0));
    const current = Math.max(0, Number(runtime.activity.current || 0));
    const percent = Math.max(4, Math.min(100, Math.round((current / total) * 100)));
    wrap.dataset.visible = "true";
    fill.style.width = `${percent}%`;
    text.textContent = runtime.activity.detail || `${runtime.activity.label}: ${current}/${total}`;
  }

  async function refreshAssistantHealth() {
    try {
      const result = await chrome.runtime.sendMessage({ type: "BV_GET_HEALTH" });
      runtime.health = result?.ok ? result.payload : null;
    } catch {
      runtime.health = null;
    }
    renderHealthSummary();
  }

  function renderHealthSummary() {
    const node = document.querySelector("#bv-pepino-meta");
    if (!node) return;
    if (!runtime.health?.ok) {
      node.textContent = "Asistente local sin respuesta.";
      return;
    }
    const providerCatalog = Number(runtime.health.catalogo_pepino_productos || 0);
    const centralCatalog = Number(runtime.health.catalogo_proveedor_productos || 0);
    const providerEquivalences = Number(runtime.health.equivalencias_pepino_confirmadas || 0);
    const globalEquivalences = Number(runtime.health.equivalencias_confirmadas || 0);
    const warnings = Array.isArray(runtime.health.env_warnings) ? runtime.health.env_warnings.length : 0;
    node.textContent = `Dux BV: ${centralCatalog} | Cat. prov.: ${providerCatalog} | Equiv. prov.: ${providerEquivalences} | Global: ${globalEquivalences}${warnings ? ` | Env: ${warnings} aviso(s)` : ""}`;
  }

  function selectorSanityIssues() {
    const issues = [];
    if (!location.pathname.startsWith("/shop")) return issues;
    if (!findSearchInput()) {
      issues.push("No veo la barra de busqueda de Pepino.");
    }
    if (isProductDetailPage()) {
      if (!findQuantityInput()) issues.push("No veo el campo de cantidad.");
      if (!findAddButton()) issues.push("No veo el boton Agregar.");
    }
    return issues;
  }

  function renderSelectorSanity() {
    const box = document.querySelector("#bv-pepino-sanity");
    if (!box) return;
    const issues = selectorSanityIssues();
    if (!issues.length) {
      box.dataset.visible = "false";
      box.textContent = "";
      return;
    }
    box.dataset.visible = "true";
    box.textContent = issues.join(" ");
  }

  function renderPanelMode() {
    const hasOrder = state.pedido.length > 0;
    const onDetail = canUseCurrentPageForCartActions();
    const auto = loadAuto();
    const visibility = [
      ["#bv-pepino-order-tools", hasOrder],
      ["#bv-pepino-search-wrap", hasOrder],
      ["#bv-pepino-product-tools", hasOrder],
      ["#bv-pepino-review-wrap", hasOrder],
      ["#bv-pepino-support-wrap", true],
      ["#bv-pepino-stop-auto", Boolean(auto?.active)],
    ];
    visibility.forEach(([selector, visible]) => {
      const node = document.querySelector(selector);
      if (node) node.dataset.visible = visible ? "true" : "false";
    });

    const productTools = document.querySelector("#bv-pepino-product-tools");
    if (productTools) {
      productTools.dataset.ready = onDetail || matchingSingleResultCard() ? "true" : "false";
    }
  }

  function closePanelDialog(result) {
    const dialog = document.querySelector("#bv-pepino-dialog");
    if (dialog) dialog.dataset.open = "false";
    const resolver = runtime.dialogResolver;
    runtime.dialogResolver = null;
    if (resolver) resolver(result);
  }

  function openPanelDialog({ title, message, confirm = false, acceptLabel = "Aceptar", cancelLabel = "Cancelar" }) {
    const dialog = document.querySelector("#bv-pepino-dialog");
    if (!dialog) return Promise.resolve(false);

    const titleNode = dialog.querySelector("[data-role='title']");
    const bodyNode = dialog.querySelector("[data-role='body']");
    const acceptButton = dialog.querySelector("[data-role='accept']");
    const cancelButton = dialog.querySelector("[data-role='cancel']");
    if (!titleNode || !bodyNode || !acceptButton || !cancelButton) return Promise.resolve(false);

    titleNode.textContent = title || "Buena Vida";
    bodyNode.textContent = message || "";
    acceptButton.textContent = acceptLabel;
    cancelButton.textContent = cancelLabel;
    cancelButton.style.display = confirm ? "inline-flex" : "none";
    dialog.dataset.open = "true";

    return new Promise((resolve) => {
      runtime.dialogResolver = resolve;
    });
  }

  function showPanelReport(title, message) {
    return openPanelDialog({ title, message, confirm: false, acceptLabel: "Listo" });
  }

  function confirmPanel(title, message, acceptLabel = "Aceptar", cancelLabel = "Cancelar") {
    return openPanelDialog({ title, message, confirm: true, acceptLabel, cancelLabel });
  }

  function schedulePanelRefresh() {
    if (runtime.renderQueued) return;
    runtime.renderQueued = true;
    window.requestAnimationFrame(() => {
      runtime.renderQueued = false;
      renderStatus();
    });
  }

  function startDomObserver() {
    if (runtime.domObserver || !document.body) return;
    runtime.domObserver = new MutationObserver((records) => {
      const changedOutsidePanel = records.some((record) => {
        const target = record.target;
        const owner =
          target instanceof Element ? target : target instanceof Node ? target.parentElement : null;
        if (owner?.closest("#bv-pepino-panel")) return false;
        return true;
      });
      if (changedOutsidePanel) schedulePanelRefresh();
    });
    runtime.domObserver.observe(document.body, {
      childList: true,
      subtree: true,
      attributes: true,
      attributeFilter: ["class", "disabled", "value", "href"],
    });
    window.addEventListener("pageshow", schedulePanelRefresh, { passive: true });
    window.addEventListener("popstate", schedulePanelRefresh, { passive: true });
    window.addEventListener("hashchange", schedulePanelRefresh, { passive: true });
  }

  function renderStatus() {
    const current = currentItem();
    const currentBox = document.querySelector("#bv-pepino-current");
    const progress = document.querySelector("#bv-pepino-progress");
    if (!currentBox || !progress) return;

    const loaded = state.pedido.filter((item) => item.estado === "cargado").length;
    progress.textContent = state.pedido.length ? `${state.indice + 1} / ${state.pedido.length}` : "Sin pedido";
    currentBox.innerHTML = current
      ? `<strong>${escapeHtml(current.producto)}</strong><br><span>${escapeHtml(current.cantidad || "sin cantidad")}</span><br><small>${escapeHtml(current.estado || "pendiente")}</small>${renderMatch(current)}<br><span class="small">Cargados: ${loaded}</span>`
      : "Tocar Traer pedido desde asistente para empezar.";
    renderPanelMode();
    renderHealthSummary();
    renderSelectorSanity();
    renderActivity();
    updateRiskyActionButtons();
    updateSearchModeButtons();
    setSearchDraft();
    renderOperationLog();
  }

  function updateRiskyActionButtons() {
    const enabled = isProductDetailPage();
    const safeSingleCard = matchingSingleResultCard();
    const actionEnabled = enabled || Boolean(safeSingleCard);
    for (const selector of ["#bv-pepino-prepare", "#bv-pepino-add", "#bv-pepino-confirm"]) {
      const button = document.querySelector(selector);
      if (button) button.disabled = !actionEnabled;
    }

    const guard = document.querySelector("#bv-pepino-page-guard");
    if (guard) {
      guard.textContent = enabled
        ? "Ficha de producto detectada"
        : safeSingleCard
          ? "Unico resultado por SKU: se puede cargar"
          : "Abrir ficha exacta antes de cargar";
      guard.dataset.ready = actionEnabled ? "true" : "false";
    }
  }

  function renderMatch(item) {
    if (!item?.match?.nombre) return '<br><span class="small">Sin sugerencia directa</span>';

    const confidence = Math.round(Number(item.match.confianza || 0) * 100);
    const review = item.match.requiere_revision ? " - revisar" : "";
    const sku = item.match.sku ? ` SKU: ${escapeHtml(item.match.sku)}.` : "";
    return `<br><span class="small">Sugerido${review}: ${escapeHtml(item.match.nombre)}</span><br><span class="small">${sku} Confianza: ${confidence}%</span>`;
  }

  function escapeHtml(value) {
    return String(value || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function setPanelVisible(visible) {
    const panel = document.querySelector("#bv-pepino-panel");
    localStorage.setItem(PANEL_VISIBLE_KEY, visible ? "true" : "false");
    if (panel) panel.style.display = visible ? "block" : "none";
  }

  function togglePanelVisible() {
    const panel = document.querySelector("#bv-pepino-panel");
    const current = panel ? panel.style.display !== "none" : localStorage.getItem(PANEL_VISIBLE_KEY) !== "false";
    setPanelVisible(!current);
  }

  function setupPanelToggleMessage() {
    if (typeof chrome === "undefined" || !chrome.runtime?.onMessage) return;
    chrome.runtime.onMessage.addListener((message) => {
      if (message?.type === "BV_TOGGLE_PANEL") togglePanelVisible();
      return false;
    });
  }

  function buildPanel() {
    if (document.querySelector("#bv-pepino-panel")) return;

    const panel = document.createElement("section");
    panel.id = "bv-pepino-panel";
    panel.innerHTML = `
      <header>
        <span>Buena Vida - Pepino</span>
        <span id="bv-pepino-progress">Sin pedido</span>
      </header>
      <main>
        <button id="bv-pepino-load" style="width: 100%;">Traer pedido desde asistente</button>
        <div class="grid compact-grid">
          <button id="bv-pepino-choose-excel" class="secondary">Elegir Excel</button>
          <button id="bv-pepino-load-dux" class="secondary">Dux proveedor</button>
        </div>
        <input id="bv-pepino-file" type="file" accept=".xlsx,.xls" style="display:none!important">
        <div id="bv-pepino-meta" class="small"></div>
        <div id="bv-pepino-activity" data-visible="false">
          <div class="activity-bar"><span id="bv-pepino-activity-fill"></span></div>
          <div id="bv-pepino-activity-text" class="small"></div>
        </div>
        <div id="bv-pepino-current"></div>
        <div id="bv-pepino-search-wrap" data-visible="false">
          <label class="small" for="bv-pepino-query">Buscar como</label>
          <input id="bv-pepino-query" type="text" placeholder="Texto de busqueda">
          <div class="grid compact-grid">
            <button id="bv-pepino-search-name" class="secondary">Buscar por nombre</button>
            <button id="bv-pepino-search-sku" class="secondary">Buscar por SKU</button>
          </div>
          <div class="grid compact-grid">
            <button id="bv-pepino-search">Buscar producto</button>
            <button id="bv-pepino-open-match" class="secondary">Abrir sugerido</button>
          </div>
        </div>
        <div id="bv-pepino-page-guard" class="small"></div>
        <div id="bv-pepino-sanity" class="small warning-text" data-visible="false"></div>
        <section id="bv-pepino-order-tools" data-visible="false">
          <div class="grid">
            <button id="bv-pepino-auto" style="grid-column: 1 / -1;">Pedido automatico</button>
            <button id="bv-pepino-pending-summary" class="secondary" style="grid-column: 1 / -1;">Lista de pendientes</button>
            <button id="bv-pepino-prev" class="secondary">Anterior</button>
            <button id="bv-pepino-next" class="secondary">Siguiente</button>
          </div>
        </section>
        <section id="bv-pepino-product-tools" data-visible="false" data-ready="false">
          <div class="grid">
            <button id="bv-pepino-prepare" class="secondary">Preparar cantidad</button>
            <button id="bv-pepino-add">Agregar carrito</button>
            <button id="bv-pepino-confirm" class="secondary">Confirmar equiv.</button>
            <button id="bv-pepino-pending" class="warning">Marcar pendiente</button>
          </div>
        </section>
        <section id="bv-pepino-review-wrap" data-visible="false">
          <details id="bv-pepino-ai-wrap">
            <summary>IA y revision</summary>
            <div class="grid top-gap">
              <button id="bv-pepino-ai-suggest" class="secondary" style="grid-column: 1 / -1;">IA sugerir</button>
              <button id="bv-pepino-ai-review" class="secondary" style="grid-column: 1 / -1;">IA revisar pendientes</button>
              <button id="bv-pepino-ai-audit-cart" class="secondary" style="grid-column: 1 / -1;">IA auditar carrito</button>
            </div>
          </details>
        </section>
        <section id="bv-pepino-support-wrap" data-visible="true">
          <details id="bv-pepino-support-details">
            <summary>Soporte</summary>
            <div class="grid top-gap">
              <button id="bv-pepino-catalog" class="secondary" style="grid-column: 1 / -1;">Actualizar catalogo Pepino</button>
              <button id="bv-pepino-cart" class="secondary" style="grid-column: 1 / -1;">Ver carrito</button>
              <button id="bv-pepino-stop-auto" class="secondary" style="grid-column: 1 / -1;" data-visible="false">Detener autocarga</button>
            </div>
          </details>
        </section>
        <div id="bv-pepino-pending-list" data-open="false"></div>
        <details id="bv-pepino-log-wrap">
          <summary>Movimientos</summary>
          <div id="bv-pepino-log"></div>
        </details>
        <div id="bv-pepino-status"></div>
        <div id="bv-pepino-dialog" data-open="false">
          <div class="dialog-card">
            <strong data-role="title">Buena Vida</strong>
            <div class="dialog-body" data-role="body"></div>
            <div class="dialog-actions">
              <button type="button" class="secondary" data-role="cancel">Cancelar</button>
              <button type="button" data-role="accept">Aceptar</button>
            </div>
          </div>
        </div>
      </main>
    `;

    document.body.appendChild(panel);
    document.querySelector("#bv-pepino-load").addEventListener("click", traerPedido);
    document.querySelector("#bv-pepino-choose-excel").addEventListener("click", chooseOrderExcel);
    document.querySelector("#bv-pepino-file").addEventListener("change", handleOrderExcelSelected);
    document.querySelector("#bv-pepino-load-dux").addEventListener("click", loadDuxCatalogForPepino);
    document.querySelector("#bv-pepino-catalog").addEventListener("click", updateCatalog);
    document.querySelector("#bv-pepino-open-match").addEventListener("click", openSuggestedProduct);
    document.querySelector("#bv-pepino-auto").addEventListener("click", startAutoLoadConfirmed);
    document.querySelector("#bv-pepino-pending-summary").addEventListener("click", showPendingSummary);
    document.querySelector("#bv-pepino-ai-suggest").addEventListener("click", suggestCurrentWithAi);
    document.querySelector("#bv-pepino-ai-review").addEventListener("click", reviewPendingWithAi);
    document.querySelector("#bv-pepino-ai-audit-cart").addEventListener("click", auditCartWithAi);
    document.querySelector("#bv-pepino-search").addEventListener("click", searchCurrentItem);
    document.querySelector("#bv-pepino-search-name").addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      try {
        searchCurrentItemBy("name");
      } catch (error) {
        notify(`Error buscando por nombre: ${error?.message || error}`);
      }
    });
    document.querySelector("#bv-pepino-search-sku").addEventListener("click", (event) => {
      event.preventDefault();
      event.stopPropagation();
      try {
        searchCurrentItemBy("sku");
      } catch (error) {
        notify(`Error buscando por SKU: ${error?.message || error}`);
      }
    });
    document.querySelector("#bv-pepino-prepare").addEventListener("click", prepareQuantity);
    document.querySelector("#bv-pepino-add").addEventListener("click", addToCart);
    document.querySelector("#bv-pepino-confirm").addEventListener("click", confirmEquivalence);
    document.querySelector("#bv-pepino-pending").addEventListener("click", markPending);
    document.querySelector("#bv-pepino-next").addEventListener("click", nextItem);
    document.querySelector("#bv-pepino-prev").addEventListener("click", previousItem);
    document.querySelector("#bv-pepino-cart").addEventListener("click", openCart);
    document.querySelector("#bv-pepino-stop-auto").addEventListener("click", stopAutoLoad);
    document.querySelector("[data-role='accept']").addEventListener("click", () => closePanelDialog(true));
    document.querySelector("[data-role='cancel']").addEventListener("click", () => closePanelDialog(false));
    document.querySelector("#bv-pepino-dialog").addEventListener("click", (event) => {
      if (event.target?.id === "bv-pepino-dialog") closePanelDialog(false);
    });
    if (localStorage.getItem(PANEL_VISIBLE_KEY) === "false") {
      panel.style.display = "none";
    }
    updateSearchModeButtons();
    refreshAssistantHealth();
    renderStatus();
    startDomObserver();
    window.setInterval(() => {
      const auto = loadAuto();
      if (!auto?.active || runtime.autoBusy) return;
      if (auto.inflight) {
        processAutoLoad();
        return;
      }
      const index = auto.queue?.[auto.position];
      const item = state.pedido[index];
      if (!item?.match?.url) return;
      if (!sameProductUrl(location.href, item.match.url)) return;
      processAutoLoad();
    }, 3000);
    window.setTimeout(processAutoLoad, 500);
  }

  setupPanelToggleMessage();
  buildPanel();
})();
