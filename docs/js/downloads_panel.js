/**
 * Pestaña Descargas
 * Sistema de Información Financiera de Chile
 *
 * Reemplaza al antiguo modal de exportación: en vez de elegir a ciegas dentro de
 * una ventana, aquí está todo el catálogo publicado a la vista (filas, peso,
 * periodo y archivos de cada conjunto) y cada fila trae su propia acción:
 * Parquet original, CSV, Excel o consulta SQL.
 *
 * El catálogo se ordena por el alcance editorial (window.SIFAlcance): núcleo,
 * instituciones y contexto primero; el archivo congelado y los registros
 * complementarios al final, plegados pero completos (la búsqueda y el filtro de
 * sector también los alcanzan). Las tablas ocultas (sin datos en la fuente) no se
 * listan y las variantes se muestran bajo su tabla principal.
 */
class DownloadsPanelController {
  constructor() {
    this.container = null;
    this.catalogo = window.DOWNLOAD_CATALOG || { grupos: [], conjuntos: 0, filas: 0, bytes: 0, generado: null };
    this.contexto = null; // { viewName, displayName, rows, columns }
    this.busqueda = "";
    this.sector = "todos";
    this.grupo = "todos";
    this.recorte = { activo: false, desde: null, hasta: null };
    this.abiertos = new Set();
    this.archivoAbierto = false;
    this.ocupado = false;
    this.iniciado = false;
  }

  /* ── Arranque ─────────────────────────────────────────────────────────── */

  init() {
    if (this.iniciado) return;
    this.container = document.getElementById("downloads-container");
    if (!this.container) return;
    this.iniciado = true;
    this.montar();
    this.aplicarFiltros();
    this.refrescarEstadoMotor();
    window.addEventListener("duckdb-ready", () => this.refrescarEstadoMotor());
  }

  render() {
    if (!this.iniciado) this.init();
  }

  /* ── Catálogo de apoyo ────────────────────────────────────────────────── */

  items() {
    if (!this._items) {
      this._items = [];
      (this.catalogo.grupos || []).forEach((grupo) => {
        (grupo.items || []).forEach((item) => {
          item.grupo = grupo.grupo;
          item.sector = grupo.sector || grupo.grupo;
          item.clave = item.clave || grupo.clave || null;
          item.nivel = item.nivel || grupo.nivel || null;
          item.bloque = this.bloqueDe(item.clave) || item.sector;
          this._items.push(item);
        });
      });
    }
    return this._items;
  }

  item(id) {
    return this.items().find((x) => x.id === id) || null;
  }

  urlParquet(ruta) {
    return window.DuckDBClient?.absoluteUrl(ruta) || ruta;
  }

  alcance() {
    const A = window.SIFAlcance;
    return A && A.disponible() ? A : null;
  }

  // Bloque visual de un sector: su agrupación (p. ej. securitizacion) o el propio sector.
  bloqueDe(clave) {
    if (!clave) return null;
    const A = this.alcance();
    return (A && A.agrupacionDe(clave)) || clave;
  }

  // Conjuntos que se listan: las tablas ocultas (sin datos en la fuente) quedan fuera.
  listables() {
    return this.items().filter((x) => !x.oculto);
  }

  esFuera(item) {
    const A = this.alcance();
    return Boolean(A && item && item.clave && A.esArchivo(item.clave));
  }

  sectores() {
    return Array.from(new Set(this.listables().map((x) => x.sector))).sort((a, b) => a.localeCompare(b, "es"));
  }

  // Variantes justo debajo de su tabla principal (p. ej. el registro CMF de corredoras).
  ordenarVariantes(items) {
    const ids = new Set(items.map((i) => i.id));
    const salida = [];
    items.filter((i) => !i.varianteDe || !ids.has(i.varianteDe)).forEach((principal) => {
      salida.push(principal);
      items.filter((v) => v.varianteDe === principal.id).forEach((v) => salida.push(v));
    });
    return salida;
  }

  // Niveles editoriales con sus bloques (un bloque por sector; las agrupaciones juntan
  // varios sectores en uno). null si el catálogo no trae alcance.
  secciones() {
    const A = this.alcance();
    if (!A) return null;
    this.items();
    const grupos = this.catalogo.grupos || [];
    return A.niveles().map((nivel) => {
      const bloques = [];
      grupos.filter((g) => g.nivel === nivel.id).forEach((g) => {
        const clave = this.bloqueDe(g.clave);
        let bloque = bloques.find((b) => b.clave === clave);
        if (!bloque) {
          const agrupacion = A.agrupaciones()[clave];
          bloque = {
            clave,
            nombre: agrupacion ? agrupacion.etiqueta : g.grupo,
            nota: agrupacion ? agrupacion.nota || "" : "",
            items: []
          };
          bloques.push(bloque);
        }
        (g.items || []).filter((i) => !i.oculto).forEach((i) => bloque.items.push(i));
      });
      bloques.forEach((b) => { b.items = this.ordenarVariantes(b.items); });
      return { nivel, bloques: bloques.filter((b) => b.items.length) };
    }).filter((s) => s.bloques.length);
  }

  opcionesSector() {
    const secciones = this.secciones();
    if (!secciones) {
      return this.sectores()
        .map((s) => `<option value="${this.escapar(s)}">${this.escapar(s)}</option>`)
        .join("");
    }
    return secciones.map((s) => `
      <optgroup label="${this.escapar(s.nivel.corta)}">
        ${s.bloques.map((b) => `<option value="${this.escapar(b.clave)}">${this.escapar(b.nombre)}</option>`).join("")}
      </optgroup>`).join("");
  }

  anos() {
    const desde = [];
    const hasta = [];
    this.items().forEach((item) => {
      if (item.periodo && item.periodo.desde) desde.push(item.periodo.desde.slice(0, 4));
      if (item.periodo && item.periodo.hasta) hasta.push(item.periodo.hasta.slice(0, 4));
    });
    return {
      min: desde.length ? Number(desde.sort()[0]) : new Date().getFullYear() - 10,
      max: hasta.length ? Number(hasta.sort().slice(-1)[0]) : new Date().getFullYear()
    };
  }

  /* ── Montaje del panel ────────────────────────────────────────────────── */

