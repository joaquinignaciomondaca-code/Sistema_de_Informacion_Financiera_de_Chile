"""Relectura y compuerta por monto de la cartera de fondos de inversión, sin red."""
import contextlib
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fi.scripts import actualizar_carteras as ac

COMPLETO = {"7001": 60.0, "7002": 30.0, "7003": 10.0}


class RelecturaTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for p in (patch.object(ac, "SALIDA", Path(tmp.name) / "fi"), patch.object(ac, "RAIZ", Path(tmp.name)),
                  patch.object(ac, "descargar_lista", lambda: [{"run_fondo": r, "estado_vigencia": "Vigente"}
                                                               for r in COMPLETO]),
                  patch.object(ac, "fondos_a_consultar", lambda *a: list(COMPLETO)),
                  patch.object(ac, "procesar_trimestre", self.procesar),
                  patch.object(ac, "escribir_salidas", lambda *a: None),
                  patch.object(ac, "actualizar_data_manifest", lambda *a: None),
                  patch.object(ac.privacidad, "proteger_cartera_nacional", lambda df, e: df),
                  patch.dict(os.environ, {"SIF_PRIV_SALT": "sal", "GITHUB_ACTIONS": "", "GITHUB_OUTPUT": ""})):
            p.start()
            self.addCleanup(p.stop)
        self.fuente = {}

    def procesar(self, periodo, fondos, control, reciente, hilos):
        montos = self.fuente[periodo]
        datos = {t: [] for t in ac.TABLAS}
        datos["cartera_nacional"] = [{"periodo": periodo, "run_fondo": r, ac.MONTO: m} for r, m in montos.items()]
        return datos, [], set(montos), {}, 1, {"paginas": 1, "sha256_resumen": str(sorted(montos.items()))}

    def correr(self, *args):
        salida = io.StringIO()
        with contextlib.redirect_stdout(salida):
            rc = ac.main(["--desde", "2026-03", "--hasta", max(self.fuente), *args])
        return rc, salida.getvalue()

    def publicados(self, periodo):
        return {f["run_fondo"]: f[ac.MONTO] for f in ac.control_monto.publicado(
            ac.ruta_particion("cartera_nacional", periodo), periodo, "run_fondo", ac.MONTO)}

    def test_un_trimestre_nuevo_sin_un_fondo_grande_no_se_publica(self):
        self.fuente = {"2026-03": COMPLETO, "2026-06": {"7001": 60.0, "7003": 10.0}}
        with self.assertRaisesRegex(ac.ErrorValidacion, "7002"):
            self.correr()
        self.assertEqual(self.publicados("2026-06"), {})

    def test_releer_completa_el_cierre_y_no_infla_el_conteo(self):
        self.fuente = {"2026-03": COMPLETO, "2026-06": {"7001": 60.0, "7003": 10.0}}
        self.correr("--aceptar-caida", "2026-06")
        self.fuente["2026-06"] = COMPLETO
        self.assertEqual(self.correr("--releer-ultimos", "2")[0], 0)
        self.assertEqual(self.publicados("2026-06"), COMPLETO)
        fondos = ac.cargar_control()["fondos"]
        self.assertEqual({r: fondos[r]["trimestres"] for r in COMPLETO}, dict.fromkeys(COMPLETO, 2))
        self.assertEqual(fondos["7002"]["ultimo"], "2026-06")

    def test_una_relectura_que_pierde_monto_conserva_lo_publicado(self):
        self.fuente = {"2026-03": COMPLETO, "2026-06": COMPLETO}
        self.correr()
        self.fuente["2026-06"] = {"7003": 10.0}
        rc, _ = self.correr("--releer-ultimos", "2")
        self.assertEqual((rc, self.publicados("2026-06")), (2, COMPLETO))

    def test_los_cierres_sin_sal_esperan_la_rotacion(self):
        self.fuente = {"2026-03": COMPLETO}
        with patch.dict(os.environ, {"SIF_PRIV_SALT": ""}):
            self.correr()
        self.fuente["2026-03"] = {**COMPLETO, "7003": 11.0}
        _, texto = self.correr("--releer-ultimos", "2")
        self.assertIn("esperan la rotación conjunta", texto)
        self.assertEqual(self.publicados("2026-03"), COMPLETO)


class ConteoTest(unittest.TestCase):
    def test_contar_desde_el_control_reproduce_el_maestro_publicado(self):
        control = ac.cargar_control()
        antes = {r: (i["primer"], i["ultimo"], i["trimestres"]) for r, i in control["fondos"].items()}
        ac.contar_cierres(control, list(antes))
        despues = {r: (i["primer"], i["ultimo"], i["trimestres"]) for r, i in control["fondos"].items()}
        self.assertEqual(antes, despues)


if __name__ == "__main__":
    unittest.main()
