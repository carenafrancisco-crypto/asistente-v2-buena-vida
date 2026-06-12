// bv-shared.js - Buena Vida Asistente - utilidades compartidas
// Expone globalThis.BVShared. Ninguna funcion tiene efectos secundarios.
// Cargado por manifest antes de web-unified-content.js.
// web-unified-content.js todavia usa sus propias copias locales (Fase 2b lo resuelve).

(function () {
  "use strict";

  function normalizeText(value) {
    return String(value || "")
      .normalize("NFD")
      .replace(/[̀-ͯ]/g, "")
      .toLowerCase()
      .trim();
  }

  function normalizeProductKey(value) {
    return normalizeText(value)
      .replace(/[^a-z0-9]+/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  function escapeHtml(value) {
    return String(value || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function loadJson(key, fallback) {
    try {
      return JSON.parse(localStorage.getItem(key) || "null") || fallback;
    } catch {
      return fallback;
    }
  }

  // notify es opcional: si se pasa, se llama con el mensaje de error de parseo JSON
  function parsePedido(text, notify) {
    const trimmed = String(text || "").trim();
    if (!trimmed) {
      return [];
    }

    if (trimmed.startsWith("[") || trimmed.startsWith("{")) {
      try {
        const parsed = JSON.parse(trimmed);
        const products = Array.isArray(parsed)
          ? parsed
          : parsed.items || parsed.productos || [];
        return products
          .map((item) => {
            const match = item.match_proveedor || item.match || {};
            return {
              producto:
                item.producto_interno ||
                item.producto ||
                item.descripcion ||
                item.nombre ||
                "",
              cantidad:
                item.cantidad?.texto ||
                item.cantidad ||
                item.cantidad_a_pedir?.texto ||
                item.cantidad_a_pedir ||
                "",
              observaciones: item.observaciones || "",
              codigo_buena_vida: item.sku_interno || item.codigo || "",
              estado: item.estado || "pendiente",
              match_proveedor:
                match && typeof match === "object" ? match : null,
            };
          })
          .filter((item) => item.producto);
      } catch {
        if (typeof notify === "function") {
          notify("No pude leer el JSON pegado.");
        }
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

  globalThis.BVShared = {
    normalizeText,
    normalizeProductKey,
    escapeHtml,
    loadJson,
    parsePedido,
  };
})();
