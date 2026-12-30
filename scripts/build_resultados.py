#!/usr/bin/env python3
"""Publica el resultado de las 159 consultas como JSON estático (fase 3 de la ruta).

El SQL remoto de verdad —un DuckDB servido con Quack— necesita una máquina que
atienda conexiones, y este sitio es estático: GitHub Pages sirve archivos y no
ejecuta procesos; Actions no recibe tráfico entrante. Así que la fase 3 se
resuelve donde sí cabe: se calculan las consultas **en el build** y cada una se
publica como un archivo.

    docs/api/v2/resultados/{id}.json      columnas, filas y el SQL que las produjo
    docs/api/v2/resultados/index.json     qué hay, cuántas filas y cuánto pesa

Con eso, quien no quiere bajar 500 MB de Parquet (una planilla, un R, un agente
sin DuckDB) obtiene el número con un `curl` a una URL estable, y el resultado
lleva dentro su `data_release` para poder citarlo.

Medido sobre la edición 2026-10-23: 159 consultas en ~2 s y ~806 KB en total.

Uso:
    python3 scripts/build_resultados.py             # escribe los 159 archivos
    python3 scripts/build_resultados.py --check     # falla si están atrasados
"""
from __future__ import annotations

import argparse
import datetime as dt
import decimal
import hashlib
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs"
sys.path.insert(0, str(RAIZ / "scripts"))

from compatibilidad_resultados import ALIAS_IDS_RESULTADOS  # noqa: E402
from version_contrato import API_VERSION, VERSION_CONTRATO  # noqa: E402

V2 = DOCS / "api" / API_VERSION
SALIDA = V2 / "resultados"

BASE = "https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile"
# Tope de filas por resultado: el mismo criterio que el servidor MCP. Una
# consulta que devuelve más es una descarga, y para eso ya están los Parquet.
MAX_FILAS = 500
SIGNIFICADO_TRUNCADO = (
    "true solo cuando el generador recorta más de max_filas filas; un LIMIT del SQL "
    "forma parte de la consulta y no se refleja en este indicador."
)


def _json(valor):
    """JSON sin tipos de DuckDB, para que el archivo se lea con cualquier cosa."""
    if isinstance(valor, (dt.date, dt.datetime)):
        return valor.isoformat()
    if isinstance(valor, decimal.Decimal):
        return float(valor)
    return valor


def _conectar():
    import duckdb

    sql = (V2 / "views.sql").read_text(encoding="utf-8")
    # Hermético: `sif_base` apunta a esta copia de docs/, no a la URL que
    # publica views.sql. Antes se buscaba la URL de GitHub Pages y el
    # reemplazo quedó como no-op en silencio cuando views.sql pasó a usar
    # raw.githubusercontent: el --check comparaba los resultados del
    # checkout contra los Parquet remotos de main, y cualquier ingesta
    # programada rompía los PRs abiertos. Por eso esto busca la asignación
    # de la variable (no una URL concreta) y falla fuerte si desaparece.
    sql, reemplazos = re.subn(
        r"(SET VARIABLE sif_base\s*=\s*)'[^']*'",
        lambda m: f"{m.group(1)}'{DOCS}'",
        sql,
        count=1,
    )
    if reemplazos != 1:
        raise RuntimeError(
            "views.sql ya no declara SET VARIABLE sif_base; "
            "revisa _conectar antes de seguir en silencio."
        )
    con = duckdb.connect()
    con.execute(sql)
    return con


