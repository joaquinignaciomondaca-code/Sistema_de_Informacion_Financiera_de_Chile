#!/usr/bin/env python3
"""Genera los artefactos de reproducibilidad que se publican en la web.

El diccionario de la web es bueno para navegar, pero un investigador necesita
poder descargar la documentación y auditarla: este script deja en
`docs/reproducibilidad/` (y por lo tanto en el sitio y en el repositorio) cinco
archivos planos, regenerables con un solo comando:

  * `diccionario.csv` / `diccionario.json`
      Cada columna de cada tabla: tipo, rol, significado y criterio contable.
      Se levanta desde `docs/js/data_dictionary.js`, que es la misma fuente que
      usa el diccionario de la web (así no hay dos versiones que se separen).

  * `inventario_fuentes.csv`
      Archivos Parquet y JSON de datos/metadata bajo `docs/outputs/`, con peso y
      SHA-256. Omite índices de interfaz que tienen su propio generador y control.
      El hash permite comparar una descarga con el artefacto inventariado, pero
      no valida el significado de sus datos.

  * `cobertura_por_periodo.csv`
      Registros por tabla y periodo, según los manifiestos que se publican
      junto a los datos. Es la respuesta corta a «¿desde cuándo hay datos y
      cuántos por mes o trimestre?».

  * `validacion_resumen.csv`
      Una fila por objeto: fuente y otros metadatos declarados, modalidad,
      extremos de periodo normalizados, rango editorial, registros y ruta. No
      lista resultados de pruebas ni tolerancias; es un resumen descriptivo,
      no un certificado de calidad.

Estos artefactos documentan la publicación, pero no reemplazan los datos de las
fuentes ni prueban por sí solos su validez semántica. Parte de los campos del
diccionario y del manifiesto son metadatos editoriales curados; los conteos,
hashes y cobertura se derivan de archivos/manifiestos según cada artefacto.

Requisitos:
  * `node` (para volcar el diccionario tal como lo carga el navegador).
  * `pyarrow` (opcional): sin él no se cuentan las filas reales de cada Parquet,
    y ese campo queda vacío en vez de inventarse.

Uso:
    python3 scripts/construir_reproducibilidad.py           # escribe los archivos
    python3 scripts/construir_reproducibilidad.py --check   # falla si están desactualizados
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date

try:  # pyarrow es opcional: sin él sólo se pierde el conteo de filas por archivo
    import pyarrow.parquet as pq
except Exception:  # pragma: no cover - entorno sin pyarrow
    pq = None

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
SALIDA = os.path.join(DOCS, "reproducibilidad")
OUTPUTS = os.path.join(DOCS, "outputs")
DATA_MANIFEST = os.path.join(ROOT, "data_manifest.json")
DICCIONARIO_JS = os.path.join(DOCS, "js", "data_dictionary.js")

# Volcado del diccionario: se evalúa el mismo arreglo que carga el navegador.
VOLCADO_JS = r"""
const fs = require("fs");
const src = fs.readFileSync(process.argv[2], "utf8");
const ini = src.indexOf("const DATA_DICTIONARY = [");
const fin = src.indexOf("\n];", ini);
if (ini < 0 || fin < 0) { console.error("no se encontró DATA_DICTIONARY"); process.exit(1); }
const arr = src.slice(src.indexOf("[", ini), fin + 2);
process.stdout.write(JSON.stringify(eval(arr)));
"""


def leer_json(ruta: str) -> dict:
    with open(ruta, encoding="utf-8") as fh:
        return json.load(fh)


def escribir(ruta: str, contenido: str) -> None:
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    with open(ruta, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(contenido)


def csv_texto(encabezado: list[str], filas: list[list]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(encabezado)
    w.writerows(filas)
    return buf.getvalue()


# ---------------------------------------------------------------------------
# 1. Diccionario de datos
# ---------------------------------------------------------------------------
def cargar_diccionario() -> list[dict]:
    """Las tablas documentadas, tal como las lee el diccionario de la web."""
    if not shutil.which("node"):
        print("  [aviso] sin node en el PATH: no se puede volcar el diccionario", file=sys.stderr)
        return []
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as tmp:
        tmp.write(VOLCADO_JS)
        temporal = tmp.name
    try:
        proc = subprocess.run(["node", temporal, DICCIONARIO_JS], capture_output=True, text=True)
        if proc.returncode != 0:
            print(f"  [aviso] node no pudo volcar el diccionario: {proc.stderr.strip()}", file=sys.stderr)
            return []
        return json.loads(proc.stdout)
    finally:
        os.unlink(temporal)


def diccionario_csv(tablas: list[dict]) -> str:
    filas = []
    for tabla in tablas:
        for col in tabla.get("columnas", []) or []:
            filas.append(
                [
                    tabla.get("name", ""),
                    tabla.get("viewName", ""),
                    tabla.get("sector", ""),
                    tabla.get("norma", ""),
                    col.get("name", ""),
                    col.get("type", ""),
                    col.get("role", ""),
                    (col.get("significado", "") or "").replace("\n", " ").strip(),
                    col.get("contable", ""),
                ]
            )
    return csv_texto(
        ["tabla", "vista", "sector", "norma", "columna", "tipo", "rol", "significado", "criterio_contable"],
        filas,
    )


def diccionario_json(tablas: list[dict]) -> str:
    documento = {
        "generado": date.today().isoformat(),
        "origen": "docs/js/data_dictionary.js (misma fuente que el diccionario de la web)",
        "tablas": len(tablas),
        "columnas": sum(len(t.get("columnas", []) or []) for t in tablas),
        "datos": tablas,
    }
    return json.dumps(documento, ensure_ascii=False, indent=2) + "\n"


# ---------------------------------------------------------------------------
# 2. Inventario de archivos publicados (con SHA-256)
# ---------------------------------------------------------------------------
def sha256(ruta: str) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as fh:
        for bloque in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(bloque)
    return h.hexdigest()


def filas_parquet(ruta: str):
    if pq is None:
        return None
    try:
        return pq.ParquetFile(ruta).metadata.num_rows
    except Exception:
        return None


def inventario() -> str:
    filas = []
    for actual, _, archivos in os.walk(OUTPUTS):
        for nombre in sorted(archivos):
            if not (nombre.endswith(".parquet") or nombre.endswith(".json")):
                continue
            ruta = os.path.join(actual, nombre)
            rel = os.path.relpath(ruta, DOCS).replace(os.sep, "/")
            # El índice estático de búsqueda es un artefacto de interfaz, no una
            # fuente de datos; tiene su propio builder/--check y debe quedar fuera
            # para que su hash no dependa del orden entre ambos generadores.
            if rel == "outputs/indice_busqueda.json":
                continue
            partes = os.path.relpath(ruta, OUTPUTS).split(os.sep)
            sector = partes[0] if len(partes) > 1 else ""
            tabla = partes[1] if len(partes) > 2 else os.path.splitext(nombre)[0]
            periodo = os.path.splitext(nombre)[0] if len(partes) > 2 and nombre.endswith(".parquet") else ""
            filas.append(
                [
                    rel,
                    sector,
                    tabla,
                    periodo,
                    os.path.getsize(ruta),
                    sha256(ruta),
                    "" if filas_parquet(ruta) is None else filas_parquet(ruta),
                ]
            )
    filas.sort()
    return csv_texto(["archivo", "sector", "tabla", "periodo", "bytes", "sha256", "filas"], filas)


# ---------------------------------------------------------------------------
# 3. Cobertura por periodo (según los manifiestos publicados)
# ---------------------------------------------------------------------------
def cobertura() -> str:
    filas = []
    for actual, _, archivos in os.walk(OUTPUTS):
        if "manifest.json" not in archivos:
            continue
        ruta = os.path.join(actual, "manifest.json")
        try:
            manifesto = leer_json(ruta)
        except Exception as exc:
            print(f"aviso: manifiesto ilegible omitido ({ruta}): {type(exc).__name__}: {exc}")
            continue
        periodos = manifesto.get("periodos") if isinstance(manifesto, dict) else None
        if not isinstance(periodos, dict):
            continue
        sector = os.path.relpath(actual, OUTPUTS).split(os.sep)[0]
        for periodo in sorted(periodos):
            registros = periodos[periodo]
            if not isinstance(registros, dict):
                continue
            for tabla, conteo in sorted((registros.get("registros") or {}).items()):
                if not isinstance(conteo, (int, float)):
                    continue
                filas.append([sector, tabla, periodo, int(conteo)])
    filas.sort()
    return csv_texto(["sector", "tabla", "periodo", "registros"], filas)


# ---------------------------------------------------------------------------
# 4. Resumen de validación por tabla
# ---------------------------------------------------------------------------
def validacion(tablas_diccionario: list[dict]) -> str:
    manifesto = leer_json(DATA_MANIFEST)
    por_vista = {t.get("view_name") or t.get("id"): t for t in tablas_diccionario}

    # Cobertura por (sector, tabla) desde los manifiestos, para el ruto real.
    rango: dict[tuple[str, str], dict] = {}
    for actual, _, archivos in os.walk(OUTPUTS):
        if "manifest.json" not in archivos:
            continue
        try:
            datos = leer_json(os.path.join(actual, "manifest.json"))
        except Exception as exc:
            print(
                f"aviso: manifiesto ilegible omitido ({os.path.join(actual, 'manifest.json')}): {type(exc).__name__}: {exc}"
            )
            continue
        periodos = datos.get("periodos") if isinstance(datos, dict) else None
        if not isinstance(periodos, dict):
            continue
        sector = os.path.relpath(actual, OUTPUTS).split(os.sep)[0]
        for periodo, detalle in periodos.items():
            if not isinstance(detalle, dict):
                continue
            for tabla, conteo in (detalle.get("registros") or {}).items():
                if not isinstance(conteo, (int, float)):
                    continue
                clave = (sector, tabla)
                info = rango.setdefault(clave, {"desde": periodo, "hasta": periodo, "periodos": 0, "filas": 0})
                info["desde"] = min(info["desde"], periodo)
                info["hasta"] = max(info["hasta"], periodo)
                info["periodos"] += 1
                info["filas"] += int(conteo)

    filas = []
    for tabla in manifesto.get("tables", []):
        vista = tabla.get("view_name") or tabla.get("id")
        doc = por_vista.get(vista, {})
        sector = tabla.get("sector", "")
        nombre_tabla = (tabla.get("name", "") or "").split(".")[-1]
        info = rango.get((sector, nombre_tabla))
        corte = str(tabla.get("corte", "") or "")
        manifiesto_tabla = {}
        ruta_manifest = tabla.get("file_parquet")
        if ruta_manifest:
            candidato = os.path.join(DOCS, ruta_manifest)
            if os.path.isfile(candidato):
                try:
                    manifiesto_tabla = leer_json(candidato)
                except Exception:
                    manifiesto_tabla = {}
        periodos_publicados = manifiesto_tabla.get("periodos")
        if isinstance(periodos_publicados, (list, dict)):
            periodos_publicados = sorted(str(p).strip() for p in periodos_publicados if str(p).strip())
        else:
            periodos_publicados = []

        # El corte es texto editorial (p. ej. «2024-12 a 2026-11»). Exponer
        # extremos separados para máquinas y conservar el texto completo aparte.
        extremos = []
        patron_periodo = r"(?<!\d)(\d{4}(?:-(?:0[1-9]|1[0-2])(?:-(?:0[1-9]|[12]\d|3[01]))?)?)(?!\d)"
        if " a " in corte:
            izquierda, derecha = corte.split(" a ", 1)
            for parte in (izquierda, derecha):
                match = re.search(patron_periodo, parte)
                extremos.append(match.group(1) if match else "")
        else:
            encontrados = re.findall(patron_periodo, corte)
            if encontrados:
                extremos = [encontrados[0], encontrados[-1]]
        primer_periodo = (
            info["desde"]
            if info
            else (periodos_publicados[0] if periodos_publicados else (extremos[0] if extremos else ""))
        )
        ultimo_periodo = (
            info["hasta"]
            if info
            else (periodos_publicados[-1] if periodos_publicados else (extremos[-1] if extremos else ""))
        )
        cantidad_periodos = info["periodos"] if info else (len(periodos_publicados) or "")
        filas.append(
            [
                tabla.get("name", ""),
                vista,
                sector,
                tabla.get("norma", ""),
                tabla.get("modo", ""),
                tabla.get("ultima_actualizacion", ""),
                primer_periodo,
                ultimo_periodo,
                corte,
                cantidad_periodos,
                info["filas"] if info else tabla.get("registros_reales", ""),
                tabla.get("file_parquet", ""),
                (doc.get("origen") or tabla.get("origen", "")).replace("\n", " ").strip(),
            ]
        )
    filas.sort()
    return csv_texto(
        [
            "tabla",
            "vista",
            "sector",
            "norma",
            "modo",
            "ultima_actualizacion",
            "primer_periodo",
            "ultimo_periodo",
            "rango_periodo",
            "periodos",
            "registros",
            "archivo",
            "fuente",
        ],
        filas,
    )


# ---------------------------------------------------------------------------
# 5. README de la carpeta
# ---------------------------------------------------------------------------
def readme(tablas: int, columnas: int) -> str:
    return f"""# Reproducibilidad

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
| `diccionario.csv` | Cada columna de cada tabla: tipo, rol, significado y criterio contable ({columnas} columnas en {tablas} tablas). Los campos descriptivos/editoriales proceden del diccionario mantenido en el repositorio. |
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
"""


# ---------------------------------------------------------------------------
# Salida
# ---------------------------------------------------------------------------
def construir() -> dict[str, str]:
    tablas = cargar_diccionario()
    columnas = sum(len(t.get("columnas", []) or []) for t in tablas)
    archivos = {
        "diccionario.csv": diccionario_csv(tablas),
        "diccionario.json": diccionario_json(tablas),
        "inventario_fuentes.csv": inventario(),
        "cobertura_por_periodo.csv": cobertura(),
        "validacion_resumen.csv": validacion(tablas),
        "README.md": readme(len(tablas), columnas),
    }
    return archivos


def main() -> int:
    parser = argparse.ArgumentParser(description="Genera los artefactos de reproducibilidad publicados en la web.")
    parser.add_argument("--check", action="store_true", help="falla si los archivos publicados están desactualizados")
    args = parser.parse_args()

    archivos = construir()

    if args.check:
        desactualizados = []
        for nombre, contenido in archivos.items():
            ruta = os.path.join(SALIDA, nombre)
            if not os.path.exists(ruta):
                desactualizados.append(f"{nombre} (no existe)")
                continue
            with open(ruta, encoding="utf-8", newline="\n") as fh:
                if fh.read() != contenido:
                    desactualizados.append(nombre)
        if desactualizados:
            print("Reproducibilidad desactualizada: " + ", ".join(desactualizados))
            print("Corre: python3 scripts/construir_reproducibilidad.py")
            return 1
        print(f"Reproducibilidad al día ({len(archivos)} archivos).")
        return 0

    for nombre, contenido in archivos.items():
        escribir(os.path.join(SALIDA, nombre), contenido)
        print(f"  {nombre}: {len(contenido.splitlines())} líneas")
    print(f"Listo: {len(archivos)} archivos en docs/reproducibilidad/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
