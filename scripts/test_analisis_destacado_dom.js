#!/usr/bin/env node
"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { JSDOM } = require("jsdom");

async function main() {
  const dom = new JSDOM(`<!doctype html><section data-analisis-destacado
    data-result-url="resultado.json" data-catalog-url="catalogo.json">
    <span data-analisis-periodo>sin período</span>
    <span data-analisis-publicacion></span>
    <table><tbody data-analisis-filas></tbody></table>
  </section>`, { url: "https://example.test/", runScripts: "outside-only" });
  const { window } = dom;
  const resultado = {
    generado: "2026-12-20",
    columnas: ["periodo", "nemotecnico", "aseguradoras", "valor_final_m_clp"],
    datos: [
      ["2026-11", "MENOR", 2, 14],
      ["2026-11", "MAYOR", 8, 900],
      ["2026-11", "VACIO", null, null],
    ],
  };
  window.fetch = async (url) => ({
    ok: true,
    json: async () => url === "resultado.json" ? resultado : { objetos: [] },
  });
  window.eval(fs.readFileSync(path.join(__dirname, "../docs/js/analisis_destacado.js"), "utf8"));
  await new Promise((resolve) => setTimeout(resolve, 0));
  const filas = [...window.document.querySelectorAll("[data-analisis-filas] tr")]
    .map((tr) => [...tr.cells].map((td) => td.textContent));
  assert.equal(filas.length, 3);
  assert.equal(filas[0][0], "MAYOR", "el nemotécnico debe venir de su columna por nombre");
  assert.equal(Number(filas[0][1].replace(/\D/g, "")), 8);
  assert.equal(Number(filas[0][2].replace(/\D/g, "")), 900, "el orden debe usar valor, no conteo");
  assert.equal(filas[2][1], "—", "un valor faltante no debe convertirse en NaN");
  assert.equal(window.document.querySelector("[data-analisis-periodo]").textContent, "2026-11");
  console.log("OK · portada interpreta columnas por nombre, ordena por valor y presenta el período del resultado");
  dom.window.close();
}

main().catch((error) => {
  console.error(error);
  process.exitCode = 1;
});