def _orden_superior(sql: str) -> tuple[int, int, int] | None:
    """Encuentra el ORDER BY exterior hasta LIMIT, OFFSET o FETCH."""
    profundidad = 0
    comilla = None
    comentario_linea = False
    comentario_bloque = False
    orden = None
    limite = None
    i = 0
    while i < len(sql):
        actual = sql[i]
        siguiente = sql[i + 1] if i + 1 < len(sql) else ""
        if comentario_linea:
            if actual in "\r\n":
                comentario_linea = False
            i += 1
            continue
        if comentario_bloque:
            if actual == "*" and siguiente == "/":
                comentario_bloque = False
                i += 2
            else:
                i += 1
            continue
        if comilla:
            if actual == comilla:
                if siguiente == comilla:
                    i += 2
                    continue
                comilla = None
            i += 1
            continue
        if actual == "-" and siguiente == "-":
            comentario_linea = True
            i += 2
            continue
        if actual == "/" and siguiente == "*":
            comentario_bloque = True
            i += 2
            continue
        if actual in ("'", '"', "`"):
            comilla = actual
            i += 1
            continue
        if actual == "(":
            profundidad += 1
            i += 1
            continue
        if actual == ")":
            profundidad = max(0, profundidad - 1)
            i += 1
            continue
        if profundidad == 0:
            if orden is None:
                match = re.match(r"order\s+by\b", sql[i:], flags=re.IGNORECASE)
                if match and (i == 0 or not (sql[i - 1].isalnum() or sql[i - 1] == "_")):
                    orden = (i, i + match.end())
                    i += match.end()
                    continue
            elif limite is None:
                match = re.match(r"(?:limit|offset|fetch)\b", sql[i:], flags=re.IGNORECASE)
                if match and (i == 0 or not (sql[i - 1].isalnum() or sql[i - 1] == "_")):
                    limite = i
                    break
        i += 1
    if orden is None:
        return None
    return orden[0], orden[1], limite if limite is not None else len(sql)


def _agregar_desempate(sql: str, columnas: list[str], orden: tuple[int, int, int]) -> str:
    """Añade desempates de salida al ORDER BY sin cambiar sus claves primarias."""
    _, despues_by, fin_orden = orden
    expresion = sql[despues_by:fin_orden].strip()
    if re.fullmatch(r"ALL(?:\s+(?:ASC|DESC))?(?:\s+NULLS\s+(?:FIRST|LAST))?", expresion, re.IGNORECASE):
        return sql
    desempates = ", ".join('"' + nombre.replace('"', '""') + '"' for nombre in columnas)
    if not desempates:
        return sql
    prefijo = sql[:fin_orden].rstrip()
    sufijo = sql[fin_orden:]
    separador = " " if sufijo and not sufijo[0].isspace() else ""
    return f"{prefijo}, {desempates}{separador}{sufijo}"


def _consulta(con, c: dict) -> dict:
    cuerpo = c["sql"].strip().rstrip(";")
    orden_superior = _orden_superior(cuerpo)
    if orden_superior:
        descripcion = con.execute(f"SELECT * FROM ({cuerpo}) LIMIT 0").description
        columnas = [d[0] for d in descripcion]
        cuerpo = _agregar_desempate(cuerpo, columnas, orden_superior)
        orden = ""
    else:
        orden = " ORDER BY ALL"
    resultado = con.execute(
        f"SELECT * FROM ({cuerpo}){orden} LIMIT {MAX_FILAS + 1}")
    columnas = [d[0] for d in resultado.description]
    filas = resultado.fetchall()
    truncado = len(filas) > MAX_FILAS
    filas = filas[:MAX_FILAS]
    return {
        "columnas": columnas,
        "filas": len(filas),
        "truncado": truncado,
        "datos": [[_json(v) for v in fila] for fila in filas],
    }


def _escribir_utf8(ruta: Path, contenido: str) -> None:
    """Escribe bytes UTF-8 idénticos en Windows y POSIX (incluido LF)."""
    ruta.write_bytes(contenido.encode("utf-8"))


