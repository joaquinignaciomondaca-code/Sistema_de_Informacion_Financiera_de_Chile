#!/usr/bin/env python3
"""Regresiones pequeñas del generador de resultados estáticos."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import duckdb

from build_resultados import _agregar_desempate, _escribir_utf8, _orden_superior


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


if __name__ == "__main__":
    unittest.main()
