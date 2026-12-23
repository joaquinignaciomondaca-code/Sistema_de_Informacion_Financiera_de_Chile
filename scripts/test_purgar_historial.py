"""La purga retira solo lo anterior a la rotación, conserva `main` y no pisa lo que se publique después."""
from __future__ import annotations

import contextlib
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

from scripts import purgar_historial as p

BIENES = "docs/outputs/seguros/bienes_raices/2026-11.parquet"
CARTERA = "docs/outputs/fi/cartera_nacional/2026-09.parquet"
AJENO = "Otra Persona <otra@example.com>"


class MotivosTest(unittest.TestCase):
    def parquet(self, **columnas):
        b = io.BytesIO()
        pq.write_table(pa.table(columnas), b)
        return b.getvalue()

    def test_retira_lo_que_identifica(self):
        for ruta, datos in (
            (CARTERA, self.parquet(rut_emisor=["8674048"])),
            (CARTERA, self.parquet(emisor_id=["EMI-0123456789ab"])),
            (BIENES, self.parquet(rol=["1-24"])),
            ("vida/cartera_bienes_raices.parquet", self.parquet(direccion=["Calle 1"])),
            ("fintech.parquet", self.parquet(email_contacto=["a@b.cl"])),
            ("fintech.json", b'[{"email_contacto": "a@b.cl"}]'),
            ("x.csv", b"property_id\nBIEN-0123456789ab\n"),
        ):
            self.assertTrue(p.motivos(ruta, datos, frozenset()), ruta)

    def test_conserva_lo_demas(self):
        for ruta, datos in (
            (CARTERA, self.parquet(rut_emisor=["96812960", None])),
            (BIENES, self.parquet(rol=pa.array([None], pa.string()), comuna=["Ñuñoa"])),
            ("derivados.parquet", self.parquet(direccion=["compra"])),
            ("corredoras_bolsa_maestro.parquet", self.parquet(rut=["8674048"])),
            ("notas.md", b"los EMI- y BIEN- se rotan"),
        ):
            self.assertFalse(p.motivos(ruta, datos, frozenset()), ruta)


@unittest.skipUnless(shutil.which("git-filter-repo"), "requiere git-filter-repo")
class PurgaTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.sh("init", "-q", "--bare", "-b", "main", "remoto.git", en=self.dir)
        self.sh("clone", "-q", "remoto.git", "trabajo", en=self.dir)
        self.trabajo = self.dir / "trabajo"
        self.sh("checkout", "-q", "-B", "main")
        self.publicar("BIEN-0123456789ab", False, "Seguros: mes\n\nCo-authored-by: " + AJENO)
        self.sh("push", "-q", "origin", "main", "main:refs/heads/otra")

    def sh(self, *args, en=None):
        return subprocess.run(["git", "-c", "user.name=Otra Persona", "-c", "user.email=otra@example.com", *args],
                              cwd=en or self.trabajo, check=True, text=True, capture_output=True).stdout.strip()

    def publicar(self, seudonimo, con_sal, mensaje):
        ruta = self.trabajo / BIENES
        ruta.parent.mkdir(parents=True, exist_ok=True)
        pq.write_table(pa.table({"property_id": [seudonimo]}), ruta)
        for m in p.MANIFIESTOS:
            (self.trabajo / m).parent.mkdir(parents=True, exist_ok=True)
            (self.trabajo / m).write_text(json.dumps({"periodos": {"2026-11": {"seudonimos_con_sal": con_sal}}}))
        self.sh("add", "-A")
        self.sh("commit", "-q", "-m", mensaje)

    def purgar(self, *args):
        self.copia = self.dir / "purga.git"
        shutil.rmtree(self.copia, ignore_errors=True)
        self.sh("clone", "-q", "--mirror", "remoto.git", "purga.git", en=self.dir)
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return p.main([str(self.copia), *args])

    def rotar(self):
        self.publicar("BIEN-ffffffffffff", True, "Privacidad: rota")
        self.publicar("BIEN-eeeeeeeeeeee", True, "Seguros: mes siguiente")
        self.sh("push", "-q", "origin", "main")

    def test_se_niega_antes_de_rotar(self):
        with self.assertRaises(SystemExit):
            self.purgar("--apply")

    def test_purga_y_publica(self):
        viejo = self.sh("rev-parse", f"main:{BIENES}")
        self.rotar()
        intermedio = self.sh("rev-parse", f"main~1:{BIENES}")
        self.assertEqual(self.purgar("--apply"), 0)
        subprocess.run(["sh", str(self.copia / "publicar.sh")], check=True, capture_output=True)
        limpio = self.dir / "limpio.git"
        self.sh("clone", "-q", "--mirror", f"file://{self.dir}/remoto.git", str(limpio), en=self.dir)
        objetos = p.objetos(limpio, "--all")
        self.assertNotIn(viejo, objetos)
        self.assertIn(intermedio, objetos)
        self.assertEqual(self.sh("rev-parse", "main^{tree}", en=limpio), self.sh("rev-parse", "main^{tree}"))
        registro = self.sh("log", "--all", "--format=%an%ae%cn%ce%B", en=limpio)
        self.assertNotIn("otra@example.com", registro.lower())

    def test_no_pisa_lo_publicado_despues_del_clon(self):
        self.rotar()
        self.assertEqual(self.purgar("--apply"), 0)
        self.publicar("BIEN-dddddddddddd", True, "Seguros: otro mes")
        self.sh("push", "-q", "origin", "main")
        antes = self.sh("for-each-ref", en=self.dir / "remoto.git")
        r = subprocess.run(["sh", str(self.copia / "publicar.sh")], capture_output=True)
        self.assertNotEqual(r.returncode, 0)
        self.assertEqual(self.sh("for-each-ref", en=self.dir / "remoto.git"), antes)


if __name__ == "__main__":
    unittest.main()
