"""Pruebas de las dos herramientas del agente, sin servidor MCP y sin red (2.1).

Se prueba lo que un agente ve: que la búsqueda encuentre la tabla correcta con
lenguaje natural, que la ficha quepa en contexto y que un error llegue como
`error` + `pista` en vez de como excepción.
"""
from __future__ import annotations

import contextlib
import json
import os
import threading
import time
import unittest
from pathlib import Path

import pyarrow.parquet
from sif_chile import agente


def _buscar_docs() -> Path:
    """La carpeta docs/ del repo, subiendo desde este archivo.

    No es `parents[3]`: dentro del árbol de mutmut el archivo vive en
    `mutants/tests/`, y la búsqueda encuentra el `docs/` real del checkout.
    """
    for padre in Path(__file__).resolve().parents:
        candidata = padre / "docs"
        if (candidata / "api" / "v2" / "catalog.json").is_file():
            return candidata
    raise RuntimeError("no se encontró docs/api/v2/catalog.json sobre este archivo")


DOCS = _buscar_docs()


class Agente(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["SIF_CHILE_BASE"] = str(DOCS)

    @classmethod
    def tearDownClass(cls):
        agente.cerrar()
        os.environ.pop("SIF_CHILE_BASE", None)

    def buscar(self, texto, **kw):
        return json.loads(agente.buscar(texto, **kw))

    def ejecutar(self, sql, **kw):
        return json.loads(agente.ejecutar(sql, **kw))

    def test_encuentra_la_tabla_con_la_pregunta_del_readme(self):
        resultado = self.buscar("dónde invierten fuera de Chile los fondos mutuos", limite=3)
        ids = [o["id"] for o in resultado["objetos"]]
        self.assertEqual(ids[0], "ffmm_cartera_extranjera")

    def test_la_ficha_trae_lo_justo_para_escribir_sql(self):
        objeto = self.buscar("seguros renta fija", limite=1)["objetos"][0]
        self.assertEqual(objeto["id"], "seguros_renta_fija")
        self.assertIn("periodo", objeto["columnas"])
        self.assertTrue(objeto["pk"])
        self.assertGreater(objeto["filas"], 0)
        # Compacta: la ficha entera de una tabla tiene que caber en un contexto.
        self.assertLess(len(json.dumps(objeto, ensure_ascii=False)), 2_000)

    def test_una_ficha_sin_clave_publica_pk_nulo(self):
        """La 2.0.1 retiró la clave de 27 objetos: `pk` tiene que ser `null`.

        Si el campo se omitiera, un consumidor no distinguiría «no hay clave» de
        «esta versión no lo dice»; y si viniera como lista vacía, `",".join` y
        `pk[0]` fallarían igual. Se fija el contrato: el campo existe y es null.
        """
        objetos = self.buscar("cartera nacional de fondos mutuos", limite=3)["objetos"]
        ficha = next(o for o in objetos if o["id"] == "ffmm_cartera_nacional")
        self.assertIn("pk", ficha)
        self.assertIsNone(ficha["pk"])
        self.assertGreater(ficha["filas"], 0)

    def test_una_ficha_con_clave_sigue_trayendo_la_clave(self):
        objetos = self.buscar("unidad de fomento", limite=3)["objetos"]
        con_clave = [o for o in objetos if o["pk"]]
        self.assertTrue(con_clave, f"ninguna ficha trajo pk: {[o['id'] for o in objetos]}")

    def test_sin_coincidencias_da_una_pista(self):
        resultado = self.buscar("xilofón")
        self.assertEqual(resultado["objetos"], [])
        self.assertIn("pista", resultado)

    def test_ejecutar_devuelve_columnas_y_filas(self):
        resultado = self.ejecutar("SELECT count(*) AS n FROM seguros_lista_entidades")
        self.assertEqual(resultado["columnas"], ["n"])
        # La lista crece con cada alta de la CMF (85 desde el 2026-11-17): la prueba
        # vigila que `ejecutar` devuelva el conteo del Parquet, no una constante.
        real = pyarrow.parquet.ParquetFile(
            DOCS / "outputs" / "seguros" / "aseguradoras.parquet").metadata.num_rows
        self.assertEqual(resultado["datos"], [[real]])
        self.assertFalse(resultado["truncado"])

    def test_ejecutar_trunca_y_lo_dice(self):
        resultado = self.ejecutar("SELECT * FROM macro_uf", limite=3)
        self.assertEqual(len(resultado["datos"]), 3)
        self.assertTrue(resultado["truncado"])

    def test_un_sql_roto_vuelve_con_pista(self):
        resultado = self.ejecutar("SELECT nope FROM ffmm_cartera_extranjera")
        self.assertIn("error", resultado)
        self.assertIn("sif_buscar", resultado["pista"])

    def test_el_guardia_bloquea_escrituras(self):
        resultado = self.ejecutar("DROP VIEW ffmm_cartera_extranjera")
        self.assertIn("error", resultado)
        self.assertIn("SELECT", resultado["pista"])

    def test_presupuesto_de_contexto_de_las_fichas(self):
        # 2.2 mide el esquema de las herramientas en `scripts/auditar_mcp.py`;
        # aquí se vigila la otra mitad: que una búsqueda normal no explote.
        texto = agente.buscar("fondos mutuos", limite=3)
        self.assertLess(agente.contar_tokens(texto), 500)


class Concurrencia(unittest.TestCase):
    """Un cliente MCP puede pedir dos herramientas a la vez (en paralelo).

    `agente.cliente()` es un singleton con una sola conexión DuckDB, y DuckDB
    no admite dos llamadas simultáneas sobre la misma conexión («connection
    is busy»). `ejecutar` tiene que serializar; el temporizador de timeout,
    además, interrumpiría la consulta del otro hilo si no.
    """

    @classmethod
    def setUpClass(cls):
        os.environ["SIF_CHILE_BASE"] = str(DOCS)

    @classmethod
    def tearDownClass(cls):
        agente.cerrar()
        os.environ.pop("SIF_CHILE_BASE", None)

    def test_ejecutar_serializa_sobre_la_conexion_compartida(self):
        sif = agente.cliente()
        original = sif.sql
        estado = {"actuales": 0, "maxima": 0}
        candado = threading.Lock()
        barrera = threading.Barrier(8)

        def sql_lenta(consulta, limite=None):
            with candado:
                estado["actuales"] += 1
                estado["maxima"] = max(estado["maxima"], estado["actuales"])
            try:
                # Si no hay serialización, los 8 entran a la vez y la
                # barrera los suelta juntos; si la hay, el primero espera
                # el timeout y la barrera se rompe para el resto.
                with contextlib.suppress(threading.BrokenBarrierError):
                    barrera.wait(timeout=0.5)
                time.sleep(0.05)
                return original(consulta, limite=limite)
            finally:
                with candado:
                    estado["actuales"] -= 1

        resultados: list[dict] = []
        errores: list[Exception] = []

        def correr() -> None:
            try:
                resultados.append(json.loads(agente.ejecutar(
                    "SELECT count(*) AS n FROM seguros_lista_entidades")))
            except Exception as exc:
                errores.append(exc)

        sif.sql = sql_lenta  # type: ignore[method-assign]
        try:
            hilos = [threading.Thread(target=correr) for _ in range(8)]
            for hilo in hilos:
                hilo.start()
            for hilo in hilos:
                hilo.join(timeout=30)
        finally:
            del sif.sql  # type: ignore[attr-defined]

        self.assertFalse(errores, errores)
        self.assertEqual(len(resultados), 8)
        for resultado in resultados:
            self.assertNotIn("error", resultado, resultado)
        self.assertEqual(estado["maxima"], 1)


if __name__ == "__main__":
    unittest.main()


class SobreDeError(unittest.TestCase):
    """El sobre additive de api-anything: error+pista siguen, y se añaden
    clase/reintento/siguiente para que el agente decida sin parsear el mensaje."""

    @classmethod
    def setUpClass(cls):
        os.environ["SIF_CHILE_BASE"] = str(DOCS)

    @classmethod
    def tearDownClass(cls):
        agente.cerrar()
        os.environ.pop("SIF_CHILE_BASE", None)

    def test_sql_roto_es_input_after_fix(self):
        r = json.loads(agente.ejecutar("SELECT nope FROM ffmm_cartera_extranjera"))
        self.assertIn("error", r)
        self.assertIn("pista", r)
        self.assertEqual(r["clase"], "input")
        self.assertEqual(r["reintento"], "after_fix")
        self.assertEqual(r["siguiente"], r["pista"])

    def test_guardia_es_refused_no(self):
        r = json.loads(agente.ejecutar("DROP VIEW ffmm_cartera_extranjera"))
        self.assertEqual(r["clase"], "refused")
        self.assertEqual(r["reintento"], "no")

    def test_exito_trae_ms_y_celdas_recortadas(self):
        r = json.loads(agente.ejecutar("SELECT 1 AS x"))
        self.assertIn("ms", r)
        self.assertEqual(r["celdas_recortadas"], 0)

    def test_celda_larga_se_recorta_y_se_cuenta(self):
        r = json.loads(agente.ejecutar("SELECT repeat('x', 500) AS t"))
        self.assertEqual(r["celdas_recortadas"], 1)
        self.assertTrue(r["datos"][0][0].endswith("…"))

    def test_timeout_interrumpe_y_da_pista(self):
        viejo = agente.TIMEOUT_S
        agente.TIMEOUT_S = 0.3
        try:
            r = json.loads(agente.ejecutar(
                "SELECT count(*) FROM ffmm_cartera_nacional a CROSS JOIN ffmm_cartera_nacional b"))
            self.assertEqual(r["clase"], "timeout")
            self.assertEqual(r["reintento"], "after_fix")
            # El cliente queda reusable tras la interrupción.
            ok = json.loads(agente.ejecutar("SELECT 42 AS respuesta"))
            self.assertEqual(ok["datos"], [[42]])
        finally:
            agente.TIMEOUT_S = viejo
