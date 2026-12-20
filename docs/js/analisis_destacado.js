/* Ejemplo reproducible de portada: resultado preconstruido y metadatos del corte. */
(function () {
  "use strict";

  const root = document.querySelector("[data-analisis-destacado]");
  if (!root) return;

  const periodoEl = root.querySelector("[data-analisis-periodo]");
  const publicacionEl = root.querySelector("[data-analisis-publicacion]");
  const filasEl = root.querySelector("[data-analisis-filas]");
  const consultaBtn = root.querySelector("[data-analisis-sql]");

  function pintarFilas(resultado) {
    if (!Array.isArray(resultado.columnas) || !Array.isArray(resultado.datos) || !filasEl) return;
    const indice = Object.fromEntries(resultado.columnas.map((nombre, posicion) => [nombre, posicion]));
    const nemotecnico = indice.nemotecnico;
    const aseguradoras = indice.aseguradoras;
    const valor = indice.valor_final_m_clp;
    if ([nemotecnico, aseguradoras, valor].some((posicion) => posicion === undefined)) return;
    const datos = resultado.datos
      .filter((fila) => Array.isArray(fila) && fila.length > Math.max(nemotecnico, aseguradoras, valor))
      .sort((a, b) => (Number(b[valor]) || 0) - (Number(a[valor]) || 0))
      .slice(0, 3);
    if (!datos.length) return;

    const numero = new Intl.NumberFormat("es-CL", { maximumFractionDigits: 0 });
    const formatearNumero = (valorNumerico) => {
      if (valorNumerico === null || valorNumerico === "" || !Number.isFinite(Number(valorNumerico))) return "—";
      return numero.format(Number(valorNumerico));
    };
    const fragmento = document.createDocumentFragment();
    datos.forEach((fila) => {
      const tr = document.createElement("tr");
      [String(fila[nemotecnico] ?? "—"), formatearNumero(fila[aseguradoras]), formatearNumero(fila[valor])].forEach((valor) => {
        const td = document.createElement("td");
        td.textContent = valor;
        tr.appendChild(td);
      });
      fragmento.appendChild(tr);
    });
    filasEl.replaceChildren(fragmento);
  }

  async function actualizar() {
    try {
      const [resultadoRespuesta, catalogoRespuesta] = await Promise.all([
        fetch(root.dataset.resultUrl),
        fetch(root.dataset.catalogUrl),
      ]);
      if (!resultadoRespuesta.ok || !catalogoRespuesta.ok) return;
      const [resultado, catalogo] = await Promise.all([
        resultadoRespuesta.json(),
        catalogoRespuesta.json(),
      ]);
      pintarFilas(resultado);
      const periodoColumna = resultado.columnas?.findIndex((nombre) => nombre === "periodo" || nombre === "periodo_corte");
      const periodoResultado = periodoColumna >= 0 ? resultado.datos?.[0]?.[periodoColumna] : null;
      if (periodoResultado && periodoEl) periodoEl.textContent = String(periodoResultado);
      if (resultado.generado && publicacionEl) {
        const fecha = new Date(`${resultado.generado}T00:00:00Z`);
        if (!Number.isNaN(fecha.getTime())) {
          publicacionEl.textContent = `Edición de datos: ${new Intl.DateTimeFormat("es-CL", {
            day: "numeric", month: "short", year: "numeric", timeZone: "UTC",
          }).format(fecha)}`;
        }
      }
      const objeto = Array.isArray(catalogo.objetos)
        ? catalogo.objetos.find((item) => item.id === "seguros_acciones")
        : null;
      const periodo = objeto && String(objeto.frescura || "").match(/\d{4}-\d{2}/);
      if (!periodoResultado && periodo && periodoEl) periodoEl.textContent = periodo[0];
    } catch (_error) {
      // La portada conserva la muestra fechada incluida en el HTML si no hay red.
    }
  }

  if (consultaBtn) {
    consultaBtn.addEventListener("click", () => {
      if (typeof window.switchMainTab !== "function" || !window.ChatTerminal) return;
      window.switchMainTab("sql");
      if (window.ChatTerminal.replaceQuery(root.dataset.query)) {
        window.ChatTerminal.input.focus();
      }
    });
  }

  actualizar();
})();
