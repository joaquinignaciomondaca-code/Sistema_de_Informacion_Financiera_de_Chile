"""La compuerta por monto, contra los dos meses que se publicaron incompletos y contra la historia."""
from __future__ import annotations

import unittest
from pathlib import Path

import pyarrow.parquet as pq

from pipelines.auto import control_monto as cm

SALIDAS = Path(__file__).resolve().parents[3] / "docs" / "outputs"


class EvaluarTest(unittest.TestCase):
    def test_octubre_de_2026_se_rechaza_aunque_este_el_92_por_ciento_de_las_companias(self):
        # 40 compañías; Penta Vida pesaba 12,3 % y EuroAmerica 2,0 %.
        antes = {"96812960": 12.3, "99279000": 2.0, **{f"c{n}": 85.7 / 38 for n in range(38)}}
        despues = {k: v for k, v in antes.items() if k.startswith("c")}
        self.assertGreater(len(despues) / len(antes), 0.90)
        problema, = cm.evaluar(antes, despues, 0.05)
        self.assertIn("96812960 (12.3%)", problema)
        self.assertIn("99279000 (2.0%)", problema)

    def test_una_fusion_no_se_rechaza(self):
        """Desaparece una compañía de 12 %, pero su cartera pasa a otra: el total se mantiene."""
        self.assertEqual(cm.evaluar({"a": 88, "b": 12}, {"a": 99.8}, 0.05), [])

    def test_una_entidad_relevante_que_nadie_absorbe_se_rechaza_bajo_el_umbral_del_total(self):
        self.assertIn("nadie absorbió", cm.evaluar({"a": 97, "b": 3}, {"a": 97}, 0.05)[0])

    def test_una_entidad_menor_que_deja_de_reportar_no_detiene(self):
        self.assertEqual(cm.evaluar({"a": 99.7, "b": 0.3}, {"a": 99.7}, 0.05), [])

    def test_sin_umbral_de_total_solo_vigila_ausencias(self):
        self.assertEqual(cm.evaluar({"a": 60, "b": 40}, {"a": 45, "b": 30}, None), [])
        self.assertTrue(cm.evaluar({"a": 60, "b": 40}, {"a": 60}, None))

    def test_sin_referencia_no_hay_nada_que_comparar(self):
        self.assertEqual(cm.evaluar({}, {"a": 1}, 0.05), [])

    def test_presente_con_monto_nulo_no_es_ausente(self):
        filas = [{"r": "1", "m": None}, {"r": "2", "m": float("nan")}, {"r": None, "m": 5}, {"r": "2", "m": 3}]
        self.assertEqual(cm.sumar(filas, "r", "m"), {"1": 0.0, "2": 3.0})


class ReleerTest(unittest.TestCase):
    def test_devuelve_los_ultimos_en_orden(self):
        periodos = {p: {} for p in ("2026-11", "2026-09", "2026-10", "2026-08")}
        self.assertEqual(cm.cierres_a_releer(periodos, 3), ["2026-09", "2026-10", "2026-11"])
        self.assertEqual(cm.cierres_a_releer(periodos, 0), [])

    def test_los_seudonimos_sin_sal_esperan_la_rotacion(self):
        periodos = {"2026-10": {}, "2026-11": {"seudonimos_con_sal": False}, "2026-12": {"seudonimos_con_sal": True}}
        self.assertEqual(cm.cierres_a_releer(periodos, 3, exige_sal=True), ["2026-12"])


class HistoriaPublicadaTest(unittest.TestCase):
    """Los umbrales solo sirven si dejan pasar todos los meses completos ya publicados."""

    @staticmethod
    def serie(carpeta: str, entidad: str, monto: str, extra: str | None = None):
        por_grupo: dict = {}
        for ruta in sorted((SALIDAS / carpeta).glob("*.parquet")):
            t = pq.read_table(ruta, columns=["periodo", entidad, monto, *([extra] if extra else [])])
            claves = ["periodo", entidad, *([extra] if extra else [])]
            for f in t.group_by(claves).aggregate([(monto, "sum")]).to_pylist():
                por_grupo.setdefault(f.get(extra), {}).setdefault(f["periodo"], {})[f[entidad]] = f[f"{monto}_sum"] or 0
        return por_grupo

    @staticmethod
    def rechazados(serie: dict, *umbrales) -> set[str]:
        ps = sorted(serie)
        return {b for a, b in zip(ps, ps[1:]) if cm.evaluar(serie[a], serie[b], *umbrales)}

    def test_seguros(self):
        series = self.serie("seguros/control_inversiones", "rut_aseguradora", "valor_final_m_clp", "sector")
        # 2026-10 deja de figurar cuando se republique completo; 2025-05, cuando se lea MetLife.
        self.assertLessEqual(self.rechazados(series["vida"], 0.05), {"2016-12", "2025-05", "2026-10"})
        self.assertEqual(self.rechazados(series["generales"], 0.05), set())

    def test_quitar_a_la_mayor_compania_del_ultimo_mes_se_detecta(self):
        vida = self.serie("seguros/control_inversiones", "rut_aseguradora", "valor_final_m_clp", "sector")["vida"]
        ultimo = vida[max(vida)]
        for rut in sorted(ultimo, key=ultimo.get, reverse=True)[:10]:
            with self.subTest(rut=rut):
                self.assertTrue(cm.evaluar(ultimo, {k: v for k, v in ultimo.items() if k != rut}, 0.05))

    def test_fondos(self):
        self.assertEqual(self.rechazados(
            self.serie("ffmm/cartera_nacional", "run_fondo", "valorizacion_miles_mf")[None], 0.05, 0.02), set())
        self.assertEqual(self.rechazados(
            self.serie("fi/cartera_nacional", "run_fondo", "valorizacion_miles_mf")[None], 0.08, 0.02), set())


if __name__ == "__main__":
    unittest.main()
