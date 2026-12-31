# Cotejo de agregados publicados por la fuente

Generado por `scripts/cotejar_agregados.py` a partir de `docs/reproducibilidad/agregados_cmf.csv` (anclas declaradas a mano, con fuente y fecha) y de los Parquet publicados en `docs/outputs/`.

Un **ancla** es un número que la fuente publica agregado —un total de industria, un conteo de entidades— y que aquí se recalcula sumando nuestras filas desagregadas. El cotejo no prueba que los datos sean correctos: prueba si dos caminos independientes hacia el mismo fenómeno llegan al mismo número, y cuando no llegan, deja la diferencia a la vista con su perímetro declarado.

**16 anclas** · calzan 16 · difieren 0 · no comparables 0 · no calculables 0

| Ancla | Período | Publicado | Nuestro | Diferencia | Tolerancia | Perímetro | Veredicto |
|---|---|---:|---:|---:|---:|---|---|
| `cmf_ffmm_inversiones_total_2025-06` | 2025-06 | 86 437,00 | 86 488,43 | +0,06 % | ±1,0 % | directa | **calza** |
| `cmf_ffmm_fondos_2025-06` | 2025-06 | 476,00 | 478,00 | +0,42 % | ±5,0 % | aproximada | **calza** |
| `cmf_ffmm_agf_2025-06` | 2025-06 | 22,00 | 23,00 | +4,55 % | ±10,0 % | aproximada | **calza** |
| `cmf_ffmm_inversiones_agf_banchile_2025-06` | 2025-06 | 20 469,00 | 20 477,31 | +0,04 % | ±1,0 % | directa | **calza** |
| `cmf_ffmm_inversiones_agf_bancoestado_2025-06` | 2025-06 | 7 548,00 | 7 549,08 | +0,01 % | ±1,0 % | directa | **calza** |
| `cmf_ffmm_inversiones_agf_bci_2025-06` | 2025-06 | 10 385,00 | 10 388,35 | +0,03 % | ±1,0 % | directa | **calza** |
| `cmf_ffmm_inversiones_agf_security_2025-06` | 2025-06 | 3 355,00 | 3 325,60 | -0,88 % | ±5,0 % | aproximada | **calza** |
| `cmf_ffmm_pct_deuda_2025-06` | 2025-06 | 64,90 | 64,91 | +0,01 % | ±1,0 % | directa | **calza** |
| `cmf_ffmm_pct_libre_inversion_2025-06` | 2025-06 | 28,40 | 28,52 | +0,41 % | ±1,0 % | directa | **calza** |
| `afm_ffmm_inversiones_2025-12` | 2025-12 | 89 515,50 | 89 200,17 | -0,35 % | ±1,0 % | directa | **calza** |
| `afm_ffmm_patrimonio_2025-12` | 2025-12 | 90 392,54 | 89 076,57 | -1,46 % | ±3,0 % | aproximada | **calza** |
| `cmf_fi_inversiones_2026-03` | 2026-03 | 40 639,00 | 39 814,38 | -2,03 % | ±3,0 % | aproximada | **calza** |
| `cmf_fi_fondos_2026-03` | 2026-03 | 902,00 | 896,00 | -0,67 % | ±5,0 % | aproximada | **calza** |
| `cmf_fi_agf_2026-03` | 2026-03 | 47,00 | 47,00 | +0,00 % | ±5,0 % | aproximada | **calza** |
| `cmf_seguros_inversiones_2026-03` | 2026-03 | 81,70 | 84,49 | +3,41 % | ±5,0 % | aproximada | **calza** |
| `cmf_seguros_companias_2026-03` | 2026-03 | 64,00 | 63,00 | -1,56 % | ±5,0 % | aproximada | **calza** |

## Cómo agregar un ancla

1. Copia el número tal como lo publica la fuente, con su período, su unidad y su URL.
2. Elige una métrica de `METRICAS` en `scripts/cotejar_agregados.py`; si no existe, escríbela en SQL sobre los Parquet de `docs/outputs/` y devuélvela en la unidad del registro.
3. Declara `comparabilidad` (`directa` o `aproximada`) y, si es aproximada, di en `nota` cuál es la diferencia de perímetro: es la parte que evita leer una diferencia de perímetro como un bug de datos.
4. Fija `tolerancia_rel` según el tipo de número: 1 % para un total de industria, 5-10 % para conteos.
5. Corre `python3 scripts/cotejar_agregados.py` y revisa el veredicto.
