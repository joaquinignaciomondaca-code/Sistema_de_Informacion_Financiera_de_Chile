"""Relectura de meses publicados y compuerta por monto del extractor 1835, de punta a punta y sin red."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pyarrow.parquet as pq

from seguros.scripts import actualizar_carteras as ac

A, PENTA, C, D = "99185000", "96812960", "99279000", "96573600"
COMPLETO = {A: 80.0, PENTA: 15.0, C: 5.0}


class RelecturaTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        raiz = Path(tmp.name)
        for atributo, valor in (("SALIDA", raiz / "seguros"), ("RAIZ", raiz)):
            p = patch.object(ac, atributo, valor)
            p.start()
            self.addCleanup(p.stop)
        entorno = patch.dict(os.environ, {"SIF_PRIV_SALT": "sal-de-prueba", "GITHUB_ACTIONS": "", "GITHUB_OUTPUT": ""})
        entorno.start()
        self.addCleanup(entorno.stop)
        self.fuente: dict[str, dict[str, float]] = {}

    def descargar(self, sector, periodo, *_):
        if periodo not in self.fuente:
            raise ac.NoPublicado(periodo)
        return json.dumps([sector, self.fuente[periodo]]).encode()

    def leer(self, data, periodo, sector):
        filas = {t: [] for t in ac.TABLAS}
        montos = json.loads(data)[1]
        if sector == "vida":
            filas["control_inversiones"] = [
                {"periodo": periodo, "sector": sector, "rut_aseguradora": r, "nombre_aseguradora": f"C{r}",
                 "valor_final_m_clp": int(m)} for r, m in montos.items()]
        return filas, {r: f"C{r}" for r in montos}, [], []

    def correr(self, *args):
        salida = io.StringIO()
        with patch.object(ac, "descargar", self.descargar), patch.object(ac, "leer_zip", self.leer), \
             patch.object(ac, "backfill_vistas_existentes", lambda *a, **k: set()), \
             contextlib.redirect_stdout(salida):
            rc = ac.main(["--desde", "2026-09", "--hasta", max(self.fuente), "--salida-github", "", *args])
        return rc, salida.getvalue()

    def publicados(self, periodo):
        return ac.montos_publicados(periodo)["vida"]

    def test_un_mes_nuevo_al_que_le_falta_una_compania_grande_no_se_publica(self):
        self.fuente = {"2026-09": COMPLETO, "2026-10": {A: 80.0, C: 5.0}}
        with self.assertRaisesRegex(ac.ErrorValidacion, r"faltan 96812960 \(15.0%\)"):
            self.correr()
        self.assertEqual(self.publicados("2026-09"), COMPLETO)
        self.assertEqual(self.publicados("2026-10"), {})
        # Revisado a mano, se puede aceptar.
        self.assertEqual(self.correr("--aceptar-caida", "2026-10")[0], 0)
        self.assertEqual(self.publicados("2026-10"), {A: 80.0, C: 5.0})

    def test_la_relectura_completa_un_mes_publicado_a_medias(self):
        """El caso de octubre: la CMF completó el archivo después de que se publicó."""
        self.fuente = {"2026-09": COMPLETO, "2026-10": {A: 80.0, C: 5.0}}
        self.correr("--aceptar-caida", "2026-10")
        self.fuente["2026-10"] = COMPLETO
        self.assertIn("Meses con tablas pendientes: 0", self.correr()[1])
        self.assertNotIn(PENTA, self.publicados("2026-10"), "sin relectura el mes no se corrige")
        rc, _ = self.correr("--releer-ultimos", "3")
        self.assertEqual(rc, 0)
        self.assertEqual(self.publicados("2026-10"), COMPLETO)
        maestro = {f["rut_aseguradora"]: f for f in pq.read_table(ac.SALIDA / "aseguradoras.parquet").to_pylist()}
        self.assertEqual(maestro[PENTA]["meses_reportados"], 2)
        self.assertEqual(maestro[A]["meses_reportados"], 2, "releer no cuenta dos veces")

    def test_una_relectura_que_pierde_monto_conserva_lo_publicado(self):
        self.fuente = {"2026-09": COMPLETO, "2026-10": COMPLETO}
        self.correr()
        self.fuente["2026-10"] = {A: 80.0}
        rc, texto = self.correr("--releer-ultimos", "3")
        self.assertEqual(rc, 2)
        self.assertIn("se conserva la versión publicada", texto)
        self.assertEqual(self.publicados("2026-10"), COMPLETO)

    def test_si_la_fuente_no_cambio_no_se_reescribe(self):
        self.fuente = {"2026-09": COMPLETO}
        self.correr()
        ruta = ac.ruta_particion("control_inversiones", "2026-09")
        antes = ruta.stat().st_mtime_ns
        rc, texto = self.correr("--releer-ultimos", "3")
        self.assertEqual((rc, ruta.stat().st_mtime_ns), (0, antes))
        self.assertIn("mismos archivos", texto)

    def test_los_meses_sin_sal_no_se_releen_sueltos(self):
        self.fuente = {"2026-09": COMPLETO}
        with patch.dict(os.environ, {"SIF_PRIV_SALT": ""}):
            self.correr()
        self.fuente["2026-09"] = {**COMPLETO, D: 1.0}
        rc, texto = self.correr("--releer-ultimos", "3")
        self.assertEqual(rc, 0)
        self.assertIn("esperan la rotación conjunta", texto)
        self.assertEqual(self.publicados("2026-09"), COMPLETO)


if __name__ == "__main__":
    unittest.main()