  montar() {
    const anios = this.anos();
    const opciones = [];
    for (let a = anios.max; a >= anios.min; a -= 1) opciones.push(a);
    const opcionesHtml = opciones.map((a) => `<option value="${a}">${a}</option>`).join("");
    const sectoresHtml = this.opcionesSector();
    const A = this.alcance();
    const principal = A ? A.datos().visible : null;
    const fuera = A ? A.datos().fuera : null;
    const statsHtml = principal
      ? `
            <div class="dl-stat" title="Totales del catálogo principal, no de los resultados filtrados."><b>${window.MFCDownload.numero(principal.conjuntos)}</b><span>conjuntos en la vista principal</span></div>
            <div class="dl-stat"><b>${window.MFCDownload.numero(principal.filas)}</b><span>filas</span></div>
            <div class="dl-stat"><b>${window.MFCDownload.bytes(principal.bytes)}</b><span>Parquet</span></div>
            <div class="dl-stat dl-stat-fuera" title="Archivo congelado y registros complementarios: plegados al final del catálogo"><b>${window.MFCDownload.numero(fuera.conjuntos)}</b><span>en archivo</span></div>`
      : `
            <div class="dl-stat"><b>${window.MFCDownload.numero(this.catalogo.conjuntos)}</b><span>conjuntos</span></div>
            <div class="dl-stat"><b>${window.MFCDownload.numero(this.catalogo.filas)}</b><span>filas</span></div>
            <div class="dl-stat"><b>${window.MFCDownload.bytes(this.catalogo.bytes)}</b><span>Parquet</span></div>`;
    // El panel lista lo publicado y sólo lo publicado: las tablas sin filas en la
    // fuente no se nombran aquí, porque no hay nada que descargar de ellas.

    this.container.innerHTML = `
      <div class="dl-shell">
        <header class="dl-hero">
          <div class="dl-hero-text">
            <h2 id="dl-title">Descargas</h2>
            <p>Busca un conjunto y descarga sus datos completos en Parquet, CSV o Excel.</p>
            <details class="dl-download-help"><summary>Información sobre las descargas</summary>
              <p>El Parquet original se descarga directamente. Cuando hay un CSV o JSON completo precalculado, se descarga como archivo publicado; en los demás casos el CSV y el Excel se generan con el motor que corre en tu navegador. Consulta las filas, el período y el tamaño antes de descargar. Los datos pueden contener errores: revísalos antes de usarlos.</p>
            </details>
          </div>
          <div class="dl-hero-stats" aria-label="Resumen del catálogo principal y archivo; no cambia con los filtros">${statsHtml}
          </div>
        </header>

        <section class="dl-context" id="dl-context" hidden aria-live="polite"></section>


        <section class="dl-catalog" aria-labelledby="dl-title">
          <div class="dl-toolbar">
            <div class="dl-search-wrap">
              <input type="search" id="dl-search" autocomplete="off" placeholder="Buscar conjunto, tabla o sector…" aria-label="Buscar conjunto de datos">
            </div>
            <label class="erd-filter-field" for="dl-group">Grupo
              <select id="dl-group">
                <option value="todos">Todos los grupos</option>
                <option value="nucleo">Inversión institucional</option>
                <option value="secundario">Instituciones y estados financieros</option>
                <option value="contexto">Contexto macroeconómico</option>
                <option value="archivo">Archivo y registros</option>
              </select>
            </label>
            <label class="erd-filter-field" for="dl-sector">Sector
            <select id="dl-sector" aria-label="Filtrar por sector">
              <option value="todos">Todos los sectores</option>
              ${sectoresHtml}
            </select></label>
            <button type="button" class="dl-btn dl-btn-ghost" id="dl-clear">Limpiar filtros</button>
            <div class="dl-years">
              <label class="dl-years-toggle">
                <input type="checkbox" id="dl-years-on"> Recortar series por años
              </label>
              <select id="dl-year-from" aria-label="Año inicial" disabled>${opcionesHtml}</select>
              <span class="dl-years-sep">a</span>
              <select id="dl-year-to" aria-label="Año final" disabled>${opcionesHtml}</select>
            </div>
            <span class="dl-counter" id="dl-counter"></span>
            <p id="dl-range-error" class="dl-range-error" role="status" hidden></p>
          </div>

          <div class="dl-groups" id="dl-groups"></div>
          <div class="dl-empty" id="dl-vacio" hidden>
            <b>Sin resultados.</b>
            <span>Prueba con el nombre de la tabla (por ejemplo <code>seguros_renta_fija</code>) o quita los filtros.</span>
          </div>
        </section>

        <!-- Los manuales viven en la pestaña Guía; aquí queda el puntero. -->
        <section class="dl-guia-puntero" id="creditos-puntero" aria-label="Manuales y archivos auditables"></section>

        <footer class="dl-notas">
          <b>Cómo leer esta pestaña.</b>
          <span><b>Parquet</b> es el archivo tal como se publica: liviano, sin truncamientos y listo para Python, DuckDB, Power BI o R.
          Los CSV y JSON completos disponibles se descargan como archivos publicados. Cuando no hay CSV precalculado, el <b>CSV</b> y el <b>Excel</b> se generan en tu navegador a partir de la vista publicada; si el volumen supera las 250.000 filas se entrega un .ZIP
          con partes manejables. Los conteos de filas provienen de los manifiestos publicados junto a los datos.</span>
          
        </footer>
      </div>
    `;

    this.controles = {
      search: this.container.querySelector("#dl-search"),
      sector: this.container.querySelector("#dl-sector"),
      yearsOn: this.container.querySelector("#dl-years-on"),
      yearFrom: this.container.querySelector("#dl-year-from"),
      yearTo: this.container.querySelector("#dl-year-to"),
      counter: this.container.querySelector("#dl-counter"),
      groups: this.container.querySelector("#dl-groups"),
      vacio: this.container.querySelector("#dl-vacio"),
      context: this.container.querySelector("#dl-context")
    };
    this.controles.yearFrom.value = String(this.anos().min);
    this.controles.yearTo.value = String(this.anos().max);

    this.pintarGrupos();
    this.bind();
  }

