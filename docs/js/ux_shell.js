/**
 * Capa de experiencia de usuario
 * Sistema de Información Financiera de Chile
 *
 * Responsabilidades, todas de interfaz:
 *   1. Abrir Información al entrar por la URL raíz y respetar los enlaces #sql=.
 *   2. Avisos breves (toasts) para acciones que hoy sólo dejaban un mensaje perdido.
 *   3. Reflejar el estado del motor DuckDB en la pestaña "Consultas SQL".
 *   4. Puente hacia la pestaña "Descargas": cualquier vista del sistema puede
 *      pedir que se abra con su tabla ya seleccionada.
 *   5. Atajos de teclado: Alt+1..7 cambia de pestaña, "/" enfoca la búsqueda.
 *
 * No consulta datos, no publica nada y no modifica los pipelines.
 */
(function () {
  "use strict";

  let toastHost = null;

  // La URL raíz es la portada, incluso si el visitante dejó abierto el Mapa u
  // otra pestaña en una visita anterior. Los enlaces #sql= sí son rutas compartidas.
  function initialTab() {
    if (window.location.hash && window.location.hash.indexOf("#sql=") === 0) return "sql";
    return "info";
  }

  function toast(message, kind, duration) {
    if (!message) return;
    if (!toastHost) {
      toastHost = document.createElement("div");
      toastHost.className = "toast-host";
      toastHost.setAttribute("role", "status");
      toastHost.setAttribute("aria-live", "polite");
      document.body.appendChild(toastHost);
    }
    const item = document.createElement("div");
    item.className = "toast toast-" + (kind || "info");
    item.textContent = message;
    toastHost.appendChild(item);
    setTimeout(() => {
      item.classList.add("toast-out");
      setTimeout(() => item.remove(), 250);
    }, duration || 2600);
  }

  function initEngineStatus() {
    const alert = document.getElementById("sql-engine-alert");
    const errorEl = document.getElementById("sql-engine-error");
    const envEl = document.getElementById("sql-engine-env");
    const retryBtn = document.getElementById("btn-engine-retry");
    const downloadsBtn = document.getElementById("btn-engine-downloads");
    const copyBtn = document.getElementById("btn-engine-copy");
    const badge = document.getElementById("engine-badge");

    // El badge del encabezado también es un botón: al hacer clic lleva al
    // diagnóstico completo, en la pestaña de consultas.
    if (badge) {
      badge.addEventListener("click", () => {
        const client = window.DuckDBClient;
        if (client && !client.initPromise && typeof client.ensureStarted === "function") {
          // El motor arranca bajo demanda: este clic es una petición explícita.
          if (typeof window.switchMainTab === "function") window.switchMainTab("sql");
          client.ensureStarted();
          toast("Cargando DuckDB-Wasm… (wasm de 3,8 MB, sólo esta vez)", "info");
          return;
        }
        if (client && client.engineAvailable) {
          if (typeof window.switchMainTab === "function") window.switchMainTab("sql");
          toast("Motor DuckDB activo: " + (client.engineSourceLabel || client.engineSource), "ok");
          return;
        }
        if (typeof window.switchMainTab === "function") window.switchMainTab("sql");
        if (alert && !alert.hidden && typeof alert.scrollIntoView === "function") {
          alert.scrollIntoView({ block: "nearest" });
        }
      });
    }

    if (downloadsBtn) {
      downloadsBtn.addEventListener("click", () => {
        if (typeof window.switchMainTab === "function") window.switchMainTab("downloads");
        const downloadsTab = document.getElementById("tab-btn-downloads");
        if (downloadsTab && typeof downloadsTab.focus === "function") downloadsTab.focus();
      });
    }

    if (retryBtn) {
      retryBtn.addEventListener("click", async () => {
        if (!window.DuckDBClient || !window.DuckDBClient.retry) return;
        retryBtn.disabled = true;
        const original = retryBtn.textContent;
        retryBtn.textContent = "Reintentando…";
        try {
          await window.DuckDBClient.retry();
        } finally {
          retryBtn.disabled = false;
          retryBtn.textContent = original;
        }
      });
    }

    if (copyBtn) {
      copyBtn.addEventListener("click", async () => {
        const client = window.DuckDBClient;
        const informe = (client && client.buildDiagnostics) ? client.buildDiagnostics() : "Sin diagnóstico disponible.";
        try {
          await navigator.clipboard.writeText(informe);
          toast("Diagnóstico copiado al portapapeles", "ok");
        } catch (err) {
          // Sin permiso de portapapeles, se deja el informe en la consola.
          console.log(informe);
          toast("No se pudo copiar automáticamente: el informe quedó en la consola", "info");
        }
      });
    }

    window.addEventListener("duckdb-ready", (event) => {
      const detail = (event && event.detail) || {};
      const dot = document.getElementById("sql-engine-dot");
      const hint = document.getElementById("sql-engine-hint");

      if (dot) {
        dot.classList.toggle("ready", Boolean(detail.available));
        dot.classList.toggle("failed", !detail.available);
        dot.title = detail.available
          ? `DuckDB-Wasm operativo (${detail.sourceLabel || "motor cargado"})`
          : "DuckDB-Wasm no disponible: " + (detail.error || "error desconocido");
      }

      if (hint && detail.available) {
        if (detail.source && detail.source !== "local") {
          hint.textContent = `DuckDB-Wasm activo (${detail.sourceLabel || detail.source}; la copia local no se pudo usar). Las consultas se ejecutan en tu navegador.`;
        } else {
          hint.textContent = "DuckDB-Wasm activo: cada consulta se ejecuta en tu navegador sobre los Parquet publicados.";
        }
        if (detail.unavailableViews && detail.unavailableViews.length) {
          hint.textContent += ` ${detail.unavailableViews.length} vista(s) sin archivo publicado.`;
        }
      }

      if (!alert) return;
      if (detail.available) {
        alert.hidden = true;
        return;
      }

      // Motivo: el primer intento explica casi siempre la causa raíz.
      const intentos = detail.attempts || [];
      const primero = intentos.length ? intentos[0] : null;
      errorEl.innerHTML = primero
        ? `<b>${escapeHtml(primero.label)}</b>: <code>${escapeHtml(String(primero.error))}</code>`
        : `Motivo: <code>${escapeHtml(String(detail.error || "error desconocido"))}</code>`;

      const entorno = detail.environment;
      if (entorno && envEl) {
        const si = (valor) => (valor === null || valor === undefined) ? "sin dato" : (valor ? "sí" : "no");
        const filas = [
          `WebAssembly: <b>${si(entorno.wasm)}</b>`,
          `exception handling: <b>${si(entorno.wasmExceptions)}</b>`,
          `Web Worker desde Blob: <b>${entorno.blobWorker === false ? "bloqueado" : si(entorno.blobWorker)}</b>`
        ];
        const pistas = [];
        if (entorno.blobWorker === false) {
          pistas.push("Sin Web Workers, DuckDB-Wasm no puede arrancar en este navegador o contexto.");
        }
        if (entorno.wasmExceptions === false) {
          pistas.push("Sin exception handling, el motor requiere el bundle mvp (el respaldo por CDN lo intenta).");
        }
        envEl.innerHTML = `<div class="engine-env-row">${filas.join("</div><div class=\"engine-env-row\">")}</div>` +
          (pistas.length ? `<div class="engine-env-hint">${pistas.map(escapeHtml).join(" ")}</div>` : "");
      }

      alert.hidden = false;
      if (intentos.length) {
        toast("Motor SQL no disponible: " + (primero ? primero.label : "sin detalle") + ". Ver diagnóstico en Consultas SQL.", "info");
      }
    });

    // Si duckdb_client.js no carga (404, bloqueo de red o extensión), nunca llega
    // duckdb-ready y el diagnóstico quedaría en su texto inicial: aquí se explica igual,
    // porque el aviso sólo tiene sentido si el visitante entró a Consultas SQL.
    window.addEventListener("load", () => {
      if (window.DuckDBClient || !alert || !errorEl) return;
      errorEl.innerHTML = "No se cargó <code>js/duckdb_client.js</code>: sin ese archivo el motor " +
        "no puede arrancar. Revisa si el navegador o una extensión bloqueó el archivo y usa " +
        "«Copiar diagnóstico» para capturar el estado.";
      alert.hidden = false;
    });
  }

  function escapeHtml(value) {
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function initShortcuts() {
    document.addEventListener("keydown", (event) => {
      const el = event.target;
      const typing = el && (el.tagName === "INPUT" || el.tagName === "TEXTAREA" || el.isContentEditable);

      // Alt+1..7: cambiar de pestaña sin tocar el mouse.
      if (event.altKey && !event.ctrlKey && !event.metaKey && !typing) {
        const index = parseInt(event.key, 10);
        if (index >= 1 && index <= VALID_TABS.length) {
          event.preventDefault();
          if (typeof window.switchMainTab === "function") window.switchMainTab(VALID_TABS[index - 1]);
        }
        return;
      }

      // "/": enfocar la búsqueda del explorador (estilo GitHub).
      if (event.key === "/" && !typing && !event.ctrlKey && !event.metaKey && !event.altKey) {
        const search = document.getElementById("sidebar-search");
        if (search) {
          event.preventDefault();
          search.focus();
          search.select();
        }
      }
    });
  }

  // Abre la pestaña Descargas con el contexto de la vista que el visitante está
  // mirando (tabla activa del visor, con sus filas y columnas en pantalla).
  function openDownloads(contexto) {
    if (typeof window.switchMainTab === "function") window.switchMainTab("downloads");
    if (window.DownloadsPanel && contexto) {
      window.DownloadsPanel.setContexto(contexto);
      window.DownloadsPanel.render();
    }
  }

  /* La cabecera tiene alto variable (título largo, tipografía del sistema,
   * botón de 44 px en celular). El cajón del explorador y el fondo oscurecido
   * necesitan saber dónde empieza, así que se publica como variable CSS en vez
   * de repetir el 45 px mágico en tres reglas. */
  function medirCabecera() {
    const cabecera = document.querySelector("header");
    if (!cabecera) return;
    const alto = Math.round(cabecera.getBoundingClientRect().height);
    if (alto > 0) {
      document.documentElement.style.setProperty("--sif-header-h", alto + "px");
    }
  }

  function initCabecera() {
    medirCabecera();
    window.addEventListener("resize", medirCabecera);
    window.addEventListener("orientationchange", () => setTimeout(medirCabecera, 150));
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(medirCabecera).catch(() => {});
    }
  }

  /* Nota de pantalla angosta: el sitio es responsive y aquí no se bloquea
   * nada. Sólo se informa, una vez, dónde rinden mejor el explorador y el mapa.
   *
   * Es una franja en el flujo, no un diálogo: no atrapa el foco, no se abre
   * encima del contenido y no publica su alto para nada. Se oculta con su
   * botón y el descarte se recuerda.
   *
   * Al vivir en el flujo respeta por sí misma el texto ampliado: crece y se
   * parte en líneas en vez de tapar nada, así que no hace falta adivinar el
   * tamaño de letra desde aquí. */
  const CLAVE_AVISO_MOVIL = "sif-aviso-movil-cerrado";

  function initAvisoMovil() {
    const aviso = document.getElementById("aviso-movil");
    if (!aviso) return;
    const angosta = window.matchMedia ? window.matchMedia("(max-width: 600px)") : null;
    const boton = document.getElementById("aviso-movil-cerrar");
    let cerrado = false;
    try {
      cerrado = window.localStorage.getItem(CLAVE_AVISO_MOVIL) === "1";
    } catch (error) {
      cerrado = false;
    }

    const sincronizar = () => {
      aviso.hidden = cerrado || !(angosta && angosta.matches);
    };

    const cerrar = () => {
      cerrado = true;
      try {
        window.localStorage.setItem(CLAVE_AVISO_MOVIL, "1");
      } catch (error) {
        /* almacenamiento bloqueado: se cierra igual en esta visita */
      }
      const activo = document.activeElement;
      const teniaFoco = aviso.contains(activo);
      sincronizar();
      // El botón desaparece con la nota: el foco no debe quedar en el vacío.
      // Sólo se mueve si estaba dentro; si el foco estaba en otra parte, se
      // respeta lo que la persona estaba usando.
      if (teniaFoco) {
        const principal = document.getElementById("main-content");
        if (principal) principal.focus();
      }
    };

    if (boton) boton.addEventListener("click", cerrar);

    if (angosta && angosta.addEventListener) angosta.addEventListener("change", sincronizar);
    sincronizar();
  }

  function boot() {
    initShortcuts();
    initEngineStatus();
    initCabecera();
    initAvisoMovil();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", boot);
  } else {
    boot();
  }

  window.MFCUI = {
    initialTab: initialTab,
    toast: toast,
    openDownloads: openDownloads
  };
})();
