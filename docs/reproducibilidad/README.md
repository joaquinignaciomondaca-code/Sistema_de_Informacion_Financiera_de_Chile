# Reproducibilidad

Archivos planos para consultar y auditar aspectos concretos de la publicación,
sin depender del JavaScript de la web. Se generan con:

```
python3 scripts/construir_reproducibilidad.py
```

Se publican junto al sitio, pero no todos son consumidos directamente por la
interfaz. `diccionario.csv` y `diccionario.json` se derivan del mismo
`docs/js/data_dictionary.js` que alimenta el Diccionario; los demás son artefactos
complementarios para inspeccionar archivos y cobertura.

| Archivo | Qué trae y de dónde sale |
|---|---|
| `diccionario.csv` | Cada columna de cada tabla: tipo, rol, significado y criterio contable (1640 columnas en 90 tablas). Los campos descriptivos/editoriales proceden del diccionario mantenido en el repositorio. |
| `diccionario.json` | El mismo contenido estructurado en JSON, para cargarlo con pandas o DuckDB. |
| `inventario_fuentes.csv` | Ruta, tamaño y SHA-256 de los archivos Parquet/JSON de datos y metadata bajo `docs/outputs`; se incluye el conteo de filas cuando está disponible. Excluye `indice_busqueda.json`, que es un artefacto de interfaz con su propio control. |
| `cobertura_por_periodo.csv` | Registros por tabla y periodo, leídos de los manifiestos de publicación. |
| `validacion_resumen.csv` | Fuente, norma, modalidad, primer y último periodo estructurados, rango editorial, periodos, registros y ruta por objeto. Combina metadatos del manifiesto/diccionario con conteos de manifiestos; **no contiene resultados de pruebas, tolerancias ni una certificación de calidad**. |

## Cómo se verifica un archivo

1. Descarga un Parquet de la pestaña Descargas.
2. Calcula su SHA-256: `sha256sum archivo.parquet` (o `shasum -a 256` en macOS).
3. Compáralo con la columna `sha256` de `inventario_fuentes.csv` para esa ruta.

La coincidencia indica que el archivo coincide con el artefacto descrito en este
inventario. No demuestra que su contenido sea semánticamente correcto ni que una
versión anterior siga disponible en el hosting.

## Cotejo con lo que la fuente publica agregada

Los tres archivos anteriores describen la publicación. Estos tres la contrastan con
un número externo:

| Archivo | Qué trae y de dónde sale |
|---|---|
| `monedas.md` | El documento de la unidad de los montos: qué trae cada tabla, dónde está declarada su moneda y cómo se pasa a pesos. Se lee **antes** de sumar cualquier columna de plata. |
| `monedas.csv` | El inventario que respalda ese documento: una fila por objeto con montos, su grupo de moneda y los códigos que aparecen de verdad en los datos. |
| `agregados_cmf_ffmm_tabla3_2025-06.csv` | La tabla 3 del informe de la CMF transcrita a mano (AGF, patrón local, tipo de fondo, monto y partícipes), para desagregar la diferencia por categoría. |
| `agregados_cmf.csv` | El **registro de anclas**: cada fila es un número que la fuente publica agregado (un total de industria, un conteo de entidades) con su período, unidad, fuente, URL, fecha y tolerancia. Se escribe a mano; una ancla no se inventa. |
| `cotejo_agregados.csv` | Una fila por ancla: lo publicado, lo recalculado sobre los Parquet publicados, la diferencia absoluta y relativa, el veredicto (`calza`, `difiere`, `no_comparable`, `no_calculable`) y la métrica usada. |
| `cotejo_agregados.md` | El mismo cotejo en Markdown, con las diferencias abiertas explicadas una por una y el perímetro declarado de cada ancla. |

Se generan con:

```
python3 scripts/cotejar_agregados.py             # escribe los dos artefactos
python3 scripts/cotejar_agregados.py --check      # sólo valida el registro de anclas
python3 scripts/cotejar_agregados.py --estricto   # sale 1 si un ancla queda fuera de tolerancia
```

