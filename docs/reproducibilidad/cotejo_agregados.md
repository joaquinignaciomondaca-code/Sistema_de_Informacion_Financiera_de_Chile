# Cotejo de agregados publicados por la fuente

Generado por `scripts/cotejar_agregados.py` a partir de `docs/reproducibilidad/agregados_cmf.csv` (anclas declaradas a mano, con fuente y fecha) y de los Parquet publicados en `docs/outputs/`.

Un **ancla** es un número que la fuente publica agregado —un total de industria, un conteo de entidades— y que aquí se recalcula sumando nuestras filas desagregadas. El cotejo no prueba que los datos sean correctos: prueba si dos caminos independientes hacia el mismo fenómeno llegan al mismo número, y cuando no llegan, deja la diferencia a la vista con su perímetro declarado.

**7 anclas** · calzan 3 · difieren 3 · no comparables 1 · no calculables 0

| Ancla | Período | Publicado | Nuestro | Diferencia | Tolerancia | Perímetro | Veredicto |
|---|---|---:|---:|---:|---:|---|---|
| `cmf_ffmm_inversiones_total_2025-06` | 2025-06 | 86 437,00 | 76 628,00 | -11,35 % | ±1,0 % | directa | **difiere** |
| `cmf_ffmm_fondos_2025-06` | 2025-06 | 476,00 | 478,00 | +0,42 % | ±5,0 % | aproximada | **calza** |
| `cmf_ffmm_agf_2025-06` | 2025-06 | 22,00 | 23,00 | +4,55 % | ±10,0 % | aproximada | **calza** |
| `cmf_ffmm_inversiones_agf_banchile_2025-06` | 2025-06 | 20 469,00 | 17 694,04 | -13,56 % | ±1,0 % | directa | **difiere** |
| `cmf_ffmm_inversiones_agf_bancoestado_2025-06` | 2025-06 | 7 548,00 | 7 499,31 | -0,65 % | ±1,0 % | directa | **calza** |
| `cmf_ffmm_inversiones_agf_bci_2025-06` | 2025-06 | 10 385,00 | 8 999,82 | -13,34 % | ±1,0 % | directa | **difiere** |
| `cmf_ffmm_inversiones_agf_security_2025-06` | 2025-06 | 3 355,00 | 55,87 | -98,33 % | ±1,0 % | no_comparable | **no_comparable** |

## Diferencias abiertas

Cada diferencia es una pregunta, no una conclusión: puede ser perímetro de la fuente, unidad, o filas perdidas en la extracción. La columna «qué mirar» recuerda el perímetro declarado de cada ancla.

### `cmf_ffmm_inversiones_total_2025-06` — -11,35 %

- Publicado: **86 437,00** miles de millones de pesos · nuestro: **76 628,00**.
- Métrica local: `ffmm_inversiones_total` — Suma de la cartera nacional y extranjera de todos los fondos mutuos del período.
- Comparabilidad declarada: **directa**.
- Fuente: CMF — Estadísticas Comentadas: Fondos Mutuos en Chile 2025 (p. 4-5) — https://www.cmfchile.cl/portal/estadisticas/626/articles-99529_recurso_1.pdf
- Qué mirar: Cifra textual del informe: «A junio de 2025, la industria de FFMM totalizó inversiones por $86.437 miles de millones». Mismo concepto y misma unidad que la suma de cartera nacional y extranjera.

### `cmf_ffmm_inversiones_agf_banchile_2025-06` — -13,56 %

- Publicado: **20 469,00** miles de millones de pesos · nuestro: **17 694,04**.
- Métrica local: `ffmm_inversiones_agf` (parámetro «banchile») — Cartera total de los fondos de una AGF, buscada por texto en la razón social.
- Comparabilidad declarada: **directa**.
- Fuente: CMF — Estadísticas Comentadas: Fondos Mutuos en Chile 2025 (tabla 3, columnas de monto) — https://www.cmfchile.cl/portal/estadisticas/626/articles-99529_recurso_1.pdf
- Qué mirar: Suma de las columnas de monto de la fila «Banchile» de la tabla 3 (9.191+2.799+2.286+700+5.493). La marca no se comparte con otra AGF de nuestro registro, así que la atribución no explica la diferencia.

### `cmf_ffmm_inversiones_agf_bci_2025-06` — -13,34 %

- Publicado: **10 385,00** miles de millones de pesos · nuestro: **8 999,82**.
- Métrica local: `ffmm_inversiones_agf` (parámetro «bci asset management») — Cartera total de los fondos de una AGF, buscada por texto en la razón social.
- Comparabilidad declarada: **directa**.
- Fuente: CMF — Estadísticas Comentadas: Fondos Mutuos en Chile 2025 (tabla 3, columnas de monto) — https://www.cmfchile.cl/portal/estadisticas/626/articles-99529_recurso_1.pdf
- Qué mirar: Suma de las columnas de monto de la fila «Bci» de la tabla 3 (4.567+1.387+909+276+243+2.399+247+357).


## Anclas no comparables

Se conservan en el registro porque documentan un desacuerdo de perímetro conocido. El número se calcula y se muestra; no entra en el conteo de calces ni hace fallar `--estricto`.

- `cmf_ffmm_inversiones_agf_security_2025-06` — publicado 3 355,00, nuestro 55,87 (-98,33 %). Suma de la fila «Security» (924+599+878+109+222+623). Se conserva como detector de atribución, no como prueba: en nuestro registro la marca Security quedó repartida — los fondos Security de la AGF Security suman ~56 y los fondos de marca Security administrados por Bice suman ~2.479, y la suma de ambos (~2.535) tampoco reproduce la fila de la CMF.


## Cómo agregar un ancla

1. Copia el número tal como lo publica la fuente, con su período, su unidad y su URL.
2. Elige una métrica de `METRICAS` en `scripts/cotejar_agregados.py`; si no existe, escríbela en SQL sobre los Parquet de `docs/outputs/` y devuélvela en la unidad del registro.
3. Declara `comparabilidad` (`directa` o `aproximada`) y, si es aproximada, di en `nota` cuál es la diferencia de perímetro: es la parte que evita leer una diferencia de perímetro como un bug de datos.
4. Fija `tolerancia_rel` según el tipo de número: 1 % para un total de industria, 5-10 % para conteos.
5. Corre `python3 scripts/cotejar_agregados.py` y revisa el veredicto.
