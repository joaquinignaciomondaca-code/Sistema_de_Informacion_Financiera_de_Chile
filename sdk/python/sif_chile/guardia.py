"""Guardia de solo lectura para las consultas del SDK.

Es el mismo criterio que aplica la consola de la web (`docs/js/sql_guard.js`),
portado a Python. Sirve para que una consulta copiada de un tercero no altere la
sesión de quien la ejecuta:

    DROP VIEW agf_balance;                        → la tabla desaparece
    CREATE OR REPLACE VIEW agf_balance AS ...;    → la tabla muestra datos inventados
    SELECT ... INTO falso;                        → filas fabricadas

**No es una frontera de seguridad.** Quien quiera puede importar duckdb y
consultar los Parquet directamente; esto evita accidentes y enlaces hostiles,
no atacantes. La frontera real es que los archivos publicados son de solo
lectura y que el SDK nunca ejecuta SQL que no venga del usuario.

Se aplica **después** de quitar comentarios y literales, para que un valor que
contenga la palabra "drop" no bloquee una consulta legítima y para que un
comentario no pueda esconder una sentencia.

Sobre ese esqueleto se suma una segunda pasada sobre el AST de DuckDB, con el
mismo criterio que `servidor/guardia.py`: se rechazan las funciones de tabla
(`read_text`, `glob`, `read_parquet`, …), las funciones prohibidas y cualquier
relación que parezca una ruta de archivo (`FROM '/tmp/x.parquet'`). El
esqueleto solo no veía `read_text('/etc/passwd')` porque el literal se borra
antes de revisar; el AST sí. A diferencia del servidor no hay lista blanca de
relaciones ni de funciones: esto corre en la máquina del usuario, sobre su
propia sesión, y basta con bloquear efectos y lectura de archivos.
"""
from __future__ import annotations

import json
import re

# Sentencias que solo leen. Todo lo demás queda fuera.
PERMITIDAS = (
    "SELECT", "WITH", "VALUES", "TABLE", "DESCRIBE", "DESC", "SHOW",
    "EXPLAIN", "SUMMARIZE", "PRAGMA", "PIVOT", "UNPIVOT",
)

# Palabras que convierten una consulta en escritura aunque no vayan al inicio.
# `SELECT ... INTO tabla` crea una tabla (CTAS) sin que suene a escritura.
ESCRITURA_SUELTA = re.compile(r"\b(INTO|COPY|ATTACH|DETACH|INSTALL|LOAD)\b", re.I)

# Funciones con efectos o que leen archivos, red o configuración. Espejo de
# `servidor/guardia.py:PROHIBIDAS`; una prueba del servidor fija la paridad.
PROHIBIDAS = frozenset({
    "read_text", "read_blob", "read_parquet", "read_csv", "read_csv_auto",
    "read_json", "read_json_auto", "read_ndjson", "read_ndjson_auto",
    "read_avro", "read_arrow", "glob", "parquet_scan", "csv_scan", "json_scan",
    "ndjson_scan", "avro_scan", "arrow_scan", "sniff_csv", "parquet_metadata",
    "parquet_schema", "parquet_file_metadata", "csv_metadata",
    "sqlite_scan", "sqlite_attach", "postgres_scan", "postgres_attach",
    "mysql_scan", "mysql_attach", "odbc_scan", "delta_scan", "iceberg_scan",
    "iceberg_metadata", "query", "query_table", "from_text",
    "load_extension", "install_extension", "force_install", "attach",
    "detach", "copy", "export", "import", "ingest",
    "setseed", "nextval", "currval", "setvariable", "getvariable",
    "current_setting", "json_serialize_sql", "pg_sleep",
    "inet_client_addr", "inet_client_port", "inet_server_addr", "inet_server_port",
})

# Una relación «tabla» que en realidad nombra un archivo (con o sin ruta).
_ARCHIVO = re.compile(
    r"\.(parquet|csv|tsv|json|txt|xml|avro|duckdb|sqlite|db)$", re.I)


