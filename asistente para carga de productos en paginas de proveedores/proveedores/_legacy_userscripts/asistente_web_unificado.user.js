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
      engine: "odoo",
      hosts: ["distribuidorapepino.com.ar", "www.distribuidorapepino.com.ar"],
      themeColor: "#789270",
    },
    {
      id: "babka",
      name: "Babka",
      engine: "odoo",
      hosts: ["babkadistribuidora.com.ar", "www.babkadistribuidora.com.ar"],
      themeColor: "#7a8b64",
    },
    {
      id: "qtv",
      name: "QTV",
      engine: "odoo",
      hosts: ["distribuidoraqtv.com.ar", "www.distribuidoraqtv.com.ar"],
      themeColor: "#789270",
    },
    {
      id: "conscienciav",
      name: "Consciencia V",
      engine: "odoo",
      hosts: ["conscienciav.adhoc.ar", "conscienciav.com", "www.conscienciav.com"],
      themeColor: "#6f8d77",
    },
    {
      id: "zucchi",
      name: "Zucchi",
      engine: "woocommerce",
      hosts: ["alimentoszucchi.com.ar", "www.alimentoszucchi.com.ar"],
      themeColor: "#789270",
    },
    {
      id: "almacen_del_celiaco",
      name: "Almacen del Celiaco",
      engine: "php_custom",
      hosts: ["tienda.almacendelceliaco.com.ar"],
      themeColor: "#8b7760",
    },
    {
      id: "nutrerfoods",
      name: "Nutrer Foods",
      engine: "php_api_custom",
      hosts: ["nutrerfoods.com", "www.nutrerfoods.com"],
      themeColor: "#7f8664",
    },
    {
      id: "bensor_distribuidora",
      name: "Bensor",
      engine: "woocommerce_flatsome",
      hosts: ["bensordistribuidora.com.ar", "www.bensordistribuidora.com.ar"],
      themeColor: "#6e8070",
    },
    {
      id: "cv_natural",
      name: "CV Natural",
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
  const state = {
    pedido: loadJson(`${STORAGE_PREFIX}:pedido`, []),
    indice: Number(localStorage.getItem(`${STORAGE_PREFIX}:indice`) || 0),
    log: loadJson(`${STORAGE_PREFIX}:log`, []),
    ultimoCatalogo: loadJson(`${STORAGE_PREFIX}:catalogo`, []),
    ultimoResultadoBusqueda: loadJson(`${STORAGE_PREFIX}:busqueda`, []),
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
          .map((item) => ({
            producto: item.producto_interno || item.producto || item.descripcion || item.nombre || "",
            cantidad: item.cantidad?.texto || item.cantidad || item.cantidad_a_pedir?.texto || item.cantidad_a_pedir || "",
            observaciones: item.observaciones || "",
            codigo_buena_vida: item.sku_interno || item.codigo || "",
            estado: item.estado || "pendiente",
          }))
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

  function currentItem() {
    return state.pedido[state.indice] || null;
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
    try {
      const response = await fetch(`${LOCAL_SERVER}${path}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const json = await response.json().catch(() => ({}));
      return response.ok && json.ok ? json : null;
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

  function findButtonByText(selectors, fragments) {
    for (const selector of selectors) {
      const found = Array.from(document.querySelectorAll(selector)).find((node) => {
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
    return true;
  }

  function genericFindQuantityInput() {
    return document.querySelector("input.js_quantity")
      || document.querySelector("input.quantity")
      || document.querySelector("input.qty")
      || document.querySelector("input[name='add_qty']")
      || document.querySelector("input[name='quantity']")
      || document.querySelector("input[type='number']");
  }

  function genericPrepareQuantity(raw) {
    const input = genericFindQuantityInput();
    const qty = quantityNumber(raw);
    if (!input || !qty) {
      return false;
    }
    input.focus();
    input.value = qty;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
    return true;
  }

  function genericFindAddButton() {
    return findButtonByText(
      [
        "#add_to_cart",
        ".a-submit",
        ".js_add_cart_json",
        ".json-add2cart",
        ".single_add_to_cart_button",
        ".add_to_cart_button",
        "button[name='add-to-cart']",
        "a.ajax_add_to_cart",
        "button[type='submit']",
        "button",
        "a.btn",
        "button.btn",
      ],
      ["agregar", "anadir", "añadir", "comprar", "sumar"]
    );
  }

  function genericExtractCurrentProduct() {
    const titleNode = document.querySelector("h1.product_title, h1[itemprop='name'], h1, .product_title, .page-title");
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
    const id = firstDefined(product.id, product.product_id);
    if (id) {
      return `https://www.cvnatural.com/#/producto/${id}`;
    }
    return "";
  }

  function createOdooAdapter() {
    return {
      buscarProducto(term) {
        return genericSearch(term);
      },
      prepararCantidad(raw) {
        return genericPrepareQuantity(raw);
      },
      agregarAlCarrito() {
        const button = genericFindAddButton();
        if (!button) {
          return false;
        }
        button.click();
        return true;
      },
      extraerCatalogo() {
        return scrapeVisibleProducts();
      },
      abrirProducto(producto) {
        if (producto?.url) {
          location.href = producto.url;
          return true;
        }
        return false;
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
      agregarAlCarrito() {
        const button = genericFindAddButton();
        if (!button) {
          return false;
        }
        button.click();
        return true;
      },
      extraerCatalogo() {
        return scrapeVisibleProducts();
      },
      abrirProducto(producto) {
        if (producto?.url) {
          location.href = producto.url;
          return true;
        }
        return false;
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
          const matches = Array.from(html.matchAll(/href="([^"]+)"/g)).map((item) => item[1]);
          if (matches[0]) {
            location.href = matches[0];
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
      extraerCatalogo() {
        return scrapeVisibleProducts();
      },
      abrirProducto(producto) {
        if (producto?.url) {
          location.href = producto.url;
          return true;
        }
        return false;
      },
      extraerProductoActual() {
        return genericExtractCurrentProduct();
      },
    };
  }

  function createAlmacenDelCeliacoAdapter() {
    return {
      buscarProducto(term) {
        const input = document.querySelector('input[name="textBuscador"], input[name="bus"]') || genericFindSearchInput();
        if (input) {
          input.focus();
          input.value = term;
          input.dispatchEvent(new Event("input", { bubbles: true }));
          input.dispatchEvent(new Event("change", { bubbles: true }));
          const form = input.closest("form");
          if (form) {
            form.submit();
            return true;
          }
        }
        location.href = `/index.php?bus=${encodeURIComponent(term)}`;
        return true;
      },
      prepararCantidad(raw) {
        return genericPrepareQuantity(raw);
      },
      async agregarAlCarrito(raw) {
        const current = genericExtractCurrentProduct();
        const qty = quantityNumber(raw);
        const code = current.sku || current.product_id || new URL(location.href).searchParams.get("cod") || "";
        if (!code || !qty) {
          return createWooCommerceAdapter().agregarAlCarrito(raw);
        }
        const form = new URLSearchParams();
        form.set("action", "ajax");
        form.set("cod", code);
        form.set("cant", qty);
        try {
          const response = await fetch("/add_carrito.php", {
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
        const response = await fetch("/json/articulos.json", { credentials: "include" });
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
          const payload = await response.json();
          const products = toArray(payload).map((item) => {
            const normalized = normalizeCatalogProduct(item);
            normalized.product_id = normalized.product_id || String(firstDefined(item.idproducto, item.id, item.producto) || "");
            normalized.url = normalized.url || inferNutrerProductLink(item);
            return normalized;
          }).filter((item) => item.nombre);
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
        const terms = Array.from(new Set(
          state.pedido.map((item) => String(item.producto || "").trim()).filter(Boolean).slice(0, 60)
        ));
        if (!terms.length) {
          return scrapeVisibleProducts();
        }
        const products = [];
        for (const term of terms) {
          try {
            const response = await fetch(`/buscador/getProductosBuscador/${encodeURIComponent(term)}/0`, { credentials: "include" });
            const payload = await response.json();
            products.push(...toArray(payload).map((item) => {
              const normalized = normalizeCatalogProduct(item);
              normalized.product_id = normalized.product_id || String(firstDefined(item.idproducto, item.id, item.producto) || "");
              normalized.url = normalized.url || inferNutrerProductLink(item);
              return normalized;
            }));
            await sleep(120);
          } catch {
            // continue
          }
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
      async buscarProducto(term) {
        try {
          const response = await fetch("/assets/api/index.php?c=search&a=search", {
            method: "POST",
            credentials: "include",
            headers: {
              "Content-Type": "application/json;charset=UTF-8",
            },
            body: JSON.stringify({ term }),
          });
          const payload = await response.json();
          const products = toArray(payload).map((item) => {
            const normalized = normalizeCatalogProduct(item);
            normalized.product_id = normalized.product_id || String(firstDefined(item.id, item.product_id) || "");
            normalized.url = normalized.url || inferCvnaturalProductLink(item);
            return normalized;
          }).filter((item) => item.nombre);
          state.ultimoResultadoBusqueda = products;
          saveState();
        } catch {
          // keep UI-assisted fallback
        }
        return genericSearch(term);
      },
      async prepararCantidad(raw) {
        const qty = Math.max(1, Number(quantityNumber(raw) || "1"));
        const input = document.querySelector('input[type="number"]');
        if (input) {
          input.focus();
          input.value = String(qty);
          input.dispatchEvent(new Event("input", { bubbles: true }));
          input.dispatchEvent(new Event("change", { bubbles: true }));
          return true;
        }
        const plus = findButtonByText(["button", "a"], ["+", "mas", "más"]);
        const minus = findButtonByText(["button", "a"], ["-"]);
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
        const button = findButtonByText(["button", "a"], ["agregar"]);
        if (!button) {
          return false;
        }
        button.click();
        await sleep(220);
        await this.prepararCantidad(raw);
        const confirmButton = findButtonByText(["button", "a"], ["aceptar", "agregar", "confirmar", "listo"]);
        if (confirmButton) {
          confirmButton.click();
        }
        return true;
      },
      extraerCatalogo() {
        return state.ultimoResultadoBusqueda.length ? state.ultimoResultadoBusqueda : scrapeVisibleProducts();
      },
      abrirProducto(producto) {
        if (producto?.url) {
          location.href = producto.url;
          return true;
        }
        return false;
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

  async function searchCurrentItem() {
    const item = currentItem();
    if (!item) {
      notify("No hay producto pendiente.");
      return;
    }
    const ok = await adapter.buscarProducto(item.producto);
    notify(ok ? `Buscando ${item.producto}` : "No pude iniciar la búsqueda.");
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

  async function exportLog() {
    const payload = {
      proveedor: provider.name,
      motor: provider.engine,
      pedido: state.pedido,
      log: state.log,
    };
    await copyJsonToClipboard(payload, "Resultado copiado.");
  }

  function clearAssistant() {
    state.pedido = [];
    state.indice = 0;
    state.log = [];
    state.ultimoCatalogo = [];
    state.ultimoResultadoBusqueda = [];
    saveState();
    const input = document.querySelector(`#${PREFIX}-input`);
    if (input) {
      input.value = "";
    }
    notify("Asistente limpiado.");
  }

  async function updateCatalog() {
    try {
      const products = uniqueProducts(await adapter.extraerCatalogo());
      if (!products.length) {
        notify("No encontré productos para guardar en catálogo.");
        return;
      }
      state.ultimoCatalogo = products;
      saveState();
      const payload = { provider: provider.id, productos: products };
      const saved = await postToLocal("/api/catalog/save", payload);
      if (saved) {
        notify(`Catálogo actualizado: ${saved.cantidad || products.length} productos.`);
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
      await copyJsonToClipboard(payload, "No pude hablar con la app local. Dejé el catálogo descargado y copiado.");
      logAction("actualizar_catalogo_fallback", { catalogo_guardado: products.length });
    } catch (error) {
      notify(`No pude actualizar catálogo: ${error.message || error}`);
    }
  }

  async function confirmEquivalence() {
    const item = currentItem();
    if (!item) {
      notify("No hay producto pendiente.");
      return;
    }
    const product = adapter.extraerProductoActual();
    if (!product?.nombre && !product?.url) {
      notify("No pude leer el producto actual para confirmar equivalencia.");
      return;
    }
    const payload = {
      proveedor: provider.name.toUpperCase(),
      codigo_buena_vida: item.codigo_buena_vida || "",
      producto_buena_vida: item.producto || "",
      sku_proveedor: product.sku || "",
      product_id_proveedor: product.product_id || "",
      producto_proveedor: product.nombre || "",
      descripcion_proveedor: product.descripcion || "",
      url_proveedor: product.url || location.href,
      precio_referencia: product.precio || "",
      busqueda_usable: product.sku || product.nombre || item.producto,
      origen: "confirmado_desde_asistente_web",
    };
    const saved = await postToLocal("/api/equivalences/save", payload);
    if (saved) {
      item.estado = "equivalencia_confirmada";
      saveState();
      logAction("confirmar_equivalencia", { producto_proveedor: payload.producto_proveedor });
      notify("Equivalencia confirmada y guardada.");
      return;
    }
    await copyJsonToClipboard(payload, "No pude guardar en la app local. Dejé la equivalencia copiada.");
  }

  function notify(message) {
    const status = document.querySelector(`#${PREFIX}-status`);
    if (status) {
      status.textContent = message;
    }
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
      notify("Campaña de catálogos iniciada desde el dashboard...");
      await updateCatalog();
    }, 1400);
  }

  function renderStatus() {
    const progress = document.querySelector(`#${PREFIX}-progress`);
    const currentBox = document.querySelector(`#${PREFIX}-current`);
    if (!progress || !currentBox) {
      return;
    }
    const current = currentItem();
    progress.textContent = state.pedido.length ? `${Math.min(state.indice + 1, state.pedido.length)} / ${state.pedido.length}` : "Sin pedido";
    currentBox.innerHTML = current
      ? `<strong>${escapeHtml(current.producto)}</strong><br><span>${escapeHtml(current.cantidad)}</span><br><small>${escapeHtml(current.estado)}</small>`
      : "Pega un pedido para empezar.";
  }

  function buildPanel() {
    if (document.querySelector(`#${PANEL_ID}`)) {
      return;
    }

    const panel = document.createElement("section");
    panel.id = PANEL_ID;
    panel.innerHTML = `
      <style>
        #${PANEL_ID}{position:fixed;right:18px;bottom:18px;z-index:2147483647;width:352px;max-height:82vh;overflow:auto;background:#fff;color:#1f2933;border:1px solid #c9d6c5;box-shadow:0 18px 44px rgba(0,0,0,.18);border-radius:8px;font:13px/1.4 Arial,sans-serif}
        #${PANEL_ID} header{display:flex;justify-content:space-between;align-items:center;padding:10px 12px;background:${provider.themeColor};color:#fff;font-weight:700}
        #${PANEL_ID} main{padding:12px}
        #${PANEL_ID} .subtitle{font-size:11px;text-transform:uppercase;letter-spacing:.08em;opacity:.8}
        #${PANEL_ID} textarea{width:100%;min-height:90px;box-sizing:border-box;resize:vertical;border:1px solid #cdd5cb;border-radius:6px;padding:8px;font:12px/1.35 Consolas,monospace}
        #${PANEL_ID} button{border:0;border-radius:6px;padding:8px 9px;background:${provider.themeColor};color:#fff;cursor:pointer;font-weight:700}
        #${PANEL_ID} button.secondary{background:#eef3ec;color:#334433}
        #${PANEL_ID} button.warning{background:#b7791f}
        #${PANEL_ID} .grid{display:grid;grid-template-columns:1fr 1fr;gap:7px;margin-top:8px}
        #${PREFIX}-current{border:1px solid #e2e8df;border-radius:6px;padding:8px;margin:8px 0;background:#f8faf7}
        #${PREFIX}-status{margin-top:8px;color:#42524b}
      </style>
      <header>
        <div>
          <div>Buena Vida - ${provider.name}</div>
          <div class="subtitle">Modo ${provider.engine}</div>
        </div>
        <span id="${PREFIX}-progress">Sin pedido</span>
      </header>
      <main>
        <textarea id="${PREFIX}-input" placeholder="Producto | Cantidad o pegá JSON del pedido"></textarea>
        <div class="grid">
          <button id="${PREFIX}-save">Guardar pedido</button>
          <button id="${PREFIX}-search">Buscar siguiente</button>
          <button id="${PREFIX}-prepare" class="secondary">Preparar cantidad</button>
          <button id="${PREFIX}-add">Agregar carrito</button>
          <button id="${PREFIX}-catalog" class="secondary">Actualizar catálogo</button>
          <button id="${PREFIX}-confirm">Confirmar equiv.</button>
          <button id="${PREFIX}-prev" class="secondary">Anterior</button>
          <button id="${PREFIX}-next" class="secondary">Siguiente</button>
          <button id="${PREFIX}-pending" class="warning">Marcar pendiente</button>
          <button id="${PREFIX}-export" class="secondary">Copiar resultado</button>
        </div>
        <div id="${PREFIX}-current"></div>
        <button id="${PREFIX}-clear" class="secondary" style="width:100%;margin-top:6px;">Borrar asistente</button>
        <div id="${PREFIX}-status"></div>
      </main>`;

    document.body.appendChild(panel);

    document.querySelector(`#${PREFIX}-save`).addEventListener("click", () => {
      const input = document.querySelector(`#${PREFIX}-input`);
      state.pedido = parsePedido(input.value);
      state.indice = 0;
      state.log = [];
      saveState();
      notify(state.pedido.length ? "Pedido guardado." : "No encontré productos para guardar.");
    });
    document.querySelector(`#${PREFIX}-search`).addEventListener("click", searchCurrentItem);
    document.querySelector(`#${PREFIX}-prepare`).addEventListener("click", prepareQuantity);
    document.querySelector(`#${PREFIX}-add`).addEventListener("click", addToCart);
    document.querySelector(`#${PREFIX}-catalog`).addEventListener("click", updateCatalog);
    document.querySelector(`#${PREFIX}-confirm`).addEventListener("click", confirmEquivalence);
    document.querySelector(`#${PREFIX}-prev`).addEventListener("click", () => move(-1));
    document.querySelector(`#${PREFIX}-next`).addEventListener("click", () => move(1));
    document.querySelector(`#${PREFIX}-pending`).addEventListener("click", markPending);
    document.querySelector(`#${PREFIX}-export`).addEventListener("click", exportLog);
    document.querySelector(`#${PREFIX}-clear`).addEventListener("click", clearAssistant);
    renderStatus();
    scheduleAutoCatalogUpdate();
  }

  buildPanel();
})();
