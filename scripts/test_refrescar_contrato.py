"""Pruebas del refresco unificado del contrato derivado.

La condición de carrera que motivó el script no se puede reproducir aquí con git real, pero
sí sus dos invariantes: la cadena se corre completa y en orden, y una cabeza que se mueve a
mitad de camino descarta el intento en vez de publicar una mezcla.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from scripts import refrescar_contrato as r  # noqa: E402
from scripts.cadena_contrato import CADENA  # noqa: E402


class RefrescoTest(unittest.TestCase):
    def test_la_cadena_lleva_las_metricas_y_termina_auditando(self):
        """`build_metricas_publicadas` debe ir antes de publicar, no después del commit."""
        self.assertIn("build_metricas_publicadas.py", CADENA)
        self.assertLess(CADENA.index("build_download_catalog.py"),
                        CADENA.index("build_metricas_publicadas.py"))
        self.assertLess(CADENA.index("build_metricas_publicadas.py"),
                        CADENA.index("auditar_contrato.py"))
        self.assertEqual(CADENA[-1], "auditar_contrato.py")

    def test_el_aviso_de_privacidad_se_sincroniza_antes_de_sellar_el_html(self):
        """Los totales de la fuente se escriben antes de que `build_metadatos` selle el HTML.

        El 2026-11-09 el registro FinTech de la CMF pasó de 267 a 268 prestadores y
        `web_audit` se puso en rojo en `main`: el aviso declaraba la cifra vieja. Si
        el paso va después de `build_metadatos`, el HTML publicado queda una alta
        atrás aunque el Markdown esté al día.
        """
        self.assertIn("build_privacidad_cifras.py", CADENA)
        self.assertLess(CADENA.index("build_privacidad_cifras.py"),
                        CADENA.index("build_metadatos.py"))

    def test_las_cifras_de_la_portada_se_escriben_entre_los_datos_y_el_sello(self):
        """El 2026-12-23 el catálogo pasó de 21 millones de filas y la portada seguía en 20."""
        for antes in ("build_download_catalog.py", "build_estado_claves.py"):
            self.assertLess(CADENA.index(antes), CADENA.index("build_cifras_portada.py"))
        self.assertLess(CADENA.index("build_cifras_portada.py"), CADENA.index("build_metadatos.py"))

    @unittest.skipUnless(shutil.which("node"), "requiere node")
    def test_una_cifra_vieja_de_la_portada_se_detecta_y_se_corrige(self):
        with tempfile.TemporaryDirectory() as tmp:
            copia = Path(tmp)
            (copia / "scripts").mkdir()
            for f in ("scripts/audit_cifras.js", "scripts/build_cifras_portada.py", "README.md", "docs/index.html",
                      *(f"docs/js/{n}.js" for n in ("download_catalog", "estado_claves", "alcance", "portada"))):
                (copia / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(RAIZ / f, copia / f)

            def correr(*args):
                return subprocess.run([sys.executable, str(copia / "scripts/build_cifras_portada.py"), *args],
                                      capture_output=True).returncode
            html = copia / "docs/index.html"
            self.assertEqual(correr(), 0)
            bueno = html.read_text(encoding="utf-8")
            viejo = re.sub(r'(data-alcance="visible\.filas">)[^<]*', r"\1más de 3 millones", bueno)
            viejo = re.sub(r'(data-calidad="repetidas">)[^<]*', r"\g<1>7", viejo)
            self.assertNotEqual(viejo, bueno)
            html.write_text(viejo, encoding="utf-8")
            self.assertEqual(correr("--check"), 1)
            self.assertEqual(correr(), 0)
            self.assertEqual(html.read_text(encoding="utf-8"), bueno)
            self.assertEqual(correr("--check"), 0)

    def test_corre_todos_los_generadores_y_verifica_cada_uno(self):
        llamadas = []

        def correr(script, *args):
            llamadas.append((script, args))

        with mock.patch.object(r, "correr", correr), \
             mock.patch.object(r, "cpu", return_value="abc"):
            self.assertTrue(r.intento(verificar=True))
        # `auditar_contrato.py` se invoca siempre con `--check`: no genera, audita.
        generadores = [s for s, args in llamadas if not args]
        self.assertEqual(generadores, [s for s in CADENA if s != "auditar_contrato.py"])
        self.assertIn(("auditar_contrato.py", ("--check",)), llamadas)
        verificados = [s for s, args in llamadas if args == ("--check",)]
        self.assertIn("build_metricas_publicadas.py", verificados)
        self.assertIn("build_api.py", verificados)
        # `verificar_claves.py` no genera artefactos: no tiene `--check` que correr.
        self.assertNotIn("verificar_claves.py", verificados)

    def test_si_la_cabeza_se_mueve_se_descarta_el_intento(self):
        """Publicar medio contrato es peor que no publicar: se rehace desde cero."""
        cabezas = iter(["aaa", "bbb"])

        def correr(script, *args):
            del script, args

        with mock.patch.object(r, "correr", correr), \
             mock.patch.object(r, "cpu", lambda: next(cabezas, "bbb")):
            self.assertFalse(r.intento(verificar=False))

    def test_reintenta_y_termina_fallando_si_la_rama_no_deja_de_moverse(self):
        with mock.patch.object(r, "intento", lambda verificar: False), \
             mock.patch.object(r.time, "sleep", lambda s: None), \
             mock.patch("builtins.print"):
            self.assertEqual(r.main(["--intentos", "3"]), 1)
        with mock.patch.object(r, "intento", lambda verificar: True), \
             mock.patch("builtins.print"):
            self.assertEqual(r.main([]), 0)

    def test_un_generador_que_falla_no_se_reintenta_con_los_mismos_datos(self):
        """Nueve corridas de 30 min se gastaron repitiendo un error que no podía cambiar."""
        llamadas = []

        def intento(verificar):
            llamadas.append(verificar)
            raise r.PasoFallido("build_metadatos.py --check (código 1)")

        with mock.patch.object(r, "intento", intento), \
             mock.patch.object(r, "cpu", return_value="abc"), mock.patch("builtins.print"):
            self.assertEqual(r.main(["--intentos", "5"]), r.RC_DETERMINISTA)
        self.assertEqual(len(llamadas), 1)

    def test_si_la_rama_se_movio_el_fallo_si_se_reintenta(self):
        """Un generador puede leer datos a medio publicar: con cabeza nueva se vuelve a medir."""
        cabezas = iter(["aaa", "bbb", "bbb"])
        resultados = iter([r.PasoFallido("build_api.py (código 1)"), True])

        def intento(verificar):
            del verificar
            v = next(resultados)
            if isinstance(v, Exception):
                raise v
            return v

        with mock.patch.object(r, "intento", intento), \
             mock.patch.object(r, "cpu", lambda: next(cabezas)), \
             mock.patch.object(r.time, "sleep", lambda s: None), mock.patch("builtins.print"):
            self.assertEqual(r.main(["--intentos", "3"]), 0)

    def test_el_workflow_corta_ante_el_codigo_determinista(self):
        flujo = (RAIZ / ".github" / "workflows" / "contrato_publicado.yml").read_text(encoding="utf-8")
        self.assertRegex(flujo, rf'"\$rc" -eq {r.RC_DETERMINISTA} \]; then exit 1')


class SitemapTest(unittest.TestCase):
    def test_el_mapa_usa_la_portada_que_se_va_a_escribir(self):
        """Leer la portada del disco dejaba el mapa una pasada atrás y al `--check` en rojo."""
        from scripts import build_metadatos as m

        nueva = m.INDICE.read_text(encoding="utf-8").replace('"dateModified"', '"viejo"') \
            + '<script>{"dateModified": "2031-02-03"}</script>'
        self.assertIn("<lastmod>2031-02-03</lastmod>", m.sitemap({m.INDICE: nueva}))
        self.assertNotIn("2031-02-03", m.sitemap())

    def test_las_fechas_son_del_dato_y_no_de_la_regeneracion(self):
        from scripts import build_metadatos as m

        cat = {"generado": "2026-12-23", "objetos": [{"ultima_actualizacion": "2026-12-18"},
                                                     {"ultima_actualizacion": None}]}
        self.assertEqual(m.ultimo_dato(cat), "2026-12-18")

    def test_sin_verificar_omite_la_pasada_de_check(self):
        vistos = []

        def correr(script, *args):
            vistos.append(args)

        with mock.patch.object(r, "correr", correr), \
             mock.patch.object(r, "cpu", return_value="abc"):
            r.intento(verificar=False)
        # El único `--check` permitido es el del auditor, que siempre audita.
        self.assertEqual(len(vistos), len(CADENA))
        self.assertEqual(vistos.count(("--check",)), 1)


if __name__ == "__main__":
    unittest.main()
