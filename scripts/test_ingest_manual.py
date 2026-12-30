"""Pruebas de validar_rut (pipelines/manual/ingest_manual_notes.py).

El módulo vive fuera de un paquete (sin __init__.py) y se carga por ruta.
La regresión fijada: el `except:` desnudo pasó a `except Exception`, así
que entradas basura devuelven False sin tragar interrupciones del proceso.

  python -m unittest scripts.test_ingest_manual
"""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]  # scripts/ -> raíz del repositorio
RUTA = RAIZ / "pipelines" / "manual" / "ingest_manual_notes.py"
spec = importlib.util.spec_from_file_location("ingest_manual_notes", RUTA)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class ValidarRutTest(unittest.TestCase):
    def test_rut_valido(self):
        self.assertTrue(mod.validar_rut("12.345.678-5"))
        self.assertTrue(mod.validar_rut("12345678-5"))

    def test_dv_incorrecto(self):
        self.assertFalse(mod.validar_rut("12.345.678-K"))
        self.assertFalse(mod.validar_rut("12.345.678-9"))

    def test_basura_no_explota(self):
        for malo in ["", " ", "abc", "12.345.678", None, 123, "x" * 100]:
            self.assertFalse(mod.validar_rut(malo), repr(malo))


if __name__ == "__main__":
    unittest.main()
