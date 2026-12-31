"""Pruebas del cotejo de agregados publicados.

El cotejo es una afirmación pública: «nuestro total está a X % del que publica la
fuente». Si el registro se lee mal, si una tolerancia se interpreta al revés o si
un veredicto se cae de la tabla, el informe miente sin que nadie lo note. Estas
pruebas fijan tres cosas: que el registro se valide antes de usarse, que el
veredicto dependa de la tolerancia declarada y que el informe muestre todas las
anclas, incluidas las que no se pudieron calcular.
"""

from __future__ import annotations

import csv
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from scripts import cotejar_agregados as c  # noqa: E402


def ancla(**cambios) -> c.Ancla:
    """Un ancla mínima para probar veredictos sin tocar Parquet."""
    base = {
        "id": "prueba",
        "sector": "ffmm",
        "metrica": c.METRICAS["ffmm_inversiones_total"],
        "parametro": "",
        "periodo": "2025-06",
        "valor_publicado": 100.0,
        "unidad": "miles de millones de pesos",
        "comparabilidad": "directa",
        "fuente": "fuente de prueba",
        "url_publicacion": "https://ejemplo.invalid/informe.pdf",
        "fecha_publicacion": "2025-12-31",
        "tolerancia_rel": 0.01,
        "nota": "nota de prueba",
    }
    base.update(cambios)
    return c.Ancla(**base)


