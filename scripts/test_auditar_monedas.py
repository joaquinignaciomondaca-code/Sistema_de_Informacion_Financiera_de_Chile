"""Pruebas del inventario de monedas: la tabla de reglas, la cobertura y las guardias.

Lo que se prueba no es el inventario en sí (ese cambia con los datos), sino las reglas que lo
sostienen: que todo código observado tenga unidad y conversión declaradas, que las guardias
distingan una moneda sin serie de una moneda desconocida, y que ningún objeto quede sin grupo.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

import auditar_monedas as a

DICCIONARIO = Path(__file__).resolve().parents[1] / "docs" / "reproducibilidad" / "diccionario.json"


class TablaDeMonedas(unittest.TestCase):
    def test_normaliza_mayusculas_y_espacios(self):
        self.assertEqual(a.normalizar(" prom "), "PROM")
        self.assertEqual(a.normalizar(None), "")

    def test_conoce_las_monedas_que_el_proyecto_convierte(self):
        for codigo in ("$$", "CLP", "PROM", "USD", "EUR", "UF"):
            self.assertTrue(a.es_conocida(codigo), codigo)
            self.assertTrue(a.unidad_de(codigo), codigo)
            self.assertTrue(a.conversion_de(codigo), codigo)

    def test_no_conoce_un_codigo_inventado(self):
        self.assertFalse(a.es_conocida("JPY"))
        self.assertEqual(a.familia_de("JPY"), "")

    def test_las_familias_separan_lo_convertible_de_lo_que_no(self):
        self.assertEqual(a.familia_de("PROM"), "usd")
        self.assertEqual(a.familia_de("EUR"), "eur")
        self.assertEqual(a.familia_de("UF"), "uf")
        self.assertEqual(a.familia_de("COP"), "otra")
        self.assertEqual(a.familia_de("-"), "sin")

    def test_el_motor_de_cotejo_sabe_convertir_las_familias_dolar_y_euro(self):
        # Si alguien agrega un código de dólar acá y no en el motor (o al revés), la guardia
        # tiene que poder detectarlo: esta prueba fija el contrato de los dos lados.
        dolares = [c for c in a.MONEDAS if a.familia_de(c) == "usd"]
        euros = [c for c in a.MONEDAS if a.familia_de(c) == "eur"]
        self.assertTrue(set(dolares) <= set(a.MONEDAS_DOLAR))
        self.assertTrue(set(euros) <= set(a.MONEDAS_EURO))
        if a.motor is not None:
            self.assertTrue(set(dolares) <= set(a.motor.MONEDAS_DOLAR))
            self.assertTrue(set(euros) <= set(a.motor.MONEDAS_EURO))


class Columnas(unittest.TestCase):
    def test_reconoce_los_montos(self):
        columnas = ["valorizacion_miles_mf", "importe_clp", "monto_arriendo_uf", "valor_mercado_miles_mf"]
        self.assertEqual(a.columnas_monetarias(columnas), columnas)

    def test_no_confunde_codigos_ni_porcentajes_ni_monedas_con_montos(self):
        columnas = ["codigo_valorizacion", "pct_activo_fondo", "moneda_liquidacion", "moneda", "run_fondo"]
        self.assertEqual(a.columnas_monetarias(columnas), [])

    def test_las_personas_no_son_plata(self):
        # `ocupados_miles_personas` entra por el nombre: por eso macro_mercado_laboral se declara
        # en el grupo no_monetaria en lugar de quedar sin grupo.
        self.assertEqual(a.grupo_de("macro_mercado_laboral"), "no_monetaria")


class RegistroDeGrupos(unittest.TestCase):
    def test_ningun_objeto_esta_en_dos_grupos(self):
        vistos = [objeto for grupo in a.GRUPOS.values() for objeto in grupo["objetos"]]
        self.assertEqual(len(vistos), len(set(vistos)))

    def test_cada_grupo_declara_unidad_y_moneda(self):
        for clave, grupo in a.GRUPOS.items():
            self.assertTrue(grupo["unidad"], clave)
            self.assertTrue(grupo["moneda"], clave)
            self.assertTrue(grupo["objetos"], clave)

    def test_los_grupos_con_moneda_variable_declaran_donde_esta(self):
        for clave in ("unidad_registro_ffmm", "unidad_registro_fi"):
            self.assertIn("registro", a.GRUPOS[clave], clave)

    def test_todo_objeto_con_montos_y_parquet_tiene_grupo(self):
        if not DICCIONARIO.exists():
            self.skipTest("falta el diccionario publicado")
        datos = json.loads(DICCIONARIO.read_text(encoding="utf-8"))["datos"]
        sin_grupo = [
            tabla["id"]
            for tabla in datos
            if a.columnas_monetarias([c["name"] for c in tabla.get("columnas", [])]) and a.grupo_de(tabla["id"]) is None
        ]
        self.assertEqual(sin_grupo, [], f"objetos con montos sin grupo de moneda declarado: {sin_grupo}")


class Guardias(unittest.TestCase):
    def _fila(self, objeto: str, grupo: str, codigos: str) -> dict[str, str]:
        return {
            "objeto": objeto,
            "grupo": grupo,
            "columnas_monetarias": "valor_miles_mf",
            "unidad": "",
            "donde_esta_la_moneda": "",
            "conversion": "",
            "codigos_observados": codigos,
            "filas": "1",
            "monto_mm": "1.0",
        }

    def test_un_codigo_desconocido_donde_es_la_unidad_falla(self):
        filas = [self._fila("ffmm_balance", "unidad_columna", "JPY=sin regla")]
        fallas, _notas = a.problemas(filas, [], [])
        self.assertEqual(len(fallas), 1)
        self.assertIn("JPY", fallas[0])

    def test_un_codigo_desconocido_en_la_moneda_del_instrumento_no_falla(self):
        # En esas tablas el monto está en pesos: la moneda del instrumento es informativa.
        filas = [self._fila("seguros_extranjeros", "instrumento", "JPY=sin regla")]
        fallas, _notas = a.problemas(filas, [], [])
        self.assertEqual(fallas, [])

    def test_una_moneda_sin_serie_de_cambio_es_un_aviso_no_una_falla(self):
        filas = [self._fila("fi_cartera_nacional", "unidad_registro_fi", "$$=peso chileno; COP=peso colombiano")]
        fallas, notas = a.problemas(filas, [], [])
        self.assertEqual(fallas, [])
        self.assertTrue(any("COP" in n for n in notas))

    def test_una_fila_sin_moneda_falla(self):
        filas = [self._fila("ffmm_balance", "unidad_columna", "-=sin moneda informada por la fuente")]
        fallas, _notas = a.problemas(filas, [], [])
        self.assertEqual(len(fallas), 1)
        self.assertIn("no declara moneda", fallas[0])

    def test_un_objeto_sin_parquet_queda_como_aviso(self):
        fallas, notas = a.problemas([], [], ["bancos_balance"])
        self.assertEqual(fallas, [])
        self.assertTrue(any("bancos_balance" in n for n in notas))


class Documento(unittest.TestCase):
    def test_reemplaza_solo_la_seccion_generada(self):
        texto = f"# Título\n\nprosa\n\n{a.INICIO}\n\nviejo\n\n{a.FIN}\n\ncola\n"
        nuevo = a.reemplazar_seccion(texto, "nuevo")
        self.assertIn("nuevo", nuevo)
        self.assertNotIn("viejo", nuevo)
        self.assertTrue(nuevo.startswith("# Título"))
        self.assertTrue(nuevo.endswith("cola\n"))

    def test_falla_si_faltan_los_marcadores(self):
        with self.assertRaises(ValueError):
            a.reemplazar_seccion("sin marcadores", "nuevo")

    def test_la_seccion_inventaria_los_tres_casos(self):
        filas = [
            {
                "objeto": "ffmm_cartera_nacional",
                "grupo": "unidad_registro_ffmm",
                "columnas_monetarias": "v",
                "unidad": "miles de la moneda funcional del fondo",
                "donde_esta_la_moneda": "registro",
                "conversion": "PROM: × dólar",
                "codigos_observados": "PROM=dólar",
                "filas": "1",
                "monto_mm": "2.0",
            },
            {
                "objeto": "seguros_extranjeros",
                "grupo": "instrumento",
                "columnas_monetarias": "valor_compra_clp",
                "unidad": "peso chileno",
                "donde_esta_la_moneda": "moneda del instrumento",
                "conversion": "no requiere",
                "codigos_observados": "GBP=libra esterlina",
                "filas": "1",
                "monto_mm": "",
            },
            {
                "objeto": "bancos_balance",
                "grupo": "fija_clp",
                "columnas_monetarias": "importe_clp",
                "unidad": "peso chileno",
                "donde_esta_la_moneda": "no declara",
                "conversion": "no requiere conversión",
                "codigos_observados": "",
                "filas": "",
                "monto_mm": "",
            },
        ]
        seccion = a.render_seccion(filas)
        self.assertIn("ffmm_cartera_nacional", seccion)
        self.assertIn("seguros_extranjeros", seccion)
        self.assertIn("bancos_balance", seccion)
        self.assertEqual(seccion.count("###"), 3)


if __name__ == "__main__":
    unittest.main()