  pintarGrupos() {
    const secciones = this.secciones();
    if (secciones) {
      this.controles.groups.innerHTML = this.seccionesHtml(secciones);
      return;
    }
    const html = (this.catalogo.grupos || [])
      .map((grupo) => {
        const filas = grupo.items.reduce((acc, i) => acc + (i.filas || 0), 0);
        const peso = grupo.items.reduce((acc, i) => acc + (i.bytes || 0), 0);
        const tarjetas = grupo.items.map((item) => this.tarjeta(item)).join("");
        return `
          <section class="dl-group" data-grupo="${this.escapar(grupo.grupo)}">
            <div class="dl-group-head">
              <span class="dl-group-name">${this.escapar(grupo.grupo)}</span>
              <span class="dl-group-meta">${grupo.items.length} conjunto(s) · ${window.MFCDownload.numero(filas)} filas · ${window.MFCDownload.bytes(peso)}</span>
            </div>
            <div class="dl-items">${tarjetas}</div>
          </section>
        `;
      })
      .join("");
    this.controles.groups.innerHTML = html;
  }

  seccionesHtml(secciones) {
    const A = this.alcance();
    const dentro = secciones.filter((s) => s.nivel.visible);
    const fuera = secciones.filter((s) => !s.nivel.visible);
    let html = dentro.map((s) => this.seccionHtml(s)).join("");
    if (fuera.length) {
      const resumen = A.datos().fuera;
      const industrias = fuera.reduce((n, s) => n + s.bloques.length, 0);
      html += `
        <div class="dl-archive" id="dl-archive">
          <button type="button" class="dl-archive-toggle" data-action="archivo" aria-expanded="false" aria-controls="dl-archive-body">
            <span class="dl-archive-title">Archivo y registros complementarios</span>
            <span class="dl-archive-meta">${industrias} industrias · ${window.MFCDownload.numero(resumen.conjuntos)} conjuntos · ${window.MFCDownload.numero(resumen.filas)} filas (${A.porcentaje(resumen.pct_filas)})</span>
            <span class="dl-archive-cta">Mostrar</span>
          </button>
          <div class="dl-archive-body" id="dl-archive-body">
            ${fuera.map((s) => this.seccionHtml(s)).join("")}
          </div>
        </div>
      `;
    }
    return html;
  }

  seccionHtml(seccion) {
    const n = seccion.nivel;
    return `
      <section class="dl-tier dl-tier-${n.id}" data-nivel="${n.id}">
        <header class="dl-tier-head">
          <div class="dl-tier-title"><b>${this.escapar(n.etiqueta)}</b><span>${this.escapar(n.descripcion || "")}</span></div>
          <span class="dl-tier-meta">${window.MFCDownload.numero(n.conjuntos)} conjunto(s) · ${window.MFCDownload.numero(n.filas)} filas · ${window.MFCDownload.bytes(n.bytes)}</span>
        </header>
        ${n.aviso ? `<p class="dl-tier-aviso">${this.escapar(n.aviso)}</p>` : ""}
        ${seccion.bloques.map((b) => this.bloqueHtml(b)).join("")}
      </section>
    `;
  }

  bloqueHtml(bloque) {
    const filas = bloque.items.reduce((acc, i) => acc + (i.filas || 0), 0);
    const peso = bloque.items.reduce((acc, i) => acc + (i.bytes || 0), 0);
    return `
      <section class="dl-group" data-grupo="${this.escapar(bloque.nombre)}" data-bloque="${this.escapar(bloque.clave)}">
        <div class="dl-group-head">
          <span class="dl-group-name">${this.escapar(bloque.nombre)}</span>
          <span class="dl-group-meta">${bloque.items.length} conjunto(s) · ${window.MFCDownload.numero(filas)} filas · ${window.MFCDownload.bytes(peso)}</span>
        </div>
        ${bloque.nota ? `<p class="dl-group-note">${this.escapar(bloque.nota)}</p>` : ""}
        <div class="dl-items">${bloque.items.map((item) => this.tarjeta(item)).join("")}</div>
      </section>
    `;
  }

  fichaContexto(item) {
    // Reutiliza metadatos publicados, no redacta una segunda ficha editorial.
    const tabla = (window.SIFDataDictionary || []).find(t => t.id === item.id);
    const campos = [
      ["Cobertura declarada", item.cobertura],
      ["Frecuencia", tabla && tabla.frecuencia],
      ["Última actualización", item.actualizado || (tabla && tabla.ultimaActualizacion)],
      ["Fuente", item.fuente]
    ].filter(([, valor]) => valor);
    const filas = campos.map(([etiqueta, valor]) => `<div><dt>${this.escapar(etiqueta)}</dt><dd>${this.escapar(valor)}</dd></div>`).join("");
    return `<details class="dl-dataset-context">
      <summary>Entender este conjunto antes de usarlo</summary>
      <dl>${filas}</dl>
      <p>La muestra del Visor no es la tabla completa. Para interpretar y sumar importes, consulta el significado de las columnas, sus unidades y monedas y las observaciones de la fuente.</p>
      <button type="button" class="dl-btn dl-btn-ghost" data-action="diccionario" data-id="${this.escapar(item.id)}">Entender las columnas</button>
      ${item.id === "ccaf_lista_entidades" ? '<a class="dl-btn dl-btn-ghost" href="datos/ccaf_lista_entidades/">Abrir ficha técnica piloto · URL propia</a>' : ""}
    </details>`;
  }

