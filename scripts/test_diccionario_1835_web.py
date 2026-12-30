"""Pruebas de diccionario_1835: _columna_js y _actualiza_diccionario_web.

Fijan la salida exacta tras convertir el formato % a f-strings y ligar la
variable `nuevo` del bucle (B023): si el escape de comillas o el patrón de
columnas cambia, estas pruebas rompen antes que la web publicada.

  python -m unittest scripts.test_diccionario_1835_web
"""

from __future__ import annotations

import importlib.util
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]  # scripts/ -> raíz del repositorio
RUTA = RAIZ / "seguros" / "scripts" / "diccionario_1835.py"
spec = importlib.util.spec_from_file_location("diccionario_1835", RUTA)
dicc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dicc)

FILA = {
    "columna": "nombre_aseguradora",
    "tipo": "t",
    "decimales": 0,
    "descripcion": "Nombre de la compañía",
    "unidad": "",
}


class ColumnaJsTest(unittest.TestCase):
    def test_salida_exacta(self):
        self.assertEqual(
            dicc._columna_js(FILA),
            '      { name: "nombre_aseguradora", type: "VARCHAR", role: "Atributo", '
            'significado: "Nombre de la compañía.", contable: "No aplica" }',
        )

    def test_comillas_se_escapan(self):
        fila = {**FILA, "descripcion": 'Dice "hola" hoy'}
        self.assertIn('Dice \\"hola\\" hoy', dicc._columna_js(fila))


class ActualizaDiccionarioWebTest(unittest.TestCase):
    def test_reemplaza_el_bloque_de_columnas(self):
        texto = (
            "  {\n"
            '    id: "seguros_prueba_cartera",\n'
            '    registros: "viejo",\n'
            "    columnas: [\n"
            '      { name: "viejo" }\n'
            "    ]\n"
            "  },\n"
        )
        salida = dicc._actualiza_diccionario_web(texto, {"prueba_cartera": [FILA]})
        self.assertIn('name: "nombre_aseguradora"', salida)
        self.assertNotIn('name: "viejo"', salida)
        self.assertIn('registros: "viejo"', salida)


if __name__ == "__main__":
    unittest.main()
