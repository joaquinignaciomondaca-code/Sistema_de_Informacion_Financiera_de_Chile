"""Pruebas de normalizar_vocabulario: ligaduras en bucles y reescrituras.

Cubre las funciones puras (texto -> texto) cuyos lambdas dentro de bucles
fueron corregidos por B023 (late binding): dos bloques seguidos con
etiquetas distintas obligan a que cada reemplazo use SU etiqueta, no la
última. Sin red ni archivos del repo: todo sintético.

  python -m unittest scripts.test_normalizar_vocabulario
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]  # scripts/ -> raíz del repositorio
sys.path.insert(0, str(RAIZ))

from scripts import normalizar_vocabulario as nv  # noqa: E402


class ReescribirGruposVisorTest(unittest.TestCase):
    def test_dos_bloques_con_etiquetas_distintas(self):
        vocab = {
            "tablas": [
                {"id": "vida_x", "sector": "vida"},
                {"id": "bancos_x", "sector": "bancos"},
            ],
            "sectores": {"vida": "Seguros de Vida", "bancos": "Bancos"},
        }
        texto = (
            '{ group: "Grupo viejo A",\n'
            '  id: "vida_x",\n'
            '  },\n'
            '{ group: "Grupo viejo B",\n'
            '  id: "bancos_x",\n'
            '  },\n'
        )
        contador: dict = {}
        salida = nv.reescribir_grupos_visor(texto, vocab, contador)
        self.assertIn('group: "Seguros de Vida"', salida)
        self.assertIn('group: "Bancos"', salida)
        self.assertNotIn("Grupo viejo", salida)
        self.assertEqual(contador.get("sector:vida"), 1)
        self.assertEqual(contador.get("sector:bancos"), 1)


class NormalizarNodosArbolTest(unittest.TestCase):
    def test_nodo_circular_renombra_id_y_etiqueta(self):
        vocab = {
            "tablas": [
                {"id": "bancos_lista_entidades", "sector": "bancos",
                 "tipo": "lista_entidades_registro"},
            ],
            "sectores": {"bancos": "Bancos"},
        }
        texto = (
            'id: "nodo_viejo",\n'
            '  type: "circular",\n'
            '  label: "Etiqueta vieja",\n'
            '  id: "bancos_lista_entidades",\n'
        )
        contador: dict = {}
        salida = nv.normalizar_nodos_arbol(texto, vocab, contador)
        self.assertIn('id: "cat_bancos_lista_entidades"', salida)
        self.assertIn('label: "Lista de Entidades · Registro"', salida)
        self.assertEqual(contador.get("nodo:nodo_viejo"), 1)


if __name__ == "__main__":
    unittest.main()