  tarjeta(item) {
    const filas = item.filas === null || item.filas === undefined
      ? "filas: se cuentan al consultar"
      : `${window.MFCDownload.numero(item.filas)} filas`;
    const archivos = item.archivosN === 1 ? "1 archivo" : `${item.archivosN} archivos`;
    const periodo = item.periodo ? `${item.periodo.desde} → ${item.periodo.hasta}` : "sin desglose por periodo";
    const etiquetas = [];
    if (item.detalle) etiquetas.push(`<span class="dl-tag" title="${this.escapar(item.descripcion || item.detalle)}">${this.escapar(item.detalle)}</span>`);
    if (item.unificado) {
      const tituloFiltro = item.descargaFiltrada
        ? "Cada Parquet descargable ya contiene sólo las familias declaradas en el catálogo; filas de la vista y descarga coinciden."
        : "Esta vista une varios archivos publicados y aplica un filtro; revisa el alcance de los archivos fuente.";
      etiquetas.push(`<span class="dl-tag dl-tag-info" title="${this.escapar(tituloFiltro)}">${item.descargaFiltrada ? "Parquet filtrado" : "Serie unificada"}</span>`);
    }
    // Atribución: la condición de las tres fuentes es citarlas, así que la cita
    // viaja con el botón de descarga, no en una página aparte que nadie abre.
    const fuente = item.fuente
      ? `<a class="dl-fuente" href="${this.escapar(item.url_terminos || "#")}" target="_blank" rel="noopener"
            title="${this.escapar(item.atribucion || "")}">Fuente: ${this.escapar(item.fuente)}${
              item.adaptacion ? " · adaptación propia" : ""}</a>`
      : "";
    const A = this.alcance();
    const variante = A && item.varianteDe ? A.variante(item.id) : null;
    if (variante) etiquetas.push(`<span class="dl-tag dl-tag-variante" title="${this.escapar(variante.nota || "")}">Variante · ${this.escapar(variante.etiqueta || "")}</span>`);
    const fuera = this.esFuera(item);
    if (fuera) {
      const nivel = A.infoNivelDe(item.clave);
      etiquetas.push(`<span class="dl-tag dl-tag-fuera" title="${this.escapar((nivel && nivel.aviso) || "")}">${this.escapar(nivel ? nivel.corta : "Archivo")}</span>`);
    }

    const botonParquet = item.archivosN === 1
      ? `<a class="dl-btn dl-btn-primary" data-action="parquet" data-id="${item.id}" href="${this.urlParquet(item.archivos[0].ruta)}" download="${item.id}.parquet">
           Parquet · ${window.MFCDownload.bytes(item.bytes)}
         </a>`
      : `<button type="button" class="dl-btn dl-btn-primary" data-action="files" data-id="${item.id}" aria-expanded="${this.abiertos.has(item.id) ? "true" : "false"}">
           Archivos · ${window.MFCDownload.bytes(item.bytes)}
         </button>`;

    // Descargas pre-construidas (scripts/build_download_exports.py): CSV/JSON
    // combinados publicados junto al Parquet. El visitante baja un archivo
    // estático —sin cargar el motor ni bloquear la página— y lo lee Power BI o
    // Data Studio directamente. Los conjuntos sin exporte pre-generada (muchísimas
    // filas o con filtro SQL) se generan en el navegador con el motor.
    const csvDirecto = item.csv
      ? `<a class="dl-btn dl-btn-directo" href="${item.csv.ruta}" download="${item.id}.completo.csv" title="CSV ya generado (${window.MFCDownload.bytes(item.csv.bytes)}): lo lee Power BI y Data Studio directamente, sin bloqueo">CSV · ${window.MFCDownload.bytes(item.csv.bytes)}</a>`
      : `<button type="button" class="dl-btn dl-btn-motor" data-action="csv" data-id="${item.id}" title="Genera el CSV completo con el motor DuckDB del navegador">CSV</button>`;
    const jsonDirecto = item.json
      ? `<a class="dl-btn dl-btn-directo" href="${item.json.ruta}" download="${item.id}.completo.json" title="JSON ya generado (${window.MFCDownload.bytes(item.json.bytes)}): lo lee el conector JSON de Power BI">JSON · ${window.MFCDownload.bytes(item.json.bytes)}</a>`
      : "";
    const botonZip = item.archivosN > 1 && (item.bytes || 0) <= 40 * 1024 * 1024
      ? `<button type="button" class="dl-btn dl-btn-motor" data-action="zip" data-id="${item.id}" title="Empaqueta todos los Parquet de la serie en un único .zip">ZIP · ${window.MFCDownload.bytes(item.bytes)}</button>`
      : "";

    return `
      <article class="dl-item${variante ? " dl-item-variante" : ""}" data-id="${item.id}" data-sector="${this.escapar(item.sector)}"
               data-bloque="${this.escapar(item.bloque || item.sector)}" data-fuera="${fuera ? "1" : "0"}"
               data-buscar="${this.escapar((item.id + " " + item.nombre + " " + item.detalle + " " + item.grupo).toLowerCase())}">
        <div class="dl-item-main">
          <div class="dl-item-title">
            <strong>${this.escapar(item.detalle || item.nombre)}</strong>
            <code>${this.escapar(item.nombre)}</code>
            ${etiquetas.join("")}
          </div>
          <div class="dl-item-detail" title="${this.escapar(item.descripcion || "")}">
            ${this.escapar(item.descripcion || "")}${item.descripcion ? " · " : ""}${filas} · ${archivos} · ${periodo}
          </div>
          ${fuente}
          <p class="dl-export-scope" data-scope="${item.id}">${this.escapar(this.resumenExportacion(item))}</p>
          ${this.fichaContexto(item)}
        </div>
        <div class="dl-item-actions">
          ${this.selectorFrecuencia(item)}
          <details class="dl-format-menu"><summary class="dl-btn dl-btn-primary">Descargar ▾</summary>
          <div class="dl-format-options">
          ${botonParquet}
          ${botonZip}
          ${csvDirecto}
          ${jsonDirecto}
          <button type="button" class="dl-btn dl-btn-motor" data-action="xlsx" data-id="${item.id}" title="Genera un Excel (.xlsx) con el motor DuckDB del navegador">Excel</button>
          </div></details>
          <button type="button" class="dl-btn dl-btn-ghost" data-action="visor" data-id="${item.id}">Ver en el Visor</button>
          <button type="button" class="dl-btn dl-btn-ghost" data-action="sql" data-id="${item.id}" title="Abrir esta tabla en Consultas SQL">SQL</button>
        </div>
        <div class="dl-files" data-files="${item.id}" ${this.abiertos.has(item.id) ? "" : "hidden"}>
          ${this.listaArchivos(item)}
        </div>
      </article>
    `;
  }

  listaArchivos(item) {
    const filas = item.archivos
      .map((a) => {
        const etiqueta = a.periodo || a.ruta.split("/").slice(-2).join("/");
        return `<a class="dl-file" href="${this.urlParquet(a.ruta)}" download>
          <span class="dl-file-name">${this.escapar(etiqueta)}</span>
          <span class="dl-file-size">${window.MFCDownload.bytes(a.bytes)}</span>
        </a>`;
      })
      .join("");
    return `<div class="dl-files-head">Archivos Parquet publicados (${item.archivosN}) · se descargan sueltos, uno por periodo</div>${filas}`;
  }

  /* ── Bloque "lo que estás viendo" ─────────────────────────────────────── */

  setContexto(contexto) {
    if (!contexto || !contexto.viewName) return;
    const filas = Array.isArray(contexto.rows) ? contexto.rows : [];
    const columnas = Array.isArray(contexto.columns) ? contexto.columns : [];
    this.contexto = {
      viewName: contexto.viewName,
      displayName: contexto.displayName || contexto.viewName,
      rows: filas,
      columns: columnas,
      origen: contexto.origen || "visor"
    };
    this.pintarContexto();
  }

