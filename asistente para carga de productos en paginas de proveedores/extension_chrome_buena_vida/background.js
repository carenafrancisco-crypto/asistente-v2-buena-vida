const PORT_CANDIDATES = [8765, 8766, 8767, 8768, 8769, 8770, 8771, 8772, 8773, 8774];
const BASE_PATHS = [
  ...PORT_CANDIDATES.map((port) => `http://127.0.0.1:${port}`),
  "http://127.0.0.1",
];

async function discoverBaseUrl() {
  for (const baseUrl of BASE_PATHS) {
    try {
      const response = await fetch(`${baseUrl}/api/health`, { cache: "no-store" });
      if (!response.ok) continue;
      const payload = await response.json();
      if (payload?.ok) {
        return baseUrl;
      }
    } catch {
      // seguir buscando
    }
  }
  throw new Error("No encontre el servidor local Buena Vida.");
}

async function apiFetch(path, options = {}) {
  const baseUrl = await discoverBaseUrl();
  const response = await fetch(`${baseUrl}${path}`, options);
  const payload = await response.json().catch(() => ({}));
  return { response, payload, baseUrl };
}

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (sender.id && sender.id !== chrome.runtime.id) {
    sendResponse({ ok: false, error: "Sender invalido." });
    return false;
  }

  if (!message || !message.type) {
    return false;
  }

  if (message.type === "BV_GET_CURRENT_ORDER") {
    apiFetch("/api/current-order", { cache: "no-store" })
      .then(({ response, payload, baseUrl }) => {
        sendResponse({ ok: response.ok && payload.ok !== false, payload, baseUrl });
      })
      .catch((error) => {
        sendResponse({ ok: false, error: error.message });
      });
    return true;
  }

  if (message.type === "BV_PARSE_XLSX") {
    const filename = encodeURIComponent(message.filename || "pedido.xlsx");
    const body = Array.isArray(message.bytes) ? new Uint8Array(message.bytes) : message.bytes;
    apiFetch(`/api/parse-xlsx?filename=${filename}`, {
      method: "POST",
      headers: { "Content-Type": "application/octet-stream" },
      body,
    })
      .then(({ response, payload, baseUrl }) => {
        sendResponse({ ok: response.ok && payload.ok !== false, payload, baseUrl });
      })
      .catch((error) => {
        sendResponse({ ok: false, error: error.message });
      });
    return true;
  }

  if (message.type === "BV_GET_HEALTH") {
    apiFetch("/api/health", { cache: "no-store" })
      .then(({ response, payload, baseUrl }) => {
        sendResponse({ ok: response.ok && payload.ok !== false, payload, baseUrl });
      })
      .catch((error) => {
        sendResponse({ ok: false, error: error.message });
      });
    return true;
  }

  if (message.type === "BV_SAVE_PEPINO_CATALOG") {
    apiFetch("/api/catalog/pepino/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ productos: message.productos || [] }),
    })
      .then(({ response, payload, baseUrl }) => {
        sendResponse({ ok: response.ok && payload.ok !== false, payload, baseUrl });
      })
      .catch((error) => {
        sendResponse({ ok: false, error: error.message });
      });
    return true;
  }

  if (message.type === "BV_GET_CATALOG") {
    const provider = encodeURIComponent(message.provider || "pepino");
    apiFetch(`/api/catalog?provider=${provider}`, { cache: "no-store" })
      .then(({ response, payload, baseUrl }) => {
        sendResponse({ ok: response.ok && payload.ok !== false, payload, baseUrl });
      })
      .catch((error) => {
        sendResponse({ ok: false, error: error.message });
      });
    return true;
  }

  if (message.type === "BV_GET_DUX_CATALOG") {
    apiFetch("/api/catalog/dux", { cache: "no-store" })
      .then(({ response, payload, baseUrl }) => {
        sendResponse({ ok: response.ok && payload.ok !== false, payload, baseUrl });
      })
      .catch((error) => {
        sendResponse({ ok: false, error: error.message });
      });
    return true;
  }

  if (message.type === "BV_REFRESH_DUX_CATALOG") {
    apiFetch("/api/catalog/dux/refresh", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}",
    })
      .then(({ response, payload, baseUrl }) => {
        sendResponse({ ok: response.ok && payload.ok !== false, payload, baseUrl });
      })
      .catch((error) => {
        sendResponse({ ok: false, error: error.message });
      });
    return true;
  }

  if (message.type === "BV_SAVE_CATALOG") {
    apiFetch("/api/catalog/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        provider: message.provider || "",
        productos: message.productos || [],
      }),
    })
      .then(({ response, payload, baseUrl }) => {
        sendResponse({ ok: response.ok && payload.ok !== false, payload, baseUrl });
      })
      .catch((error) => {
        sendResponse({ ok: false, error: error.message });
      });
    return true;
  }

  if (message.type === "BV_SAVE_EQUIVALENCE") {
    apiFetch("/api/equivalences/save", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(message.equivalencia || {}),
    })
      .then(({ response, payload, baseUrl }) => {
        sendResponse({ ok: response.ok && payload.ok !== false, payload, baseUrl });
      })
      .catch((error) => {
        sendResponse({ ok: false, error: error.message });
      });
    return true;
  }

  if (message.type === "BV_UNDO_EQUIVALENCE") {
    apiFetch("/api/equivalences/undo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(message.undo || {}),
    })
      .then(({ response, payload, baseUrl }) => {
        sendResponse({ ok: response.ok && payload.ok !== false, payload, baseUrl });
      })
      .catch((error) => {
        sendResponse({ ok: false, error: error.message });
      });
    return true;
  }

  if (message.type === "BV_AI_SUGGEST_EQUIVALENCE") {
    apiFetch("/api/ai/suggest-equivalence", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ item: message.item || {} }),
    })
      .then(({ response, payload, baseUrl }) => {
        sendResponse({ ok: response.ok && payload.ok !== false, payload, baseUrl });
      })
      .catch((error) => {
        sendResponse({ ok: false, error: error.message });
      });
    return true;
  }

  if (message.type === "BV_GET") {
    apiFetch(message.path, { cache: "no-store" })
      .then(({ response, payload }) => {
        sendResponse({ ok: response.ok && payload?.ok !== false, payload });
      })
      .catch((error) => sendResponse({ ok: false, error: error.message }));
    return true;
  }

  if (message.type === "BV_DECIDE_QUANTITY") {
    apiFetch("/api/match/decide-quantity", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        item_producto: message.item_producto || "",
        item_cantidad: message.item_cantidad || "",
        candidate_nombre: message.candidate_nombre || "",
        stock_max: message.stock_max || 0,
      }),
    })
      .then(({ response, payload, baseUrl }) => {
        sendResponse({ ok: response.ok && payload.ok !== false, payload, baseUrl });
      })
      .catch((error) => {
        sendResponse({ ok: false, error: error.message });
      });
    return true;
  }

  if (message.type === "BV_BATCH_SUGGEST") {
    apiFetch("/api/match/batch-suggest", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        proveedor_id: message.proveedor_id || "",
        items: message.items || [],
        use_ia: message.use_ia !== false,
      }),
    })
      .then(({ response, payload }) => sendResponse({ ok: response.ok && payload?.ok !== false, payload }))
      .catch((error) => sendResponse({ ok: false, error: error.message }));
    return true;
  }

  if (message.type === "BV_BATCH_SOMBRA") {
    apiFetch(`/api/match/batch-sombra?proveedor=${encodeURIComponent(message.proveedor_id || "")}`, { cache: "no-store" })
      .then(({ response, payload }) => sendResponse({ ok: response.ok && payload?.ok !== false, payload }))
      .catch((error) => sendResponse({ ok: false, error: error.message }));
    return true;
  }

  if (message.type === "BV_DUX_PRODUCTS_BY_PROVIDER") {
    apiFetch(`/api/dux/products-by-provider?proveedor=${encodeURIComponent(message.proveedor_id || "")}`, { cache: "no-store" })
      .then(({ response, payload }) => sendResponse({ ok: response.ok && payload?.ok !== false, payload }))
      .catch((error) => sendResponse({ ok: false, error: error.message }));
    return true;
  }

  if (message.type === "BV_LOOKUP_SKU") {
    const provQ = encodeURIComponent(message.proveedor_id || "");
    const skuQ = encodeURIComponent(message.sku || "");
    apiFetch(`/api/catalog/lookup-sku?proveedor=${provQ}&sku=${skuQ}`, { cache: "no-store" })
      .then(({ response, payload }) => sendResponse({ ok: response.ok && payload?.ok !== false, payload }))
      .catch((error) => sendResponse({ ok: false, error: error.message }));
    return true;
  }

  if (message.type === "BV_ASSIGN_MANUAL") {
    apiFetch("/api/equivalences/assign-manual", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        proveedor_id: message.proveedor_id || "",
        producto_buena_vida: message.producto_buena_vida || "",
        codigo_buena_vida: message.codigo_buena_vida || "",
        sku_proveedor: message.sku_proveedor || "",
        nombre_proveedor_override: message.nombre_proveedor_override || "",
        url_proveedor_override: message.url_proveedor_override || "",
      }),
    })
      .then(({ response, payload }) => sendResponse({ ok: response.ok && payload?.ok !== false, payload }))
      .catch((error) => sendResponse({ ok: false, error: error.message }));
    return true;
  }

  if (message.type === "BV_CLEAR_SOMBRA") {
    apiFetch("/api/match/clear-sombra", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ proveedor_id: message.proveedor_id || "" }),
    })
      .then(({ response, payload }) => sendResponse({ ok: response.ok && payload?.ok !== false, payload }))
      .catch((error) => sendResponse({ ok: false, error: error.message }));
    return true;
  }

  if (message.type === "BV_CONFIRM_BATCH") {
    apiFetch("/api/equivalences/confirm-batch", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        proveedor_id: message.proveedor_id || "",
        decisiones: message.decisiones || [],
      }),
    })
      .then(({ response, payload }) => sendResponse({ ok: response.ok && payload?.ok !== false, payload }))
      .catch((error) => sendResponse({ ok: false, error: error.message }));
    return true;
  }

  if (message.type === "BV_AI_AUDIT_CART") {
    apiFetch("/api/ai/audit-cart", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        items: message.items || [],
        provider: message.provider || "",
        proveedor: message.proveedor || "",
      }),
    })
      .then(({ response, payload, baseUrl }) => {
        sendResponse({ ok: response.ok && payload.ok !== false, payload, baseUrl });
      })
      .catch((error) => {
        sendResponse({ ok: false, error: error.message });
      });
    return true;
  }

  return false;
});

chrome.action?.onClicked.addListener((tab) => {
  if (!tab?.id) {
    return;
  }
  chrome.tabs.sendMessage(tab.id, { type: "BV_TOGGLE_PANEL" }).catch(() => {});
});
