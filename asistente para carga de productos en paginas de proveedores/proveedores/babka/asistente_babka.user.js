// ==UserScript==
// @name         Buena Vida - Asistente Babka
// @namespace    buena-vida
// @version      0.1.0
// @description  Asistente asistido para armar carrito en Distribuidora Babka. La compra final queda a cargo de Tati.
// @match        https://www.babkadistribuidora.com.ar/*
// @match        https://babkadistribuidora.com.ar/*
// @grant        none
// ==/UserScript==

(function () {
  "use strict";

  const STORAGE_KEY = "buenaVidaBabkaPedido";
  const INDEX_KEY = "buenaVidaBabkaIndice";
  const LOG_KEY = "buenaVidaBabkaLog";

  const state = {
    pedido: loadJson(STORAGE_KEY, []),
    indice: Number(localStorage.getItem(INDEX_KEY) || 0),
    log: loadJson(LOG_KEY, []),
  };

  function loadJson(key, fallback) {
    try {
      return JSON.parse(localStorage.getItem(key) || "null") || fallback;
    } catch {
      return fallback;
    }
  }

  function saveState() {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state.pedido));
    localStorage.setItem(INDEX_KEY, String(state.indice));
    localStorage.setItem(LOG_KEY, JSON.stringify(state.log));
    renderStatus();
  }

  function normalizeText(value) {
    return String(value || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .trim();
  }

  function parsePedido(text) {
    const trimmed = text.trim();
    if (!trimmed) return [];

    if (trimmed.startsWith("[") || trimmed.startsWith("{")) {
      const parsed = JSON.parse(trimmed);
      const products = Array.isArray(parsed) ? parsed : parsed.items || parsed.productos || [];
      return products.map((item) => ({
        producto: item.producto_interno || item.producto || item.descripcion || item.nombre || "",
        cantidad: item.cantidad?.texto || item.cantidad || item.cantidad_a_pedir?.texto || item.cantidad_a_pedir || "",
        observaciones: item.observaciones || "",
        estado: item.estado || "pendiente",
      }));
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
    if (!match) return "";
    return match[1].replace(",", ".");
  }

  function findSearchInput() {
    return (
      document.querySelector('input[name="search"]') ||
      document.querySelector(".oe_search_box") ||
      document.querySelector('input[type="search"]')
    );
  }

  function searchCurrentItem() {
    const item = currentItem();
    if (!item) return notify("No hay producto pendiente.");

    const input = findSearchInput();
    if (!input) return notify("No encontre la barra de busqueda en esta pagina.");

    input.focus();
    input.value = item.producto;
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

  function findQuantityInput() {
    return (
      document.querySelector("input.js_quantity") ||
      document.querySelector("input.quantity") ||
      document.querySelector("input[name='add_qty']") ||
      document.querySelector("input[type='number']")
    );
  }

  function findAddButton() {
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
      const found = candidates.find((node) => normalizeText(node.textContent).includes("agregar") || normalizeText(node.textContent).includes("anadir"));
      if (found) return found;
    }
    return null;
  }

  function prepareQuantity() {
    const item = currentItem();
    if (!item) return notify("No hay producto pendiente.");

    const input = findQuantityInput();
    if (!input) return notify("No encontre campo de cantidad. Puede ser que el producto este agotado.");

    const qty = quantityNumber(item.cantidad);
    if (!qty) return notify(`No pude interpretar la cantidad: ${item.cantidad}`);

    input.focus();
    input.value = qty;
    input.dispatchEvent(new Event("input", { bubbles: true }));
    input.dispatchEvent(new Event("change", { bubbles: true }));
    notify(`Cantidad preparada: ${qty}`);
  }

  function addToCart() {
    const item = currentItem();
    if (!item) return notify("No hay producto pendiente.");

    prepareQuantity();
    const button = findAddButton();
    if (!button) return notify("No encontre el boton Agregar al carrito.");

    state.log.push({
      fecha: new Date().toISOString(),
      accion: "agregar_al_carrito",
      producto_pedido: item.producto,
      cantidad: item.cantidad,
      pagina: location.href,
      titulo_pagina: document.title,
    });
    item.estado = "cargado";
    item.url_cargada = location.href;
    saveState();
    button.click();
  }

  function markOutOfStock() {
    const item = currentItem();
    if (!item) return;

    item.estado = "agotado_o_no_cargado";
    item.url_revision = location.href;
    state.log.push({
      fecha: new Date().toISOString(),
      accion: "marcar_pendiente",
      producto_pedido: item.producto,
      cantidad: item.cantidad,
      pagina: location.href,
      titulo_pagina: document.title,
    });
    state.indice += 1;
    saveState();
  }

  function nextItem() {
    if (state.indice < state.pedido.length - 1) {
      state.indice += 1;
      saveState();
    }
  }

  function previousItem() {
    if (state.indice > 0) {
      state.indice -= 1;
      saveState();
    }
  }

  function exportLog() {
    const payload = {
      proveedor: "BABKA",
      fecha: new Date().toISOString(),
      pedido: state.pedido,
      log: state.log,
    };
    navigator.clipboard
      ?.writeText(JSON.stringify(payload, null, 2))
      .then(() => notify("Resultado copiado al portapapeles."))
      .catch(() => prompt("Copiar resultado:", JSON.stringify(payload, null, 2)));
  }

  function clearAssistant() {
    if (!confirm("Borrar pedido y registro del asistente Babka?")) return;
    state.pedido = [];
    state.indice = 0;
    state.log = [];
    saveState();
  }

  function notify(message) {
    const status = document.querySelector("#bv-babka-status");
    if (status) status.textContent = message;
  }

  function renderStatus() {
    const current = currentItem();
    const status = document.querySelector("#bv-babka-status");
    const currentBox = document.querySelector("#bv-babka-current");
    const progress = document.querySelector("#bv-babka-progress");
    if (!status || !currentBox || !progress) return;

    progress.textContent = state.pedido.length ? `${state.indice + 1} / ${state.pedido.length}` : "Sin pedido";
    currentBox.innerHTML = current
      ? `<strong>${escapeHtml(current.producto)}</strong><br><span>${escapeHtml(current.cantidad || "sin cantidad")}</span><br><small>${escapeHtml(current.estado || "pendiente")}</small>`
      : "Pega un pedido para empezar.";
  }

  function escapeHtml(value) {
    return String(value || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function buildPanel() {
    if (document.querySelector("#bv-babka-panel")) return;

    const panel = document.createElement("section");
    panel.id = "bv-babka-panel";
    panel.innerHTML = `
      <style>
        #bv-babka-panel {
          position: fixed;
          right: 18px;
          bottom: 18px;
          z-index: 2147483647;
          width: 340px;
          max-height: 78vh;
          overflow: auto;
          background: #ffffff;
          color: #1f2933;
          border: 1px solid #c9d6c5;
          box-shadow: 0 18px 44px rgba(0, 0, 0, 0.18);
          border-radius: 8px;
          font: 13px/1.4 Arial, sans-serif;
        }
        #bv-babka-panel header {
          display: flex;
          justify-content: space-between;
          align-items: center;
          gap: 8px;
          padding: 10px 12px;
          background: #789270;
          color: #fff;
          font-weight: 700;
        }
        #bv-babka-panel main {
          padding: 12px;
        }
        #bv-babka-panel textarea {
          width: 100%;
          min-height: 90px;
          box-sizing: border-box;
          resize: vertical;
          border: 1px solid #cdd5cb;
          border-radius: 6px;
          padding: 8px;
          font: 12px/1.35 Consolas, monospace;
        }
        #bv-babka-panel button {
          border: 0;
          border-radius: 6px;
          padding: 8px 9px;
          background: #789270;
          color: #fff;
          cursor: pointer;
          font-weight: 700;
        }
        #bv-babka-panel button.secondary {
          background: #eef3ec;
          color: #334433;
        }
        #bv-babka-panel button.warning {
          background: #b7791f;
        }
        #bv-babka-panel .grid {
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 7px;
          margin-top: 8px;
        }
        #bv-babka-current {
          border: 1px solid #e2e8df;
          border-radius: 6px;
          padding: 8px;
          margin: 8px 0;
          background: #f8faf7;
        }
        #bv-babka-status {
          min-height: 18px;
          margin-top: 8px;
          color: #4a6047;
        }
      </style>
      <header>
        <span>Buena Vida - Babka</span>
        <span id="bv-babka-progress">Sin pedido</span>
      </header>
      <main>
        <textarea id="bv-babka-input" placeholder="Producto | Cantidad&#10;LENTEJAS | 7 kg&#10;ARANDANOS ROJOS | 2.5 kg"></textarea>
        <div class="grid">
          <button id="bv-babka-save">Guardar pedido</button>
          <button id="bv-babka-search">Buscar siguiente</button>
          <button id="bv-babka-prepare" class="secondary">Preparar cantidad</button>
          <button id="bv-babka-add">Agregar carrito</button>
          <button id="bv-babka-prev" class="secondary">Anterior</button>
          <button id="bv-babka-next" class="secondary">Siguiente</button>
          <button id="bv-babka-stock" class="warning">Marcar pendiente</button>
          <button id="bv-babka-export" class="secondary">Copiar resultado</button>
        </div>
        <div id="bv-babka-current"></div>
        <button id="bv-babka-clear" class="secondary" style="width:100%; margin-top: 6px;">Borrar asistente</button>
        <div id="bv-babka-status"></div>
      </main>
    `;

    document.body.appendChild(panel);
    document.querySelector("#bv-babka-save").addEventListener("click", () => {
      const text = document.querySelector("#bv-babka-input").value;
      state.pedido = parsePedido(text);
      state.indice = 0;
      state.log = [];
      saveState();
      notify(`Pedido guardado: ${state.pedido.length} productos.`);
    });
    document.querySelector("#bv-babka-search").addEventListener("click", searchCurrentItem);
    document.querySelector("#bv-babka-prepare").addEventListener("click", prepareQuantity);
    document.querySelector("#bv-babka-add").addEventListener("click", addToCart);
    document.querySelector("#bv-babka-stock").addEventListener("click", markOutOfStock);
    document.querySelector("#bv-babka-next").addEventListener("click", nextItem);
    document.querySelector("#bv-babka-prev").addEventListener("click", previousItem);
    document.querySelector("#bv-babka-export").addEventListener("click", exportLog);
    document.querySelector("#bv-babka-clear").addEventListener("click", clearAssistant);

    renderStatus();
  }

  buildPanel();
})();
