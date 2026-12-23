"""Relectura de un período bancario publicado: reemplaza, conserva o repone, según el caso."""
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pyarrow.parquet as pq

import bancos.scripts.publish_cmf_bank_period as mod

COMPLETO = {"001": 60.0, "012": 30.0, "049": 10.0}


class RelecturaTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        raiz = Path(tmp.name)
        salida = raiz / "docs" / "outputs" / "bancos" / "cmf_b1_b2_r1"
        (raiz / "data_manifest.json").write_text('{"tables": []}', encoding="utf-8")
        for atributo, valor in (
            ("ROOT", raiz), ("OUTPUT_ROOT", salida), ("PARTITION_MANIFEST", salida / "manifest.json"),
            ("DATA_MANIFEST", raiz / "data_manifest.json"), ("cargar_entidades", lambda: {}),
            ("find_source", lambda indice, periodo, ext: (f"https://cmf/{periodo}{ext}", None)),
            ("fetch", lambda url, tope: json.dumps([url, self.fuente[url.rsplit("/", 1)[1][:7]]]).encode()),
            ("extract_archive", self.extraer), ("read_workbook_rows_from_bytes", lambda blob: []),
            ("validate_release", lambda *a: {"ok": True}), ("proyectar", lambda filas, _: filas),
        ):
            p = mock.patch.object(mod, atributo, valor)
            p.start()
            self.addCleanup(p.stop)
        self.fuente = {}

    def extraer(self, data, periodo, url, entidades):
        filas = [{"periodo": periodo, "fecha_corte": f"{periodo}-28", "codigo_institucion": b,
                  "codigo_cuenta": mod.TOTAL_ACTIVOS, "importe_clp": m} for b, m in json.loads(data)[1].items()]
        return filas, {"validation": {}}

    def publicar(self, *periodos, **kw):
        with contextlib.redirect_stdout(io.StringIO()):
            return [mod.publish_period(p, **kw) for p in periodos]

    def releer(self, n=3):
        with contextlib.redirect_stdout(io.StringIO()):
            return mod.releer_ultimos(n)

    def test_un_mes_nuevo_sin_un_banco_grande_no_se_publica(self):
        self.fuente = {"2026-08": COMPLETO, "2026-09": {"001": 60.0, "049": 10.0}}
        self.publicar("2026-08")
        with self.assertRaisesRegex(ValueError, r"012 \(30.0%\)"):
            self.publicar("2026-09")
        self.assertFalse((mod.OUTPUT_ROOT / "2026-09").exists())

    def test_la_relectura_reemplaza_solo_si_la_cmf_cambio_los_archivos(self):
        self.fuente = {"2026-08": COMPLETO, "2026-09": {"001": 60.0, "049": 10.0}}
        self.publicar("2026-08")
        self.publicar("2026-09", aceptar=True)
        self.assertEqual(self.releer(), {"periods": [], "rechazados": []})
        self.fuente["2026-09"] = COMPLETO
        self.assertEqual(self.releer(), {"periods": ["2026-09"], "rechazados": []})
        self.assertEqual(mod.activos_publicados("2026-09"), COMPLETO)
        manifiesto = mod.load_manifest()
        self.assertEqual([p["period"] for p in manifiesto["periods"]], ["2026-08", "2026-09"])
        self.assertEqual(manifiesto["total_records"], 6)

    def test_una_relectura_que_pierde_activos_conserva_lo_publicado(self):
        self.fuente = {"2026-08": COMPLETO}
        self.publicar("2026-08")
        self.fuente["2026-08"] = {"001": 60.0}
        self.assertEqual(len(self.releer()["rechazados"]), 1)
        self.assertEqual(mod.activos_publicados("2026-08"), COMPLETO)

    def test_si_falla_una_escritura_se_repone_la_version_anterior(self):
        self.fuente = {"2026-08": COMPLETO}
        self.publicar("2026-08")
        antes = {p: p.read_bytes() for p in mod.OUTPUT_ROOT.rglob("*") if p.is_file()}
        self.fuente["2026-08"] = {**COMPLETO, "049": 11.0}
        with mock.patch.object(mod, "update_data_manifest", side_effect=OSError("disco lleno")):
            self.assertEqual(len(self.releer()["rechazados"]), 1)
        self.assertEqual({p: p.read_bytes() for p in mod.OUTPUT_ROOT.rglob("*") if p.is_file()}, antes)
        self.assertEqual(pq.read_table(mod.OUTPUT_ROOT / "2026-08" / "lineas.parquet").num_rows, 3)


if __name__ == "__main__":
    unittest.main()
