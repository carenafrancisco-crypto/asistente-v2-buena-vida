(function (root) {
  "use strict";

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

  function normalizeText(value) {
    return String(value || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .trim();
  }

  function simplifySearchText(product) {
    const rawTokens = normalizeText(product)
      .replace(/[^a-z0-9ñ\s]/g, " ")
      .split(/\s+/)
      .filter(Boolean);

    const kept = rawTokens.filter((token) => !STOP_WORDS.has(token) && !/^\d+$/.test(token));
    if (kept.length <= 2) return kept.join(" ") || String(product || "").trim();

    const distinctive = kept.filter((token) => token.length > 2);
    return (distinctive.length ? distinctive : kept).slice(0, 4).join(" ");
  }

  function normalizeUnit(unit) {
    const value = normalizeText(unit);
    if (["kg", "kgs", "kilo", "kilos"].includes(value)) return "kg";
    if (["g", "gr", "grs", "gramo", "gramos"].includes(value)) return "g";
    if (["l", "lt", "lts", "litro", "litros"].includes(value)) return "l";
    if (["ml", "cc"].includes(value)) return "ml";
    if (["u", "un", "uni", "unidad", "unidades"].includes(value)) return "u";
    return "";
  }

  function toBaseAmount(value, unit) {
    if (unit === "kg") return { value, family: "peso" };
    if (unit === "g") return { value: value / 1000, family: "peso" };
    if (unit === "l") return { value, family: "volumen" };
    if (unit === "ml") return { value: value / 1000, family: "volumen" };
    if (unit === "u") return { value, family: "unidad" };
    return null;
  }

  function requestedQuantity(raw) {
    const match = String(raw || "")
      .toLowerCase()
      .match(/([0-9]+(?:[,.][0-9]+)?)\s*([a-z]*)/);
    if (!match) return null;
    return {
      value: Number(match[1].replace(",", ".")),
      unit: normalizeUnit(match[2] || ""),
      text: String(raw || "").trim(),
    };
  }

  function packageSizeFromTitle(title) {
    const text = normalizeText(title);
    const amountPattern = /(?:^|\s|x)([0-9]+(?:[,.][0-9]+)?)\s*(kg|kgs|kilo|kilos|g|gr|grs|l|lt|lts|litro|litros|ml|cc)\b/g;
    const amounts = [];
    let match;
    while ((match = amountPattern.exec(text))) {
      const value = Number(match[1].replace(",", "."));
      const unit = normalizeUnit(match[2]);
      const base = toBaseAmount(value, unit);
      if (base) amounts.push(base);
    }
    if (!amounts.length) return null;

    const unitsMatch = text.match(/x\s*([0-9]+)\s*(u|un|unidad|unidades)\b/);
    const multiplier = unitsMatch ? Number(unitsMatch[1]) : 1;
    const selected = amounts[0];
    return {
      value: selected.value * multiplier,
      family: selected.family,
      multiplier,
      title,
    };
  }

  function quantityForProviderInput(options) {
    const requestedText = options?.requestedText || "";
    const currentTitle = options?.currentTitle || "";
    const learnedValue = options?.learnedValue;

    const requested = requestedQuantity(requestedText);
    if (!requested || !Number.isFinite(requested.value)) {
      return { ok: false, message: `No pude interpretar: ${requestedText}` };
    }

    const packageSize = packageSizeFromTitle(currentTitle);
    if (!requested.unit) {
      if (packageSize?.multiplier > 1) {
        const rawUnits = requested.value / packageSize.multiplier;
        const units = Math.max(1, Math.round(rawUnits));
        const exact = Math.abs(rawUnits - units) < 0.001;
        const chosenValue = learnedValue || units;
        return {
          ok: true,
          value: String(chosenValue),
          exact,
          requested,
          packageSize,
          packageTitle: packageSize.title,
          requiresConfirmation: !exact && !learnedValue,
          message: learnedValue
            ? `Cantidad aprendida: ${requested.text} unidad(es) / pack x ${packageSize.multiplier}u = ${learnedValue} pack(s).`
            : `Cantidad convertida: ${requested.text} unidad(es) / pack x ${packageSize.multiplier}u = ${units} pack(s).`,
        };
      }
      return {
        ok: true,
        value: String(requested.value),
        exact: true,
        requested,
        packageSize,
        requiresConfirmation: false,
        message: `Cantidad preparada: ${requested.value}`,
      };
    }

    const requestedBase = toBaseAmount(requested.value, requested.unit);
    if (!requestedBase || !packageSize || requestedBase.family !== packageSize.family || !packageSize.value) {
      return {
        ok: false,
        message: `El pedido dice ${requested.text}. No pude convertirlo a unidades de esta presentacion. Revisar manualmente.`,
      };
    }

    const rawUnits = requestedBase.value / packageSize.value;
    const units = Math.max(1, Math.round(rawUnits));
    const exact = Math.abs(rawUnits - units) < 0.001;
    const chosenValue = learnedValue || units;
    return {
      ok: true,
      value: String(chosenValue),
      exact,
      requested,
      packageSize,
      packageTitle: packageSize.title,
      requiresConfirmation: !exact && !learnedValue,
      message: learnedValue
        ? `Cantidad aprendida: ${requested.text} / presentacion ${packageSize.title} = ${learnedValue} unidad(es).`
        : `Cantidad convertida: ${requested.text} / presentacion ${packageSize.title} = ${units} unidad(es).`,
    };
  }

  const api = {
    normalizeText,
    simplifySearchText,
    normalizeUnit,
    toBaseAmount,
    requestedQuantity,
    packageSizeFromTitle,
    quantityForProviderInput,
  };

  root.BVPepinoShared = api;
  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
