"""Relectura y compuerta por monto de la cartera de fondos mutuos, sin red."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pyarrow.parquet as pq

from ffmm.scripts import actualizar_carteras as ac

COMPLETO = {"8001": 60.0, "8002": 30.0, **{str(8010 + n): 1.0 for n in range(10)}}


class RelecturaTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for p in (patch.object(ac, "SALIDA", Path(tmp.name) / "ffmm"), patch.object(ac, "RAIZ", Path(tmp.name)),
                  patch.object(ac, "descargar", self.descargar), patch.object(ac, "leer", self.leer),
                  patch.object(ac, "actualizar_data_manifest", lambda c: None),
                  patch.dict(os.environ, {"GITHUB_ACTIONS": "", "GITHUB_OUTPUT": ""})):
            p.start()
            self.addCleanup(p.stop)
        self.fuente = {}

    def descargar(self, cartera, periodo, cache):
        if periodo not in self.fuente:
            raise ac.NoPublicado(periodo)
        return json.dumps(self.fuente[periodo] if cartera == "NACI" else {}).encode()

    def leer(self, cartera, raw, periodo):
        filas = [{"periodo": periodo, "run_fondo": r, "nombre_fondo": f"F{r}", ac.MONTO: m}
                 for r, m in json.loads(raw).items()]
        columnas = ["periodo", "run_fondo", "nombre_fondo", ac.MONTO]
        return pd.DataFrame(filas, columns=columnas), []

    def correr(self, *args):
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            rc = ac.main(["--desde", "2026-07", "--hasta", max(self.fuente), *args])
        return rc, salida.getvalue()

    def publicados(self, periodo):
        return {f["run_fondo"]: f[ac.MONTO] for f in ac.control_monto.publicado(
            ac.ruta_particion("cartera_nacional", periodo), periodo, "run_fondo", ac.MONTO)}

    def maestro(self):
        t = pq.read_table(ac.SALIDA / "maestro_fondos_mutuos.parquet").to_pylist()
        return {f["run_fondo"]: f for f in t}

    def test_un_mes_nuevo_sin_un_fondo_grande_no_se_publica(self):
        """Trae 11 de 12 fondos (92 %): la regla de cobertura lo dejaba pasar."""
        self.fuente = {"2026-07": COMPLETO, "2026-08": COMPLETO,
                       "2026-09": {k: v for k, v in COMPLETO.items() if k != "8002"}}
        with self.assertRaisesRegex(ac.ErrorValidacion, "8002"):
            self.correr()
        self.assertEqual(self.publicados("2026-09"), {})

    def test_la_relectura_completa_el_mes_y_no_cuenta_dos_veces(self):
        parcial = {k: v for k, v in COMPLETO.items() if k != "8002"}
        self.fuente = {"2026-07": COMPLETO, "2026-08": COMPLETO, "2026-09": parcial}
        self.correr("--aceptar-caida", "2026-09")
        self.assertEqual(self.maestro()["8002"]["meses_reportados"], 2)
        self.fuente["2026-09"] = COMPLETO
        rc, _ = self.correr("--releer-ultimos", "3")
        self.assertEqual(rc, 0)
        self.assertEqual(self.publicados("2026-09"), COMPLETO)
        m = self.maestro()
        self.assertEqual((m["8002"]["meses_reportados"], m["8002"]["ultimo_periodo"]), (3, "2026-09"))
        self.assertEqual(m["8001"]["meses_reportados"], 3)

    def test_un_fondo_menor_que_sale_de_un_mes_releido_se_descuenta(self):
        self.fuente = {p: COMPLETO for p in ("2026-07", "2026-08", "2026-09")}
        self.correr()
        self.fuente["2026-09"] = {k: v for k, v in COMPLETO.items() if k != "8019"}
        self.assertEqual(self.correr("--releer-ultimos", "3")[0], 0)
        m = self.maestro()["8019"]
        self.assertEqual((m["meses_reportados"], m["ultimo_periodo"]), (2, "2026-08"))

    def test_una_relectura_que_pierde_monto_conserva_lo_publicado(self):
        self.fuente = {p: COMPLETO for p in ("2026-07", "2026-08", "2026-09")}
        self.correr()
        self.fuente["2026-09"] = {k: v for k, v in COMPLETO.items() if k != "8001"}
        rc, texto = self.correr("--releer-ultimos", "3")
        self.assertEqual(rc, 2)
        self.assertIn("se conserva la versión publicada", texto)
        self.assertEqual(self.publicados("2026-09"), COMPLETO)


if __name__ == "__main__":
    unittest.main()
