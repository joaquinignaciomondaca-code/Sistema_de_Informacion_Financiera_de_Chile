#!/usr/bin/env python3
"""Regresiones pequeñas del generador de resultados estáticos."""
from __future__ import annotations

import tempfile
import json
import unittest
from pathlib import Path

import duckdb

from build_resultados import _agregar_desempate, _escribir_utf8, _orden_superior

RAIZ = Path(__file__).resolve().parent.parent


class OrdenResultados(unittest.TestCase):
    def test_desempate_va_antes_de_clausulas_finales(self):
        consultas = (
            "SELECT x FROM (VALUES (2), (1), (3)) t(x) ORDER BY x DESC OFFSET 1",
            "SELECT x FROM (VALUES (2), (1), (3)) t(x) ORDER BY x DESC LIMIT 2 OFFSET 1",
            "SELECT x FROM (VALUES (2), (1), (3)) t(x) ORDER BY x DESC OFFSET 1 FETCH NEXT 1 ROWS ONLY",
        )
        con = duckdb.connect()
        try:
            for sql in consultas:
                with self.subTest(sql=sql):
                    orden = _orden_superior(sql)
                    self.assertIsNotNone(orden)
                    ajustada = _agregar_desempate(sql, ["x"], orden)
                    filas = con.execute(ajustada).fetchall()
                    self.assertEqual(filas, [(2,), (1,)][:len(filas)])
        finally:
            con.close()

    def test_limit_y_comentarios_conservan_el_order_by(self):
        sql = "SELECT x FROM (VALUES (2), (1)) t(x) ORDER BY x DESC /* orden */ LIMIT 1"
        orden = _orden_superior(sql)
        ajustada = _agregar_desempate(sql, ["x"], orden)
        self.assertEqual(duckdb.sql(ajustada).fetchall(), [(2,)])

    def test_json_se_escribe_con_lf_y_utf8_sin_conversion_del_sistema(self):
        with tempfile.TemporaryDirectory() as temporal:
            destino = Path(temporal) / "resultado.json"
            contenido = '{"nombre":"Compañía"}\n'
            _escribir_utf8(destino, contenido)
            self.assertEqual(destino.read_bytes(), contenido.encode("utf-8"))


class SemanticaMonetaria(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        contrato = json.loads((RAIZ / "docs/api/v2/queries.json").read_text(encoding="utf-8"))
        cls.por_titulo = {consulta["titulo"]: consulta for consulta in contrato["consultas"]}

    def test_la_cartera_fi_separa_montos_por_moneda_funcional(self):
        consulta = next(c for titulo, c in self.por_titulo.items()
                        if titulo == "Cartera nacional por tipo de instrumento, último trimestre")
        sql = consulta["sql"].casefold()
        self.assertIn("left join fi_lista_entidades", sql)
        self.assertIn("f.moneda_funcional", sql)
        self.assertIn("sin moneda funcional informada", sql)
        resultado = json.loads((RAIZ / "docs/api/v2/resultados" / f"{consulta['id']}.json")
                               .read_text(encoding="utf-8"))
        self.assertIn("moneda_funcional", resultado["columnas"])

    def test_ffmm_no_suma_valorizaciones_sin_moneda_funcional(self):
        consulta = next(c for titulo, c in self.por_titulo.items()
                        if titulo.startswith("Cartera nacional por tipo de instrumento, último mes"))
        self.assertNotIn("sum(valorizacion_miles_mf)", consulta["sql"].casefold())


if __name__ == "__main__":
    unittest.main()