def limpiar(sql: str) -> str:
    """Quita comentarios y literales y deja el esqueleto de la sentencia."""
    s = "" if sql is None else str(sql)
    salida: list[str] = []
    i = 0
    while i < len(s):
        dos = s[i:i + 2]
        if dos == "--":
            fin = s.find("\n", i)
            i = len(s) if fin == -1 else fin + 1
            salida.append("\n")
            continue
        if dos == "/*":
            fin = s.find("*/", i + 2)
            i = len(s) if fin == -1 else fin + 2
            salida.append(" ")
            continue
        c = s[i]
        if c in ("'", '"'):
            cierre = c
            j = i + 1
            while j < len(s):
                if s[j] == cierre:
                    # '' dentro de un literal es una comilla escapada, no el cierre.
                    if cierre == "'" and j + 1 < len(s) and s[j + 1] == "'":
                        j += 2
                        continue
                    break
                # Sin caso especial para la barra: en DuckDB la barra NO escapa
                # la comilla en un literal estándar (solo '' duplica). Tratarla
                # como escape abría un bypass: el esqueleto veía
                # 'a\' ; DROP ...' como un solo literal y DuckDB ejecutaba dos
                # sentencias. Quien escriba E'…' con \' queda del lado estricto
                # (se rechaza de más, nunca de menos).
                j += 1
            salida.append(" " + "·" * max(1, j - i) + " ")
            i = j + 1
            continue
        salida.append(c)
        i += 1
    return "".join(salida)


def sentencias(esqueleto: str) -> list[str]:
    return [t.strip() for t in re.split(r";", esqueleto) if t.strip()]


def primera_palabra(sentencia: str) -> str:
    m = re.match(r"([A-Za-z_][A-Za-z0-9_]*)", sentencia)
    return m.group(1).upper() if m else ""


def _ctes(nodo) -> set[str]:
    """Nombres de CTE definidos en la consulta (incluidas las recursivas)."""
    nombres: set[str] = set()

    def walk(n) -> None:
        if isinstance(n, dict):
            if n.get("type") == "RECURSIVE_CTE_NODE" and n.get("cte_name"):
                nombres.add(str(n["cte_name"]).lower())
            mapa = n.get("cte_map")
            if isinstance(mapa, dict):
                for entrada in mapa.get("map") or []:
                    if isinstance(entrada, dict) and entrada.get("key"):
                        nombres.add(str(entrada["key"]).lower())
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)

    walk(nodo)
    return nombres


def _parece_archivo(nodo: dict) -> bool:
    """True si la relación nombra una ruta o un archivo con extensión de datos."""
    partes = [str(nodo.get(k) or "") for k in ("catalog_name", "schema_name", "table_name")]
    if any("/" in p or "\\" in p for p in partes):
        return True
    unido = ".".join(p for p in partes if p).lower()
    return bool(_ARCHIVO.search(unido))


def _revisar_nodos(nodo, ctes: set[str]) -> str:
    """Camina el AST buscando funciones de tabla/prohibidas y rutas como relación."""
    if isinstance(nodo, dict):
        tipo = nodo.get("type")
        if tipo == "TABLE_FUNCTION":
            fn = (nodo.get("function") or {}).get("function_name") or "tabla"
            return (
                f"La función de tabla «{fn}» no está permitida: el SDK no abre "
                "archivos, red ni otras bases. Consulta las vistas del contrato "
                "con sif.tabla() o sif.sql() sobre ellas."
            )
        if tipo == "FUNCTION":
            nombre = str(nodo.get("function_name") or "").lower()
            if nombre in PROHIBIDAS:
                return (
                    f"La función «{nombre}» no está permitida en el SDK: lee "
                    "archivos, red, configuración o tiene efectos."
                )
        elif tipo == "BASE_TABLE":
            if nodo.get("at_clause") is not None:
                return "No se acepta AT/VERSION sobre una relación."
            nombre = str(nodo.get("table_name") or "")
            if nombre.lower() not in ctes and _parece_archivo(nodo):
                return (
                    f"«{nombre}» parece un archivo, no una vista del contrato. "
                    "El SDK no lee archivos por SQL: usa sif.tabla() o "
                    "sif.descargar() para bajarlos."
                )
        for v in nodo.values():
            motivo = _revisar_nodos(v, ctes)
            if motivo:
                return motivo
    elif isinstance(nodo, list):
        for v in nodo:
            motivo = _revisar_nodos(v, ctes)
            if motivo:
                return motivo
    return ""