class RegistroTest(unittest.TestCase):
    def test_registro_publicado_es_valido(self):
        anclas = c.leer_registro()
        self.assertGreaterEqual(len(anclas), 3)
        self.assertEqual(len({a.id for a in anclas}), len(anclas))

    def test_registro_publicado_declara_fuente_y_periodo(self):
        for a in c.leer_registro():
            self.assertTrue(a.fuente, a.id)
            # Algunas fuentes publican su informe solo por http (la AFM, por ejemplo): lo que se
            # exige es una URL absoluta que se pueda volver a abrir, no el esquema.
            self.assertTrue(a.url_publicacion.startswith(("https://", "http://")), a.id)
            self.assertTrue(c._periodo_valido(a.periodo), a.id)
            self.assertIn(a.comparabilidad, c.COMPARABILIDADES, a.id)

    def _leer(self, filas: list[dict[str, str]]) -> list[c.Ancla]:
        with tempfile.TemporaryDirectory() as tmp:
            ruta = Path(tmp) / "agregados.csv"
            with ruta.open("w", encoding="utf-8", newline="") as f:
                escritor = csv.DictWriter(f, fieldnames=c.CAMPOS_REGISTRO)
                escritor.writeheader()
                for fila in filas:
                    escritor.writerow({**dict.fromkeys(c.CAMPOS_REGISTRO, ""), **fila})
            return c.leer_registro(ruta)

    def _fila(self, **cambios) -> dict[str, str]:
        fila = {
            "id": "a1",
            "sector": "ffmm",
            "metrica": "ffmm_inversiones_total",
            "parametro": "",
            "periodo": "2025-06",
            "valor_publicado": "86437",
            "unidad": "miles de millones de pesos",
            "comparabilidad": "directa",
            "fuente": "f",
            "url_publicacion": "https://ejemplo.invalid/x.pdf",
            "fecha_publicacion": "2025-12-31",
            "tolerancia_rel": "0.01",
            "nota": "n",
        }
        fila.update(cambios)
        return fila

    def test_lee_una_fila_minima(self):
        anclas = self._leer([self._fila()])
        self.assertEqual(len(anclas), 1)
        self.assertEqual(anclas[0].valor_publicado, 86437.0)
        self.assertEqual(anclas[0].tolerancia_rel, 0.01)

    def test_id_repetido_falla(self):
        with self.assertRaises(ValueError) as ctx:
            self._leer([self._fila(), self._fila()])
        self.assertIn("repetido", str(ctx.exception))

    def test_metrica_desconocida_falla(self):
        with self.assertRaises(ValueError) as ctx:
            self._leer([self._fila(metrica="inventada")])
        self.assertIn("métrica desconocida", str(ctx.exception))

    def test_metrica_con_parametro_exige_parametro(self):
        with self.assertRaises(ValueError) as ctx:
            self._leer([self._fila(metrica="ffmm_inversiones_agf", parametro="")])
        self.assertIn("exige 'parametro'", str(ctx.exception))

    def test_periodo_invalido_falla(self):
        for periodo in ("2025-13", "2025-6", "junio 2025"):
            with self.assertRaises(ValueError):
                self._leer([self._fila(periodo=periodo)])

    def test_tolerancia_no_numerica_falla(self):
        with self.assertRaises(ValueError) as ctx:
            self._leer([self._fila(tolerancia_rel="1 %")])
        self.assertIn("tolerancia_rel", str(ctx.exception))

    def test_comparabilidad_invalida_falla(self):
        with self.assertRaises(ValueError) as ctx:
            self._leer([self._fila(comparabilidad="casi")])
        self.assertIn("comparabilidad", str(ctx.exception))

    def test_registro_ausente_falla(self):
        with self.assertRaises(ValueError):
            c.leer_registro(Path(tempfile.gettempdir()) / "no-existe-agregados.csv")

    def test_metricas_del_registro_existen(self):
        for a in c.leer_registro():
            self.assertIn(a.metrica.clave, c.METRICAS)

    def test_placeholders_del_sql_calzan_con_periodos_y_parametro(self):
        # Si una métrica declara mal cuántas veces enlaza el período, DuckDB falla en
        # tiempo de ejecución y el ancla queda «no calculable» sin decir por qué.
        for metrica in c.METRICAS.values():
            esperados = metrica.periodos + (metrica.parametros if metrica.parametro else 0)
            self.assertEqual(metrica.sql.count("?"), esperados, metrica.clave)

    def test_el_codigo_de_dolar_del_registro_esta_contemplado(self):
        # El registro marca los fondos en dólares con PROM (codificación SEIL). Si la lista
        # de monedas a convertir no lo incluye, el total de la industria vuelve a quedar ~11 %
        # abajo sin que ninguna prueba falle: la suma mezclaría monedas en silencio.
        self.assertIn("PROM", c.MONEDAS_DOLAR)

    def test_las_metricas_de_monto_convierten_la_moneda(self):
        for clave in ("ffmm_inversiones_total", "ffmm_inversiones_agf"):
            sql = c.METRICAS[clave].sql
            self.assertIn(c.DOLAR_OBSERVADO.split("/")[-1], sql, clave)
            self.assertIn("moneda", sql.lower(), clave)

    def test_las_metricas_de_estados_financieros_no_mezclan_contextos(self):
        # `fi_balance` trae en el mismo período el saldo actual y el comparativo al cierre anterior:
        # sumar los dos contextos infla el activo de la industria 77 %. La métrica tiene que filtrarlo.
        for clave in ("fi_inversiones_total", "fi_fondos_con_eeff", "fi_agf_con_eeff"):
            self.assertIn("PeriodoActual", c.METRICAS[clave].sql, clave)
        # En fondos mutuos el comparativo viene en otra columna (`valor_anterior_miles_mf`), no en
        # filas duplicadas: por eso su cuenta se lee sin filtro de contexto.
        self.assertNotIn("valor_anterior", c.METRICAS["ffmm_patrimonio_neto"].sql)

    def test_las_metricas_de_fondos_de_inversion_agrupan_por_rut(self):
        # Con razón social salen 71 nombres para 47 administradoras.
        self.assertIn("rut_agf", c.METRICAS["fi_agf_con_eeff"].sql)

    def test_cada_metrica_declara_objetos_del_contrato(self):
        for metrica in c.METRICAS.values():
            self.assertTrue(metrica.objetos, metrica.clave)
            self.assertTrue(metrica.sql.strip().lower().startswith(("select", "with")), metrica.clave)


