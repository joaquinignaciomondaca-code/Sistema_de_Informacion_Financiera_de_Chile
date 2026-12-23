"""La rotación cambia solo los seudónimos, enlaza con lo que se lea después y no se aplica dos veces."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pyarrow as pa
import pyarrow.parquet as pq

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from pipelines.auto import privacidad  # noqa: E402
from scripts import rotar_seudonimos as r  # noqa: E402

SAL = "sal-de-prueba-larga-0123"


class RotacionTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.salidas = Path(tmp.name)
        for p in (mock.patch.object(r, "SALIDAS", self.salidas),
                  mock.patch.dict(os.environ, {"SIF_PRIV_SALT": SAL})):
            p.start()
            self.addCleanup(p.stop)
        self.escribir("fi", "cartera_nacional", "2026-09", {
            "periodo": ["2026-09"] * 4, "monto": [1.5, 2.5, 3.5, 4.5],
            "rut_emisor": ["76015592", privacidad.seudonimo_emisor("8674048"), None,
                           privacidad.seudonimo_emisor("8674048")]})
        self.escribir("seguros", "bienes_raices", "2026-11", {
            "periodo": ["2026-11"] * 2, "monto": [1.0, 2.0],
            "property_id": [privacidad.property_id("96812960", "1-24"), None]})
        for sector, periodo in (("fi", "2026-09"), ("seguros", "2026-11")):
            (self.salidas / sector / "manifest.json").write_text(
                json.dumps({"periodos": {periodo: {"registros": {}}}}), encoding="utf-8")

    def escribir(self, sector, tabla, nombre, datos):
        carpeta = self.salidas / sector / tabla
        carpeta.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.table(datos), carpeta / f"{nombre}.parquet")

    def leer(self, sector, tabla, nombre):
        return pq.read_table(self.salidas / sector / tabla / f"{nombre}.parquet").to_pydict()

    def rotar(self, *args):
        with contextlib.redirect_stdout(io.StringIO()):
            return r.main(list(args))

    def test_un_id_rotado_es_el_mismo_que_dara_una_lectura_nueva(self):
        self.rotar("--apply")
        fi = self.leer("fi", "cartera_nacional", "2026-09")
        nuevo = privacidad.seudonimo_emisor("8674048", SAL)
        self.assertEqual(fi["rut_emisor"], ["76015592", nuevo, None, nuevo])
        self.assertEqual(fi["monto"], [1.5, 2.5, 3.5, 4.5])
        self.assertEqual(self.leer("seguros", "bienes_raices", "2026-11")["property_id"],
                         [privacidad.property_id("96812960", "1-24", SAL), None])

    def test_repetir_no_vuelve_a_salar(self):
        self.rotar("--apply")
        antes = {p: p.read_bytes() for p in self.salidas.rglob("*") if p.is_file()}
        self.rotar("--apply")
        self.assertEqual({p: p.read_bytes() for p in self.salidas.rglob("*") if p.is_file()}, antes)
        for sector in ("fi", "seguros"):
            periodos = json.loads((self.salidas / sector / "manifest.json").read_text())["periodos"]
            self.assertTrue(all(m["seudonimos_con_sal"] for m in periodos.values()))

    def test_sin_apply_no_escribe(self):
        antes = {p: p.read_bytes() for p in self.salidas.rglob("*") if p.is_file()}
        self.rotar()
        self.assertEqual({p: p.read_bytes() for p in self.salidas.rglob("*") if p.is_file()}, antes)

    def test_sin_sal_o_con_una_corta_se_niega(self):
        for sal in ("", "corta"):
            with mock.patch.dict(os.environ, {"SIF_PRIV_SALT": sal}), \
                 contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                r.main(["--apply"])


if __name__ == "__main__":
    unittest.main()