  pintarContexto() {
    if (!this.controles || !this.controles.context) return;
    const ctx = this.contexto;
    if (!ctx) {
      this.controles.context.hidden = true;
      this.controles.context.innerHTML = "";
      return;
    }
    const item = this.item(ctx.viewName);
    const parquet = item && item.archivosN === 1
      ? `<a class="dl-btn dl-btn-ghost" href="${this.urlParquet(item.archivos[0].ruta)}" download="${item.id}.parquet">Parquet original · ${window.MFCDownload.bytes(item.bytes)}</a>`
      : "";
    const enPantalla = ctx.rows.length
      ? `${window.MFCDownload.numero(ctx.rows.length)} ${ctx.rows.length === 1 ? "fila" : "filas"} en pantalla · ` +
        `${window.MFCDownload.numero(ctx.columns.length)} ${ctx.columns.length === 1 ? "columna" : "columnas"}`
      : "sin filas cargadas en pantalla";

    const avisoFuera = item && this.esFuera(item) ? this.alcance().aviso(item.clave) : "";
    this.controles.context.hidden = false;
    this.controles.context.innerHTML = `
      <div class="dl-context-card">
        <div class="dl-context-head">
          <span class="dl-context-kicker">${ctx.origen === "sql" ? "Resultado en Consultas SQL" : "Tabla activa en el visor"}</span>
          <b class="dl-context-name">${this.escapar(ctx.displayName)}</b>
          <span class="dl-context-meta">${enPantalla}</span>
          ${avisoFuera ? `<span class="dl-context-aviso">${this.escapar(avisoFuera)}</span>` : ""}
        </div>
        <div class="dl-context-actions">
          <button type="button" class="dl-btn dl-btn-primary" data-action="pantalla" data-fmt="csv">Descargar pantalla · CSV</button>
          <button type="button" class="dl-btn" data-action="pantalla" data-fmt="xlsx">Excel</button>
          ${parquet}
          ${item ? `<button type="button" class="dl-btn dl-btn-ghost" data-action="csv" data-id="${item.id}">CSV de la serie · según controles</button>` : ""}
        </div>
      </div>
    `;
  }

  /* ── Interacción ──────────────────────────────────────────────────────── */

  bind() {
    if (this._bind) return;
    this._bind = true;

    this.controles.search.addEventListener("input", (e) => {
      this.busqueda = e.target.value.trim().toLowerCase();
      this.aplicarFiltros();
    });
    this.controles.sector.addEventListener("change", (e) => {
      this.sector = e.target.value;
      this.aplicarFiltros();
    });
    const grupoSelect = this.container.querySelector("#dl-group");
    grupoSelect.addEventListener("change", e => {
      this.grupo = e.target.value;
      this.sector = "todos";
      this.actualizarSectores();
      this.aplicarFiltros();
    });
    this.container.querySelector("#dl-clear").addEventListener("click", () => {
      this.grupo = "todos";
      this.sector = "todos";
      this.busqueda = "";
      this.controles.search.value = "";
      grupoSelect.value = "todos";
      this.actualizarSectores();
      this.controles.yearsOn.checked = false;
      this.recorte.activo = false;
      this.controles.yearFrom.disabled = true;
      this.controles.yearTo.disabled = true;
      this.aplicarFiltros();
    });
    const recorte = () => {
      this.recorte = {
        activo: this.controles.yearsOn.checked,
        desde: Number(this.controles.yearFrom.value),
        hasta: Number(this.controles.yearTo.value)
      };
      this.controles.yearFrom.disabled = !this.recorte.activo;
      this.controles.yearTo.disabled = !this.recorte.activo;
      this.aplicarFiltros();
    };
    this.controles.yearsOn.addEventListener("change", recorte);
    this.controles.yearFrom.addEventListener("change", recorte);
    this.controles.yearTo.addEventListener("change", recorte);

    this.container.addEventListener("change", (e) => {
      const sel = e.target.closest("select[data-freq]");
      if (!sel) return;
      if (!this.frecuencias) this.frecuencias = new Map();
      this.frecuencias.set(sel.dataset.freq, sel.value);
      this.actualizarAlcances();
    });
    this.container.addEventListener("click", (e) => {
      const boton = e.target.closest("[data-action]");
      if (!boton) return;
      const accion = boton.dataset.action;
      const id = boton.dataset.id;
      if (accion === "archivo") {
        this.archivoAbierto = !this.archivoAbierto;
        this.aplicarFiltros();
      } else if (accion === "files") {
        this.alternarArchivos(id, boton);
      } else if (accion === "pantalla") {
        this.descargarPantalla(boton.dataset.fmt, boton);
      } else if (accion === "csv" || accion === "xlsx") {
        this.exportarSerie(id, accion, boton);
      } else if (accion === "zip") {
        this.descargarZip(id, boton);
      } else if (accion === "diccionario") {
        const item = this.item(id);
        if (item && window.SIFTableContext) {
          window.SIFTableContext.select(id, item.nombre);
          window.SIFTableContext.follow("dict");
          if (window.switchMainTab) window.switchMainTab("dict");
        }
      } else if (accion === "visor") {
        const item = this.item(id);
        if (item && window.DataViewer) {
          window.DataViewer.loadTable(id, item.nombre);
          if (window.switchMainTab) window.switchMainTab("data");
        }
      } else if (accion === "sql") {
        this.abrirEnSql(id);
      }
    });
  }

  alternarArchivos(id, boton) {
    const bloque = this.container.querySelector(`[data-files="${id}"]`);
    if (!bloque) return;
    const abierto = bloque.hasAttribute("hidden");
    if (abierto) {
      bloque.removeAttribute("hidden");
      this.abiertos.add(id);
    } else {
      bloque.setAttribute("hidden", "");
      this.abiertos.delete(id);
    }
    boton.setAttribute("aria-expanded", abierto ? "true" : "false");
  }

  actualizarSectores() {
    const secciones = this.secciones();
    this.controles.sector.innerHTML = '<option value="todos">Todos los sectores</option>' +
      (secciones ? secciones.filter(s => this.grupo === "todos" ||
        (this.grupo === "archivo" ? ["archivo", "registro"].includes(s.nivel.id) : s.nivel.id === this.grupo))
        .flatMap(s => s.bloques).map(b => `<option value="${this.escapar(b.clave)}">${this.escapar(b.nombre)}</option>`).join("") : this.opcionesSector());
    this.controles.sector.value = this.sector;
  }