def _revisar_ast(sql: str) -> str:
    """Segunda pasada (AST de DuckDB). Devuelve motivo de rechazo o "".

    Las sentencias no serializables (EXPLAIN, PRAGMA, PIVOT) se devuelven sin
    revisión: ya pasaron el esqueleto y no se pueden caminar como AST (el
    servidor las rechaza del todo; acá se conserva el comportamiento previo
    del SDK, con la excepción de EXPLAIN ANALYZE, que sí ejecuta).
    """
    try:
        import duckdb
    except ImportError:
        return ""
    try:
        con = duckdb.connect()
        try:
            crudo = con.execute("SELECT json_serialize_sql(?)", [sql]).fetchone()[0]
        finally:
            con.close()
    except Exception:
        return "No se pudo analizar la consulta; el SDK la rechaza por seguridad."
    ast = json.loads(crudo)
    if ast.get("error"):
        if ast.get("error_type") == "not implemented":
            return ""
        return (
            "No se pudo analizar la consulta: "
            f"{str(ast.get('error_message', ''))[:160]}"
        )
    if len(ast.get("statements") or []) != 1:
        return "Solo se ejecuta una sentencia por vez."
    return _revisar_nodos(ast, _ctes(ast))


def validar(sql: str) -> tuple[bool, str]:
    """Devuelve (permitida, motivo). El motivo está escrito para mostrarse tal cual."""
    original = "" if sql is None else str(sql)
    if not original.strip():
        return False, "La consulta está vacía."

    partes = sentencias(limpiar(original))
    if not partes:
        return False, "La consulta está vacía o es solo un comentario."
    if len(partes) > 1:
        return False, (
            f"Solo se ejecuta una sentencia por vez y esta trae {len(partes)}. "
            "No se permite encadenar sentencias con «;»: ahí es donde una consulta "
            "inocente podría esconder un DROP o un INSERT."
        )

    sentencia = partes[0]
    verbo = primera_palabra(sentencia)
    if not verbo:
        return False, "No se reconoce el inicio de la consulta."
    if verbo not in PERMITIDAS:
        return False, (
            f"«{verbo}» no está permitido. Se aceptan consultas que empiecen con "
            f"{', '.join(PERMITIDAS[:6])} (entre otras de lectura). Nada de lo que "
            "escribas puede modificar los datos publicados, pero sí podría alterar "
            "lo que ves en tu propia sesión: por eso se bloquea."
        )
    hallada = ESCRITURA_SUELTA.search(sentencia)
    if hallada:
        return False, (
            f"La consulta empieza con «{verbo}» pero contiene «{hallada.group(1).upper()}», "
            "que escribe en la base (por ejemplo SELECT ... INTO crea una tabla). "
            "El SDK es de solo lectura."
        )
    if re.search(r"\bEXPLAIN\s+ANALYZE\b", sentencia, re.I):
        return False, (
            "«EXPLAIN ANALYZE» sí ejecuta la consulta, no solo muestra el plan: "
            "el SDK lo rechaza. Usa EXPLAIN a secas para ver el plan sin ejecutar."
        )
    motivo_ast = _revisar_ast(original)
    if motivo_ast:
        return False, motivo_ast
    return True, ""


def exigir(sql: str) -> str:
    """Valida y devuelve el SQL, o lanza ValueError con el motivo."""
    ok, motivo = validar(sql)
    if not ok:
        raise ValueError(motivo)
    return sql
