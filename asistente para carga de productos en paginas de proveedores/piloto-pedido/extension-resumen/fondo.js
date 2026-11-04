// Le pasa al asistente local (esta misma PC) el aviso de "ya lo compre" del recuadro.
// Va por aca y no desde la pagina porque una pagina de internet no puede hablarle a 127.0.0.1.
chrome.runtime.onMessage.addListener(function (msg, _sender, responder) {
  if (!msg || msg.tipo !== "comprado") return false;
  fetch("http://127.0.0.1:8765/api/pedidos/comprado", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(msg),
  })
    .then(function (r) { return r.json(); })
    .then(function (d) { responder({ ok: !!(d && d.ok) }); })
    .catch(function () { responder({ ok: false }); });
  return true; // la respuesta llega despues
});