  errorRecorte(item, recorte = this.recorte) {
    if (!recorte.activo || (item && !item.periodo)) return "";
    if (!Number.isInteger(recorte.desde) || !Number.isInteger(recorte.hasta) ||
        recorte.desde < 1900 || recorte.hasta > 9999 || recorte.desde > recorte.hasta) {
      return "Revisa el rango: el año inicial debe ser menor o igual al año final.";
    }
    return "";
  }

  resumenExportacion(item) {
    const error = this.errorRecorte(item);
    if (error) return `CSV/Excel: ${error} El Parquet original sigue disponible sin recorte.`;
    const rango = this.recorte.activo && item.periodo
      ? `años ${this.recorte.desde}–${this.recorte.hasta}` : "serie completa";
    const frecuencia = this.esDiaria(item)
      ? (this.frecuenciaDe(item.id) === "mensual" ? " · cierre mensual, no suma mensual" : " · frecuencia diaria") : "";
    const sinRecorte = this.recorte.activo && !item.periodo ? " Esta tabla no admite recorte por años." : "";
    if (item.csv || item.json) {
      const formatos = [];
      if (item.csv) formatos.push("CSV");
      if (item.json) formatos.push("JSON");
      const generado = formatos.length > 1 ? "ya generados y publicados" : "ya generado y publicado";
      return `${formatos.join(" y ")} ${generado} (${rango}${frecuencia}). Excel: se genera en el navegador. Parquet: archivos originales, sin aplicar estos controles.${sinRecorte}`;
    }
    return `CSV/Excel: ${rango}${frecuencia}. Parquet: archivos originales, sin aplicar estos controles.${sinRecorte}`;
  }

  actualizarAlcances() {
    if (!this.container) return;
    this.container.querySelectorAll("[data-scope]").forEach(el => {
      const item = this.item(el.dataset.scope);
      if (item) el.textContent = this.resumenExportacion(item);
    });
    const error = this.errorRecorte();
    const aviso = this.container.querySelector("#dl-range-error");
    if (aviso) {
      aviso.hidden = !error;
      aviso.textContent = error;
    }
    if (this.controles) {
      for (const control of [this.controles.yearFrom, this.controles.yearTo]) {
        control.setAttribute("aria-invalid", error ? "true" : "false");
        if (error) control.setAttribute("aria-describedby", "dl-range-error");
        else control.removeAttribute("aria-describedby");
      }
    }
    this.refrescarEstadoMotor();
  }

  aplicarFiltros() {
    if (!this.controles) return;
    const q = this.busqueda;
    const filtroActivo = Boolean(q) || this.sector !== "todos" || this.grupo !== "todos";
    let visibles = 0;
    let enArchivo = 0;
    const grupos = this.container.querySelectorAll(".dl-group");
    grupos.forEach((grupo) => {
      let enGrupo = 0;
      grupo.querySelectorAll(".dl-item").forEach((fila) => {
        const coincideTexto = !q || fila.dataset.buscar.includes(q);
        const coincideSector = this.sector === "todos" || (fila.dataset.bloque || fila.dataset.sector) === this.sector;
        const fuera = fila.dataset.fuera === "1";
        const item = this.item(fila.dataset.id);
        const coincideGrupo = this.grupo === "todos" || (item && (this.grupo === "archivo"
          ? ["archivo", "registro"].includes(item.nivel) : item.nivel === this.grupo));
        const visible = coincideTexto && coincideSector && coincideGrupo && (!fuera || this.archivoAbierto || filtroActivo);
        fila.hidden = !visible;
        if (visible) {
          enGrupo += 1;
          visibles += 1;
          if (fuera) enArchivo += 1;
        }
      });
      grupo.hidden = enGrupo === 0;
    });
    this.container.querySelectorAll(".dl-tier").forEach((tier) => {
      tier.hidden = !tier.querySelector(".dl-item:not([hidden])");
    });
    const archivo = this.container.querySelector("#dl-archive");
    if (archivo) {
      const abierto = this.archivoAbierto || (filtroActivo && enArchivo > 0);
      archivo.classList.toggle("open", abierto);
      archivo.hidden = filtroActivo && enArchivo === 0;
      const toggle = archivo.querySelector(".dl-archive-toggle");
      if (toggle) toggle.setAttribute("aria-expanded", abierto ? "true" : "false");
      const cta = archivo.querySelector(".dl-archive-cta");
      if (cta) cta.textContent = this.archivoAbierto ? "Ocultar" : (abierto ? "Coincidencias" : "Mostrar");
    }
    if (this.controles.vacio) this.controles.vacio.hidden = visibles > 0;
    if (this.controles.counter) {
      const total = this.listables().length;
      const partes = [`${window.MFCDownload.numero(visibles)} de ${window.MFCDownload.numero(total)} conjuntos`];
      if (archivo && !filtroActivo && !this.archivoAbierto) partes.push("archivo plegado");
      if (this.recorte.activo) partes.push(this.errorRecorte() ? "rango de años inválido" : `recorte CSV/Excel ${this.recorte.desde}–${this.recorte.hasta}`);
      this.controles.counter.textContent = partes.join(" · ");
    }
    this.actualizarAlcances();
  }

  // Filtra por sector desde fuera (botones de la portada). Acepta claves con alias.
  filtrarSector(clave) {
    this.init();
    if (!this.controles) return;
    const A = this.alcance();
    // Entrada explícita al catálogo: no arrastrar una búsqueda de otra tabla.
    this.busqueda = "";
    this.controles.search.value = "";
    this.recorte.activo = false;
    this.controles.yearsOn.checked = false;
    this.controles.yearFrom.disabled = true;
    this.controles.yearTo.disabled = true;
    this.grupo = "todos";
    const grupoSelect = this.container.querySelector("#dl-group");
    if (grupoSelect) grupoSelect.value = "todos";
    this.actualizarSectores();
    const bloque = this.bloqueDe(A ? A.clave(clave) : clave) || clave;
    const existe = Array.from(this.controles.sector.options).some((o) => o.value === bloque);
    this.sector = existe ? bloque : "todos";
    this.controles.sector.value = this.sector;
    this.aplicarFiltros();
  }