class VeredictoTest(unittest.TestCase):
    def test_dentro_de_tolerancia_calza(self):
        r = c.Resultado(ancla=ancla(tolerancia_rel=0.01), valor_local=100.5)
        self.assertEqual(r.veredicto, "calza")

    def test_justo_en_la_tolerancia_calza(self):
        r = c.Resultado(ancla=ancla(tolerancia_rel=0.10), valor_local=110.0)
        self.assertEqual(r.veredicto, "calza")

    def test_fuera_de_tolerancia_difiere(self):
        r = c.Resultado(ancla=ancla(tolerancia_rel=0.01), valor_local=88.0)
        self.assertEqual(r.veredicto, "difiere")
        self.assertAlmostEqual(r.diferencia_rel, -0.12)

    def test_no_comparable_gana_al_calculo(self):
        r = c.Resultado(ancla=ancla(comparabilidad="no_comparable"), valor_local=1.0)
        self.assertEqual(r.veredicto, "no_comparable")
        self.assertIsNotNone(r.diferencia_rel)

    def test_sin_valor_local_es_no_calculable(self):
        r = c.Resultado(ancla=ancla(), valor_local=None, error="boom")
        self.assertEqual(r.veredicto, "no_calculable")
        self.assertIsNone(r.diferencia)

    def test_valor_publicado_cero_no_divide(self):
        r = c.Resultado(ancla=ancla(valor_publicado=0.0), valor_local=5.0)
        self.assertIsNone(r.diferencia_rel)
        self.assertEqual(r.veredicto, "no_calculable")


class InformeTest(unittest.TestCase):
    def resultados(self) -> list[c.Resultado]:
        return [
            c.Resultado(ancla=ancla(id="calza", valor_publicado=100.0), valor_local=100.5),
            c.Resultado(ancla=ancla(id="difiere", valor_publicado=100.0), valor_local=88.0),
            c.Resultado(
                ancla=ancla(id="rota", comparabilidad="no_comparable", nota="no se puede comparar"),
                valor_local=1.0,
            ),
            c.Resultado(ancla=ancla(id="sin_datos"), valor_local=None, error="falta el Parquet"),
        ]

    def test_markdown_muestra_todas_las_anclas(self):
        md = c.render_markdown(self.resultados())
        for ident in ("calza", "difiere", "rota", "sin_datos"):
            self.assertIn(ident, md)

    def test_markdown_separa_diferencias_de_no_comparables(self):
        md = c.render_markdown(self.resultados())
        self.assertIn("## Diferencias abiertas", md)
        self.assertIn("## Anclas no comparables", md)
        self.assertIn("## Anclas no calculables", md)
        self.assertIn("falta el Parquet", md)

    def test_markdown_resume_los_conteos(self):
        md = c.render_markdown(self.resultados())
        self.assertIn("calzan 1", md)
        self.assertIn("difieren 1", md)

    def test_csv_tiene_una_fila_por_ancla_y_columnas_declaradas(self):
        filas = c.filas_csv(self.resultados())
        self.assertEqual(len(filas), 4)
        for fila in filas:
            self.assertEqual(tuple(fila), c.CAMPOS_SALIDA)
        self.assertEqual(filas[0]["veredicto"], "calza")
        self.assertEqual(filas[3]["valor_local"], "")

    def test_csv_relativo_es_relegible(self):
        fila = c.filas_csv([c.Resultado(ancla=ancla(), valor_local=88.0)])[0]
        self.assertAlmostEqual(float(fila["diferencia_rel"]), -0.12, places=6)
        self.assertEqual(fila["valor_local"], "88.00")


class SinParquetTest(unittest.TestCase):
    def test_sin_outputs_todo_queda_no_calculable(self):
        with tempfile.TemporaryDirectory() as tmp:
            resultados = c.cotejar([ancla()], ruta_docs=Path(tmp))
        self.assertEqual([r.veredicto for r in resultados], ["no_calculable"])


if __name__ == "__main__":
    unittest.main()