`comparabilidad` distingue tres casos, y la distinción es el punto: `directa` (mismo
concepto, misma unidad, mismo perímetro), `aproximada` (mismo concepto con un perímetro
que no calza exacto, explicado en `nota`) y `no_comparable` (el desacuerdo de perímetro
es conocido y el ancla se conserva como detector, no como prueba). Una diferencia en un
ancla `directa` es una pregunta sobre los datos; en una `aproximada`, sobre el perímetro.
Hoy las siete anclas de fondos mutuos calzan y ninguna queda en `no_comparable`: la de
Security pasó a `aproximada` cuando la métrica por marca —que busca el texto en el nombre
del fondo y no solo en la AGF— reprodujo la fila con 0,9 % de diferencia.

### Sumar montos entre fondos exige convertir la moneda

`valorizacion_miles_mf` viene en miles de la **moneda funcional del fondo**, y en el
registro conviven dos: `$$` (pesos) y `PROM` (dólar, codificación SEIL). Sumar la columna
entre fondos sin mirar la moneda mezcla unidades y deja el total de la industria mutua
**11 % abajo**; es la primera diferencia que encontró este cotejo. Por eso las métricas de
monto del motor convierten los fondos en dólares con el dólar observado del cierre del
período (`macro/macro_dolar_observado.parquet`, ya publicado en el proyecto). Con eso el
total de junio de 2025 queda en +0,06 % de lo que publica la CMF. La tasa es una decisión
declarada: con el promedio del mes el mismo total queda en −0,04 %.

`agregados_cmf_ffmm_tabla3_2025-06.csv` conserva la transcripción de la tabla 3 del
informe de la CMF (monto y partícipes por AGF y tipo de Circular 1578): fue lo que
localizó la causa, porque los tipos sin tramo en dólares calzaban al decimal y los otros no.

### La moneda también se verifica

`scripts/auditar_monedas.py` mantiene el registro de grupos de moneda: cada objeto con montos se
declara en `unidad_columna` (la fila trae su moneda), `unidad_registro` (el monto va en miles de la
moneda funcional de la entidad), `instrumento` (la columna `moneda` describe el instrumento y el
monto ya está en pesos), `fija_clp`/`fija_uf` (la unidad está en el nombre) o `no_monetaria`. El
script lee los Parquet y **falla** si un objeto con montos no está declarado o si en una tabla donde
la moneda es la unidad del monto aparece un código que la regla no conoce; avisa cuando una divisa
no tiene serie de tipo de cambio en el proyecto (COP, BRL, GBP…) o cuando un objeto declarado no
tiene Parquet publicado.

```
python3 scripts/auditar_monedas.py            # verifica; sale 1 si hay algo sin declarar
python3 scripts/auditar_monedas.py --escribir  # regenera monedas.csv y la sección del .md
```

El cotejo no certifica calidad: un ancla que calza muestra que dos caminos independientes
hacia el mismo fenómeno llegan al mismo número, y una que no calza deja la diferencia a la
vista con su magnitud. El detalle del primer ejercicio —qué se descartó y qué queda
abierto— está en [`archive/notas/cotejo_agregados_cmf_2026-12-31.md`](../../archive/notas/cotejo_agregados_cmf_2026-12-31.md).

## Alcance y límites

Estos archivos documentan aspectos de la base publicada; no son una capa
armonizada para investigación y sus controles no constituyen un sello general
de calidad. Los campos editoriales (por ejemplo, significado, norma o modalidad)
y las mediciones derivadas de manifiestos se distinguen por su fuente; no se
debe inferir una propiedad no documentada a partir de filas o de una clave.

`scripts/construir_snapshot_academico.py` puede armar una copia local con fecha,
hashes y documentación. Ejecutarlo no publica el snapshot, no crea un DOI y no
garantiza recuperar archivos históricos que no se hayan conservado aparte.