  refrescarEstadoMotor() {
    if (!this.controles) return;
    const motor = window.DuckDBClient;
    // El motor arranca bajo demanda: mientras no se haya pedido, los botones no
    // son "no disponibles", son "arrancables" al primer clic.
    const arrancable = Boolean(motor && !motor.initPromise && typeof motor.ensureStarted === "function");
    const disponible = Boolean(motor && (motor.engineAvailable || arrancable));
    const sinPublicar = (motor && Array.isArray(motor.unavailableViews)) ? motor.unavailableViews : [];
    this.container.querySelectorAll(".dl-btn-motor").forEach((boton) => {
      const item = this.item(boton.dataset.id);
      const bloqueado = !disponible || (item && sinPublicar.includes(item.id));
      boton.classList.toggle("dl-btn-off", bloqueado);
      const rangoInvalido = this.errorRecorte(item);
      boton.disabled = Boolean(boton.classList.contains("dl-btn-busy") || rangoInvalido || (item && sinPublicar.includes(item.id)));
      boton.title = rangoInvalido || (bloqueado
        ? (disponible
          ? "Esta vista no se pudo publicar en el motor de consulta. Baja el Parquet original."
          : "El motor de consulta no está disponible aquí. Puedes bajar el Parquet original o exportar lo que ves en pantalla.")
        : `Descargar ${boton.textContent.trim()}: ${item ? this.resumenExportacion(item) : "datos publicados"}`);
    });
    this.container.querySelectorAll(".dl-item").forEach((fila) => {
      const noPublicada = sinPublicar.includes(fila.dataset.id);
      fila.classList.toggle("dl-item-warn", noPublicada);
    });
  }

  /* Tabla a la que pertenece un id de vista (seguros_renta_fija -> renta_fija), cuando
     existe un diccionario para ella: la descarga de Excel agrega la hoja "Diccionario". */
  tablaConDiccionario(id) {
    if (!window.DICCIONARIO_SEGUROS || !id || !id.startsWith("seguros_")) return null;
    const tabla = id.slice("seguros_".length);
    return window.DICCIONARIO_SEGUROS[tabla] ? tabla : null;
  }

  /* ── Descargas ────────────────────────────────────────────────────────── */

  async descargarPantalla(formato, boton) {
    const ctx = this.contexto;
    if (!ctx || !ctx.rows.length) {
      this.avisar("No hay filas en pantalla para exportar. Abre el Visor con la tabla que quieras o usa la serie completa.");
      return;
    }
    await this.conBoton(boton, async () => {
      const resumen = await window.MFCDownload.exportarFilas(ctx.rows, ctx.columns, {
        formato,
        nombre: `${ctx.viewName}_pantalla`,
        particionar: false,
        diccionario: this.tablaConDiccionario(ctx.viewName)
      });
      this.avisar(`Descarga lista: ${window.MFCDownload.numero(resumen.filas)} filas en ${formato === "csv" ? "CSV" : "Excel"}.`);
    });
  }

  /* Tablas macro diarias: el CSV/Excel puede bajarse en frecuencia diaria o mensual.
     En mensual, cada columna toma el valor del último día del mes con dato
     (cierre de mes) y se informa esa fecha. */
  esDiaria(item) {
    return item && item.id.startsWith("macro_") && /por d[ií]a/i.test(item.cobertura || "");
  }

  frecuenciaDe(id) {
    return (this.frecuencias && this.frecuencias.get(id)) || "diaria";
  }

  selectorFrecuencia(item) {
    if (!this.esDiaria(item)) return "";
    const actual = this.frecuenciaDe(item.id);
    return `
      <label class="dl-freq" title="Frecuencia del CSV/Excel. Mensual: valor del último día de cada mes con dato (cierre). El Parquet original siempre es diario.">
        <span class="dl-freq-label">Frecuencia</span>
        <select class="dl-freq-select" data-freq="${item.id}">
          <option value="diaria" ${actual === "diaria" ? "selected" : ""}>Diaria</option>
          <option value="mensual" ${actual === "mensual" ? "selected" : ""}>Mensual · cierre</option>
        </select>
      </label>`;
  }

  async columnasIndicador(item) {
    const motor = window.DuckDBClient;
    const res = await motor.query(`SELECT column_name FROM information_schema.columns WHERE table_name = '${item.id}' ORDER BY ordinal_position`);
    if (!res || !res.success) throw new Error((res && res.error) || "No se pudieron leer las columnas de la tabla.");
    return (res.rows || [])
      .map((r) => (Array.isArray(r) ? r[0] : r.column_name))
      .filter((c) => c !== "fecha" && c !== "periodo");
  }

  filtroRecorte(item, recorte = this.recorte) {
    const error = this.errorRecorte(item, recorte);
    if (error) throw new Error(error);
    if (recorte.activo && item.periodo) {
      return ` WHERE periodo >= '${recorte.desde}-01' AND periodo <= '${recorte.hasta}-12'`;
    }
    return "";
  }

  sqlSerie(item, recorte = this.recorte) {
    return `SELECT * FROM ${item.id}` + this.filtroRecorte(item, recorte);
  }

  sqlSerieMensual(item, columnas, recorte = this.recorte) {
    const partes = columnas.flatMap((c) => [
      `arg_max(${c}, fecha) FILTER (WHERE ${c} IS NOT NULL) AS ${c}`,
      `max(fecha) FILTER (WHERE ${c} IS NOT NULL) AS ${c}_fecha_dato`
    ]);
    return `SELECT periodo, ${partes.join(", ")} FROM ${item.id}${this.filtroRecorte(item, recorte)} GROUP BY periodo ORDER BY periodo`;
  }

