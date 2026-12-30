"""Pruebas de _es_medida (build_estado_claves): el rol manda sobre el tipo.

Regresión de la extracción del cierre anidado en construir() a función de
módulo: la regla es «una clave de puras medidas deduplica, no identifica»,
y un RUT (BIGINT) identifica aunque sea numérico.

  python -m unittest scripts.test_build_estado_claves
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]  # scripts/ -> raíz del repositorio
sys.path.insert(0, str(RAIZ))

from scripts import build_estado_claves as bec  # noqa: E402


class EsMedidaTest(unittest.TestCase):
    def setUp(self):
        self.roles = {"rut": "identifica", "monto": "métrica principal", "saldo": "metrica secundaria"}
        self.tipos = {
            "rut": "BIGINT",
            "monto": "DOUBLE",
            "saldo": "VARCHAR",
            "otro_numero": "INTEGER",
            "texto": "VARCHAR",
        }

    def test_el_rol_manda_sobre_el_tipo(self):
        self.assertFalse(bec._es_medida("rut", self.roles, self.tipos))
        self.assertTrue(bec._es_medida("monto", self.roles, self.tipos))
        self.assertTrue(bec._es_medida("saldo", self.roles, self.tipos))

    def test_sin_rol_manda_el_tipo(self):
        self.assertTrue(bec._es_medida("otro_numero", self.roles, self.tipos))
        self.assertFalse(bec._es_medida("texto", self.roles, self.tipos))
        self.assertFalse(bec._es_medida("ausente", self.roles, self.tipos))


if __name__ == "__main__":
    unittest.main()
