(function () {
  "use strict";

  const STORAGE_KEY = "buena-vida-asistente.devReminders";
  const IDB_NAME = "buena-vida-asistente-dev";
  const IDB_STORE = "kv";
  const IDB_KEY = "remindersFileHandle";

  const icons = {
    note: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 3H5a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V9Z"/><path d="M15 3v6h6"/><path d="M8 13h8"/><path d="M8 17h5"/></svg>',
    down: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m6 9 6 6 6-6"/></svg>',
    connect: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5Z"/><path d="M14 2v6h6"/><path d="M12 18v-6"/><path d="m9 15 3-3 3 3"/></svg>',
    download: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/></svg>',
    trash: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M3 6h18"/><path d="M8 6V4h8v2"/><path d="m19 6-1 14H6L5 6"/><path d="M10 11v5"/><path d="M14 11v5"/></svg>',
  };

  let open = false;
  let list = loadReminders();
  let fileHandle = null;
  let syncing = false;
  let syncError = false;

  function loadReminders() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return [];
      const parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : [];
    } catch {
      return [];
    }
  }

  function saveReminders(next) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  }

  function fmtDate(iso) {
    return new Date(iso).toLocaleString("es-AR", {
      day: "2-digit",
      month: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  function idbOpen() {
    return new Promise((resolve, reject) => {
      const req = indexedDB.open(IDB_NAME, 1);
      req.onupgradeneeded = () => req.result.createObjectStore(IDB_STORE);
      req.onsuccess = () => resolve(req.result);
      req.onerror = () => reject(req.error);
    });
  }

  async function idbGet(key) {
    const db = await idbOpen();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_STORE, "readonly");
      const req = tx.objectStore(IDB_STORE).get(key);
      req.onsuccess = () => resolve(req.result ?? null);
      req.onerror = () => reject(req.error);
    });
  }

  async function idbSet(key, value) {
    const db = await idbOpen();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_STORE, "readwrite");
      tx.objectStore(IDB_STORE).put(value, key);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  }

  async function idbDel(key) {
    const db = await idbOpen();
    return new Promise((resolve, reject) => {
      const tx = db.transaction(IDB_STORE, "readwrite");
      tx.objectStore(IDB_STORE).delete(key);
      tx.oncomplete = () => resolve();
      tx.onerror = () => reject(tx.error);
    });
  }

  async function writeReminders(handle, next) {
    const permission = await handle.queryPermission?.({ mode: "readwrite" });
    if (permission !== "granted") {
      const requested = await handle.requestPermission?.({ mode: "readwrite" });
      if (requested !== "granted") throw new Error("permission denied");
    }
    const writable = await handle.createWritable();
    await writable.write(JSON.stringify(next, null, 2));
    await writable.close();
  }

  async function syncToFile(next) {
    if (!fileHandle) return;
    syncing = true;
    syncError = false;
    render();
    try {
      await writeReminders(fileHandle, next);
    } catch {
      syncError = true;
    } finally {
      syncing = false;
      render();
    }
  }

  async function connectFile() {
    if (!window.showSaveFilePicker) {
      alert("Tu navegador no soporta File System Access. Usa Chrome/Edge.");
      return;
    }
    try {
      const handle = await window.showSaveFilePicker({
        suggestedName: "dev-reminders.json",
        types: [{ description: "JSON", accept: { "application/json": [".json"] } }],
      });
      await idbSet(IDB_KEY, handle);
      fileHandle = handle;
      await writeReminders(handle, list);
      syncError = false;
      render();
    } catch {
      // Igual que TENDREL: cancelar el selector no muestra error.
    }
  }

  async function disconnectFile() {
    await idbDel(IDB_KEY);
    fileHandle = null;
    syncError = false;
    render();
  }

  function downloadJson() {
    const blob = new Blob([JSON.stringify(list, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "dev-reminders.json";
    link.click();
    URL.revokeObjectURL(url);
  }

  function addReminder() {
    const textarea = document.querySelector("#dev-reminders-text");
    const trimmed = textarea?.value.trim() || "";
    if (!trimmed) return;
    const next = {
      id: crypto.randomUUID(),
      text: trimmed,
      createdAt: new Date().toISOString(),
    };
    list = [next, ...list];
    saveReminders(list);
    render();
    syncToFile(list);
  }

  function removeReminder(id) {
    list = list.filter((reminder) => reminder.id !== id);
    saveReminders(list);
    render();
    syncToFile(list);
  }

  function escapeHtml(value) {
    return String(value || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/\"/g, "&quot;")
      .replace(/'/g, "&#039;");
  }

  function syncMarkup() {
    if (fileHandle) {
      const state = syncing ? "syncing" : syncError ? "error" : "ready";
      const label = syncing
        ? "guardando..."
        : syncError
          ? "error de sync (click para reintentar)"
          : `sync ON - ${escapeHtml(fileHandle.name)}`;
      return `
        <span class="dev-reminders-sync-dot is-${state}"></span>
        <span class="dev-reminders-sync-label">${label}</span>
        <button type="button" class="dev-reminders-sync-link" data-action="${syncError ? "retry" : "disconnect"}">
          ${syncError ? "reintentar" : "desconectar"}
        </button>`;
    }
    return `
      <span class="dev-reminders-sync-dot"></span>
      <span class="dev-reminders-sync-label">sin sync</span>
      <button type="button" class="dev-reminders-connect" data-action="connect" title="Sincronizar con archivo dev-reminders.json">
        ${icons.connect}<span>conectar</span>
      </button>
      <button type="button" class="dev-reminders-icon-button" data-action="download" title="Descargar JSON">
        ${icons.download}
      </button>`;
  }

  function listMarkup() {
    if (!list.length) {
      return '<p class="dev-reminders-empty">Sin notitas todavia.</p>';
    }
    return `<ul class="dev-reminders-list">${list.map((reminder) => `
      <li class="dev-reminders-item" data-reminder-id="${escapeHtml(reminder.id)}">
        <div class="dev-reminders-item-row">
          <p>${escapeHtml(reminder.text)}</p>
          <button type="button" class="dev-reminders-delete" data-action="remove" data-reminder-id="${escapeHtml(reminder.id)}" title="Borrar">
            ${icons.trash}
          </button>
        </div>
        <time datetime="${escapeHtml(reminder.createdAt)}">${escapeHtml(fmtDate(reminder.createdAt))}</time>
      </li>`).join("")}</ul>`;
  }

  function render() {
    let root = document.querySelector("#dev-reminders-root");
    if (!root) {
      root = document.createElement("div");
      root.id = "dev-reminders-root";
      document.body.appendChild(root);
    }

    if (!open) {
      root.innerHTML = `
        <button type="button" class="dev-reminders-fab" data-action="open" title="Notitas para agentes" aria-label="Abrir notitas para agentes">
          ${icons.note}
          ${list.length ? `<span class="dev-reminders-count">${list.length}</span>` : ""}
        </button>`;
      bindEvents(root);
      return;
    }

    root.innerHTML = `
      <section class="dev-reminders-panel" aria-label="Notitas para agentes">
        <header>
          <div>${icons.note}<strong>Notitas para agentes</strong></div>
          <button type="button" class="dev-reminders-collapse" data-action="close" title="Contraer" aria-label="Contraer notitas">
            ${icons.down}
          </button>
        </header>
        <div class="dev-reminders-sync">${syncMarkup()}</div>
        <div class="dev-reminders-compose">
          <textarea id="dev-reminders-text" placeholder="Escribi una duda, pendiente, idea..." rows="3"></textarea>
          <div>
            <small>Ctrl+Enter para guardar</small>
            <button type="button" class="dev-reminders-save" data-action="add" disabled>Guardar</button>
          </div>
        </div>
        <div class="dev-reminders-items">${listMarkup()}</div>
      </section>`;
    bindEvents(root);
    requestAnimationFrame(() => document.querySelector("#dev-reminders-text")?.focus());
  }

  function bindEvents(root) {
    root.querySelectorAll("[data-action]").forEach((button) => {
      button.addEventListener("click", () => {
        const action = button.dataset.action;
        if (action === "open") {
          open = true;
          render();
        } else if (action === "close") {
          open = false;
          render();
        } else if (action === "add") {
          addReminder();
        } else if (action === "remove") {
          removeReminder(button.dataset.reminderId);
        } else if (action === "connect") {
          connectFile();
        } else if (action === "download") {
          downloadJson();
        } else if (action === "disconnect") {
          disconnectFile();
        } else if (action === "retry") {
          syncToFile(list);
        }
      });
    });

    const textarea = root.querySelector("#dev-reminders-text");
    const saveButton = root.querySelector(".dev-reminders-save");
    if (textarea && saveButton) {
      textarea.addEventListener("input", () => {
        saveButton.disabled = !textarea.value.trim();
      });
      textarea.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && (event.ctrlKey || event.metaKey)) {
          event.preventDefault();
          addReminder();
        }
      });
    }
  }

  idbGet(IDB_KEY)
    .then((handle) => {
      if (handle) {
        fileHandle = handle;
        render();
      }
    })
    .catch(() => {});

  render();
})();