  async exportarSerie(id, formato, boton) {
    const item = this.item(id);
    if (!item) return;
    // Congelar el alcance al hacer clic, antes de cualquier espera del motor.
    const recorte = { ...this.recorte };
    const mensual = this.esDiaria(item) && this.frecuenciaDe(item.id) === "mensual";
    const errorRango = this.errorRecorte(item, recorte);
    if (errorRango) { this.avisar(errorRango); return; }
    const motor = window.DuckDBClient;
    if (!motor || typeof motor.query !== "function") {
      this.avisar("El motor de consulta no está disponible en este navegador. Puedes bajar el Parquet original o exportar lo que ves en pantalla.");
      return;
    }
    await this.conBoton(boton, async () => {
      // Primera descarga con motor: se levanta aquí y se avisa en el botón.
      if (!motor.engineAvailable && typeof motor.ensureStarted === "function") {
        this.avisar("Cargando el motor de consulta en tu navegador…", 6000);
        await motor.ensureStarted();
      }
      if (!motor.engineAvailable) {
        this.avisar("El motor de consulta no está disponible en este navegador. Puedes bajar el Parquet original o exportar lo que ves en pantalla.");
        return;
      }
      let sql = this.sqlSerie(item, recorte);
      if (mensual) {
        try {
          sql = this.sqlSerieMensual(item, await this.columnasIndicador(item), recorte);
        } catch (err) {
          this.avisar("No se pudo preparar la versión mensual: " + (err && err.message ? err.message : err));
          return;
        }
      }
      const sufijoRango = recorte.activo && item.periodo ? `_${recorte.desde}_${recorte.hasta}` : "";
      const nombreArchivo = (mensual ? `${item.id}_mensual_cierre` : item.id) + sufijoRango;
      const estimado = mensual ? 0 : (item.filas || 0);
      if (estimado > 600000) {
        const seguir = window.confirm(
          `Vista ${item.id}: ${window.MFCDownload.numero(estimado)} filas.\n\n` +
          "Generar el archivo en el navegador puede tardar y consumir bastante memoria. " +
          "El Parquet original es más rápido y pesa menos.\n\n¿Continuar con la descarga?"
        );
        if (!seguir) return;
      }
      this.avisar(`Consultando ${item.id}…`, 4000);
      const res = await motor.query(sql);
      if (!res || !res.success) {
        throw new Error((res && res.error) || "El motor devolvió una respuesta inválida.");
      }
      const filas = res.rows || [];
      if (!filas.length) throw new Error("La consulta no devolvió filas (revisa el recorte de años).");
      const resumen = await window.MFCDownload.exportarFilas(filas, res.columns || [], {
        formato,
        nombre: nombreArchivo,
        particionar: true,
        diccionario: this.tablaConDiccionario(item.id),
        onProgress: (e) => this.avisar(`Generando ${formato.toUpperCase()}… ${window.MFCDownload.numero(e.filas)} de ${window.MFCDownload.numero(e.total)} filas`, 2500),
      });
      this.avisar(
        `Listo: ${window.MFCDownload.numero(resumen.filas)} ${mensual ? "meses (cierre)" : "filas"} en ` +
        (resumen.comprimido ? `${resumen.archivos} partes .ZIP` : formato === "csv" ? "CSV" : "Excel") + "."
      );
    });
  }

  /* Empaqueta todos los Parquet de la serie en un único .zip. Los conjuntos
     multi-partición bajan archivos sueltos; un .zip único simplifica la
     importación a Power BI o Data Studio cuando la serie tiene muchas
     particiones. Se desactiva por encima del tope de peso (el Parquet total
     se exceede fácilmente y el navegador colapsa). */
  async descargarZip(id, boton) {
    const item = this.item(id);
    if (!item || item.archivosN <= 1) return;
    const total = item.bytes || 0;
    if (total > 40 * 1024 * 1024) {
      // No se sugiere «el CSV pre-generado»: por encima de 10 MB por conjunto ese
      // archivo no se publica (scripts/build_download_exports.py) y el botón que
      // aparece en su lugar es justamente el que arma el CSV en el navegador.
      this.avisar("El conjunto supera los 40 MB de Parquet: empaquetar en el navegador puede colapsar la página. Baja los archivos sueltos o usa el botón CSV, que arma el archivo con el motor.", 6000);
      return;
    }
    await this.conBoton(boton, async () => {
      await window.MFCDownload.cargarLibreria("zip");
      const zip = new window.JSZip();
      const archivos = item.archivos;
      for (let i = 0; i < archivos.length; i += 1) {
        const a = archivos[i];
        this.avisar(`Descargando Parquet ${i + 1}/${archivos.length}…`, 4000);
        const res = await fetch(this.urlParquet(a.ruta), { cache: "no-store" });
        if (!res.ok) throw new Error(`No se pudo descargar ${a.ruta} (HTTP ${res.status}).`);
        zip.file(a.ruta.replace(/^outputs\//, ""), await res.arrayBuffer());
      }
      const blob = await zip.generateAsync({ type: "blob" });
      window.MFCDownload.descargar(blob, `${item.id}_parquet_${window.MFCDownload.marcaTiempo()}.zip`);
      this.avisar(`ZIP listo: ${archivos.length} Parquet de ${window.MFCDownload.bytes(total)}.`);
    });
  }

  abrirEnSql(id) {
    const sql = `SELECT * FROM ${id} LIMIT 100;`;
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(sql).catch(() => {});
    }
    if (window.switchMainTab) window.switchMainTab("sql");
    if (window.ChatTerminal && window.ChatTerminal.setQueryInput) {
      window.ChatTerminal.setQueryInput(sql, id);
    } else {
      this.avisar("Consulta copiada: " + sql);
    }
  }

  /* ── Apoyo ────────────────────────────────────────────────────────────── */

  async conBoton(boton, tarea) {
    if (this.ocupado) {
      this.avisar("Ya hay una descarga en preparación. Espera a que termine antes de iniciar otra.");
      return;
    }
    this.ocupado = true;
    const textoOriginal = boton ? boton.textContent : "";
    if (boton) {
      boton.disabled = true;
      boton.setAttribute("aria-busy", "true");
      boton.classList.add("dl-btn-busy");
      boton.textContent = "Preparando…";
    }
    try {
      await tarea();
    } catch (err) {
      console.error("[Descargas]", err);
      this.avisar(`No se pudo completar la descarga: ${err.message}`, 5000);
    } finally {
      this.ocupado = false;
      if (boton) {
        boton.disabled = false;
        boton.removeAttribute("aria-busy");
        boton.classList.remove("dl-btn-busy");
        boton.textContent = textoOriginal;
      }
      this.refrescarEstadoMotor();
    }
  }

  avisar(texto, duracion) {
    if (window.MFCUI && window.MFCUI.toast) {
      window.MFCUI.toast(texto, "info", duracion);
    } else if (window.ChatTerminal && window.ChatTerminal.showToast) {
      window.ChatTerminal.showToast(texto);
    } else {
      console.log("[Descargas]", texto);
    }
  }

  escapar(texto) {
    return String(texto === null || texto === undefined ? "" : texto).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
    }[c]));
  }
}

window.DownloadsPanel = new DownloadsPanelController();
document.addEventListener("DOMContentLoaded", () => {
  window.DownloadsPanel.init();
});