def construir() -> tuple[dict[str, str], dict]:
    """Devuelve `{nombre: contenido}` y el índice. Determinista, sin `now()`."""
    catalogo = json.loads((V2 / "catalog.json").read_text(encoding="utf-8"))
    consultas = json.loads((V2 / "queries.json").read_text(encoding="utf-8"))["consultas"]
    con = _conectar()
    archivos: dict[str, str] = {}
    indice = []
    for c in consultas:
        cuerpo = _consulta(con, c)
        documento = {
            "contrato": "sif-api/resultado",
            "id": c["id"],
            "titulo": c["titulo"],
            "origen": c.get("origen"),
            "data_release": catalogo["data_release"],
            "generado": catalogo["generado"],
            "max_filas": MAX_FILAS,
            "significado_truncado": SIGNIFICADO_TRUNCADO,
            **cuerpo,
            "sql": c["sql"].strip(),
            "como_se_genera": "python3 scripts/build_resultados.py",
        }
        texto = json.dumps(documento, ensure_ascii=False, indent=1) + "\n"
        archivos[f"{c['id']}.json"] = texto
        indice.append({
            "id": c["id"],
            "titulo": c["titulo"],
            "origen": c.get("origen"),
            "filas": cuerpo["filas"],
            "columnas": cuerpo["columnas"],
            "truncado": cuerpo["truncado"],
            "bytes": len(texto.encode("utf-8")),
            "sha256": hashlib.sha256(texto.encode("utf-8")).hexdigest(),
            "url": f"/api/v2/resultados/{c['id']}.json",
        })

    # Los IDs anteriores siguen siendo rutas HTTP válidas. Cada archivo alias
    # contiene el resultado vigente y explica cuál es su ID canónico.
    for alias, canonico in ALIAS_IDS_RESULTADOS.items():
        contenido = archivos.get(f"{canonico}.json")
        if contenido is None:
            raise ValueError(f"El ID histórico {alias} apunta a una consulta inexistente: {canonico}")
        documento = json.loads(contenido)
        documento["id"] = alias
        documento["alias_de"] = canonico
        archivos[f"{alias}.json"] = json.dumps(documento, ensure_ascii=False, indent=1) + "\n"

    resumen = {
        "contrato": "sif-api/resultados",
        "version": VERSION_CONTRATO,
        "base": BASE,
        "data_release": catalogo["data_release"],
        "generado": catalogo["generado"],
        "total": len(indice),
        "filas": sum(i["filas"] for i in indice),
        "bytes": sum(i["bytes"] for i in indice),
        "truncadas": sum(1 for i in indice if i["truncado"]),
        "max_filas": MAX_FILAS,
        "significado_truncado": SIGNIFICADO_TRUNCADO,
        "aliases": ALIAS_IDS_RESULTADOS,
        "nota": ("Resultados calculados en el build sobre el mismo Parquet que publica el "
                 "sitio. No es SQL arbitrario: son las 159 consultas del catálogo, cada una "
                 "con su SQL a la vista para poder reproducirla o discutirla."),
        "como_se_genera": "python3 scripts/build_resultados.py",
        "consultas": indice,
    }
    return archivos, resumen


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="falla si los resultados están atrasados")
    args = ap.parse_args()

    archivos, resumen = construir()
    texto_indice = json.dumps(resumen, ensure_ascii=False, indent=1) + "\n"

    if args.check:
        problemas = []
        if not SALIDA.exists():
            problemas.append("falta la carpeta resultados/")
        for nombre, esperado in archivos.items():
            ruta = SALIDA / nombre
            if not ruta.exists():
                problemas.append(f"falta {nombre}")
            elif ruta.read_text(encoding="utf-8") != esperado:
                problemas.append(f"atrasado: {nombre}")
        indice = SALIDA / "index.json"
        if not indice.exists():
            problemas.append("falta index.json")
        elif indice.read_text(encoding="utf-8") != texto_indice:
            problemas.append("atrasado: index.json")
        sobran = ({p.name for p in SALIDA.glob("*.json")} - set(archivos) - {"index.json"}) \
            if SALIDA.exists() else set()
        for nombre in sorted(sobran):
            problemas.append(f"sobra {nombre}")
        for p in problemas[:15]:
            print(f"[FALLA] {p}")
        if problemas:
            print(f"\nRESULTADOS: {len(problemas)} archivo(s) fuera de fecha. "
                  f"Ejecuta: python3 scripts/build_resultados.py")
            print("Si vuelve a fallar con los archivos recién generados, la consulta no es "
                  "determinista: su ORDER BY tiene empates y el LIMIT elige filas distintas "
                  "en cada corrida. Añade un desempate al ORDER BY en docs/js/sidebar.js.")
            return 1
        print(f"RESULTADOS: {resumen['total']} consultas, {len(ALIAS_IDS_RESULTADOS)} aliases, "
              f"{resumen['filas']} filas y "
              f"{resumen['bytes']} B al día")
        return 0

    SALIDA.mkdir(parents=True, exist_ok=True)
    for viejo in SALIDA.glob("*.json"):
        viejo.unlink()
    for nombre, contenido in archivos.items():
        _escribir_utf8(SALIDA / nombre, contenido)
    _escribir_utf8(SALIDA / "index.json", texto_indice)
    print(f"Resultados: {resumen['total']} consultas · {len(ALIAS_IDS_RESULTADOS)} aliases · "
          f"{resumen['filas']} filas · "
          f"{resumen['bytes'] / 1024:.0f} KB · {resumen['truncadas']} truncada(s)")
    print(f"Índice: {(SALIDA / 'index.json').relative_to(RAIZ)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
