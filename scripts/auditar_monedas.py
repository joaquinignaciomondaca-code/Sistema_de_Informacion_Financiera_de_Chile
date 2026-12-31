"""Inventario y guardia de las monedas en que vienen los montos publicados.

Por qué existe
--------------
El proyecto publica los montos en la unidad de la fuente, y la fuente no usa siempre la misma:
la cartera de un fondo mutuo viene en miles de **su** moneda funcional, el ESF de un fondo en
dólares viene en dólares, un arriendo de bienes raíces viene en UF y un banco viene en pesos.
Sumar dos columnas de monedas distintas no da un error: da un número más chico, silencioso y
creíble. Eso fue lo que pasó al cotejar los agregados de la CMF —el total de la industria de
fondos mutuos aparecía 11,35 % abajo porque los fondos en dólares se sumaban como pesos— y se
resolvió convirtiendo con el tipo de cambio del período. El relato completo está en
`archive/notas/cotejo_agregados_cmf_2026-12-31.md` y la regla, en `docs/reproducibilidad/monedas.md`.

Qué hace
--------
Mantiene el **registro de grupos de moneda**: cada objeto con montos se declara en uno de estos
grupos, y el registro se verifica contra el diccionario y los Parquet.

  * `unidad_columna`: la fila trae su moneda en una columna (`moneda`, `moneda_cmf`).
  * `unidad_registro`: el monto va en miles de la moneda funcional de la entidad, que está en la
    tabla de registro de esa industria (`ffmm_registro_fondos`, `fi_maestro`).
  * `instrumento`: las columnas `_clp` están en pesos y la columna `moneda` describe el instrumento,
    no el monto (las columnas sin sufijo sí van en la moneda de la fila).
  * `fija_clp` / `fija_uf`: no hay columna de moneda porque la unidad está en el nombre. Se declara
    para que la ausencia sea una decisión y no un olvido.
  * `no_monetaria`: el nombre parece dinero y no lo es (`ocupados_miles_personas`).

Falla si un objeto con montos no está declarado, o si en un grupo con moneda variable aparece un
código que la regla de conversión no conoce: un código nuevo es una moneda nueva que nadie está
convirtiendo, y hay que decidirlo antes de seguir sumando.

Uso:
    python3 scripts/auditar_monedas.py            # verifica; sale 1 si hay algo sin declarar
    python3 scripts/auditar_monedas.py --escribir  # además regenera monedas.csv y la sección del .md
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DOCS = RAIZ / "docs"
REPRO = DOCS / "reproducibilidad"
DICCIONARIO = REPRO / "diccionario.json"
MANIFIESTO = RAIZ / "data_manifest.json"
CSV_SALIDA = REPRO / "monedas.csv"
MD_SALIDA = REPRO / "monedas.md"
INICIO = "<!-- INVENTARIO:INICIO -->"
FIN = "<!-- INVENTARIO:FIN -->"

# Códigos de moneda que aparecen en las columnas que declaran la unidad de un monto:
# (unidad legible, familia —para contrastar con el motor de cotejo—, regla para pasar a pesos).
MONEDAS: dict[str, tuple[str, str, str]] = {
    "$$": ("peso chileno", "clp", "se suma tal cual"),
    "CLP": ("peso chileno", "clp", "se suma tal cual"),
    "PROM": ("dólar de EE. UU. (código SEIL del dólar)", "usd", "× dólar observado del cierre del período"),
    "US$": ("dólar de EE. UU.", "usd", "× dólar observado del cierre del período"),
    "USD": ("dólar de EE. UU.", "usd", "× dólar observado del cierre del período"),
    "EUR": ("euro", "eur", "× euro observado del cierre del período"),
    "UF": ("unidad de fomento", "uf", "× valor de la UF del día"),
    "-": ("sin moneda informada por la fuente", "sin", "no se puede convertir: hay que decidirlo caso a caso"),
    # Divisas que aparecen en los registros para las que el proyecto no publica serie de tipo de
    # cambio. Se declaran para que un código nuevo no pase inadvertido, no porque se conviertan:
    # si alguna vez pesan en un total, hay que traer la serie (BCCh) antes de sumarlas.
    "ARS": ("peso argentino", "otra", "sin serie en el proyecto"),
    "BRL": ("real brasileño", "otra", "sin serie en el proyecto"),
    "CAD": ("dólar canadiense", "otra", "sin serie en el proyecto"),
    "COP": ("peso colombiano", "otra", "sin serie en el proyecto"),
    "GBP": ("libra esterlina", "otra", "sin serie en el proyecto"),
    "HKD": ("dólar de Hong Kong", "otra", "sin serie en el proyecto"),
    "IDR": ("rupia indonesia", "otra", "sin serie en el proyecto"),
    "KRW": ("won surcoreano", "otra", "sin serie en el proyecto"),
    "MXN": ("peso mexicano", "otra", "sin serie en el proyecto"),
    "NOK": ("corona noruega", "otra", "sin serie en el proyecto"),
    "PEN": ("sol peruano", "otra", "sin serie en el proyecto"),
    "RUB": ("rublo ruso", "otra", "sin serie en el proyecto"),
    "THB": ("baht tailandés", "otra", "sin serie en el proyecto"),
    "TWD": ("dólar taiwanés", "otra", "sin serie en el proyecto"),
    "ZAR": ("rand sudafricano", "otra", "sin serie en el proyecto"),
    "UVR": ("unidad de valor real (Colombia)", "otra", "sin serie en el proyecto"),
    "UDI": ("unidad de inversión (México)", "otra", "sin serie en el proyecto"),
    # Códigos de la fuente que no corresponden a una moneda identificable: quedan listados para
    # que alguien los mire en el archivo original. No se convierten.
    "CU": ("código de la fuente sin identificar", "otra", "revisar en el archivo original"),
    "ECU": ("unidad de cuenta europea (histórica)", "otra", "sin serie en el proyecto"),
    "YY": ("código de la fuente sin identificar", "otra", "revisar en el archivo original"),
    "DA": ("código de la fuente sin identificar", "otra", "revisar en el archivo original"),
    "": ("sin código", "sin", "no se puede convertir: hay que decidir caso a caso"),
}

# El registro: qué unidad tiene cada objeto con montos y dónde está la moneda que la resuelve.
# Un objeto va en un solo grupo; la guardia avisa si uno declarado deja de tener montos.
GRUPOS: dict[str, dict] = {
    "unidad_columna": {
        "unidad": "la moneda de la misma fila",
        "moneda": "la columna `moneda` de la fila",
        "objetos": (
            "ffmm_balance",
            "ffmm_resultados",
            "fi_balance",
            "fi_resultados",
            "patrimonios_separados_lista_entidades",
        ),
    },
    "unidad_registro_ffmm": {
        "unidad": "miles de la moneda funcional del fondo",
        "moneda": "`ffmm_registro_fondos.moneda`, unida por `run_fondo`",
        "registro": "ffmm_registro_fondos",
        "registro_parquet": "ffmm/ffmm_registro_fondos.parquet",
        "objetos": ("ffmm_cartera_nacional", "ffmm_cartera_extranjera", "ffmm_futuros", "ffmm_opciones"),
    },
    "unidad_registro_fi": {
        "unidad": "miles de la moneda funcional del fondo",
        "moneda": "`fi_maestro.moneda_funcional`, unida por `run_fondo`",
        "registro": "fi_maestro",
        "objetos": (
            "fi_cartera_nacional",
            "fi_cartera_extranjera",
            "fi_metodo_participacion",
            "fi_bienes_raices",
            "fi_futuros",
            "fi_opciones",
            "fi_pactos",
        ),
    },
    "instrumento": {
        "unidad": "peso chileno en las columnas `_clp`; la moneda de la fila en las columnas `_monto`",
        "moneda": "la columna `moneda` describe el instrumento, no el monto",
        "objetos": (
            "seguros_extranjeros",
            "seguros_extranjeros_relevantes",
            "seguros_derivados",
            "seguros_derivados_relevantes",
            "seguros_pactos",
            "seguros_garantias_derivados",
        ),
    },
    "fija_clp": {
        "unidad": "peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`)",
        "moneda": "no declara columna de moneda porque la fuente usa una sola",
        "objetos": (
            "bancos_balance",
            "bancos_resultados",
            "corredoras_bolsa_balance",
            "corredoras_bolsa_resultados",
            "macro_pib_trimestral",
            "macro_uf",
            "macro_utm",
            "patrimonios_separados_balance",
            "seguros_renta_fija",
            "seguros_acciones",
            "seguros_fondos_mutuos",
            "seguros_control_inversiones",
            "seguros_otras_inversiones",
            "seguros_prestamos",
            "seguros_prestamos_relevantes",
            "seguros_renta_fija_relevante",
            "seguros_acciones_relevantes",
            "seguros_bienes_raices_arriendo_morosidad",
            "seguros_bienes_raices_arriendo_morosidad_relevantes",
        ),
    },
    "fija_uf": {
        "unidad": "unidad de fomento (la unidad está en el nombre: `_uf`)",
        "moneda": "no declara columna de moneda: las columnas `_uf` conviven con columnas `_clp`",
        "objetos": ("seguros_bienes_raices", "seguros_bienes_raices_relevantes", "seguros_flujos_activos_elegibles"),
    },
    "no_monetaria": {
        "unidad": "no es dinero (personas)",
        "moneda": "no aplica",
        "objetos": ("macro_mercado_laboral",),
    },
}

# Series de tipo de cambio publicadas en el proyecto, para convertir a pesos.
TASAS = (
    ("Dólar observado", "macro_dolar_observado", "dolar_observado_clp_por_usd", "pesos por dólar"),
    ("Euro observado", "macro_euro_observado", "euro_observado_clp_por_eur", "pesos por euro"),
    ("UF", "macro_uf", "uf_valor_clp", "pesos por UF"),
)

MONEDAS_DOLAR = ("PROM", "US$", "USD")
MONEDAS_EURO = ("EUR",)

RE_MONETARIA = re.compile(r"(miles|_clp$|_uf$|^importe|_monto|^monto|valor_mercado|valorizacion)", re.I)
RE_MONEDA = re.compile(
    r"(^moneda$|moneda_funcional|moneda_liquidacion|moneda_origen|moneda_cmf|moneda_denominacion)", re.I
)
RE_PESO = re.compile(r"(_clp$|_m_clp$|miles_clp$)", re.I)
CAMPOS_CSV = (
    "objeto",
    "grupo",
    "columnas_monetarias",
    "unidad",
    "donde_esta_la_moneda",
    "conversion",
    "codigos_observados",
    "filas",
    "monto_mm",
)

# Constantes del motor de cotejo: si alguien declara una moneda acá y no la enseña a convertir
# allá (o al revés), la guardia lo dice.
try:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import cotejar_agregados as motor
except Exception:  # el motor puede faltar si se corre este archivo aislado
    motor = None


def normalizar(codigo: object) -> str:
    """Devuelve el código de moneda en la forma en que está en la tabla de reglas."""
    if codigo is None:
        return ""
    return str(codigo).strip().upper()


def es_conocida(codigo: str) -> bool:
    """True si el código tiene unidad y regla declaradas."""
    return normalizar(codigo) in MONEDAS


def unidad_de(codigo: str) -> str:
    """Qué significa el código; cadena vacía si no está declarado."""
    return MONEDAS.get(normalizar(codigo), ("", "", ""))[0]


def conversion_de(codigo: str) -> str:
    """Cómo pasar a pesos un monto en ese código; cadena vacía si no está declarado."""
    return MONEDAS.get(normalizar(codigo), ("", "", ""))[2]


def familia_de(codigo: str) -> str:
    """Familia de la moneda (clp, usd, eur, uf, sin); vacía si el código no está declarado."""
    return MONEDAS.get(normalizar(codigo), ("", "", ""))[1]


def columnas_monetarias(columnas: list[str]) -> list[str]:
    """Columnas que llevan un monto, por nombre: excluye códigos, porcentajes y tasas."""
    return [
        c
        for c in columnas
        if RE_MONETARIA.search(c)
        and not RE_MONEDA.search(c)
        and not c.lower().startswith(("codigo", "pct_", "porcentaje"))
    ]


def grupo_de(objeto: str) -> str | None:
    """Grupo de moneda declarado para un objeto, o None si no está declarado."""
    for clave, grupo in GRUPOS.items():
        if objeto in grupo["objetos"]:
            return clave
    return None


def ruta_parquet(file_parquet: str) -> Path:
    """Traduce la ruta del manifiesto al Parquet o a la carpeta de Parquets particionada."""
    ruta = DOCS / file_parquet
    return ruta.parent if ruta.suffix == ".json" else ruta


def origen_sql(ruta: Path) -> str:
    """Expresión `read_parquet` que sirve tanto para un archivo como para una carpeta particionada."""
    return f"read_parquet('{ruta}/*.parquet')" if ruta.is_dir() else f"read_parquet('{ruta}')"


def rutas_del_manifiesto() -> dict[str, Path | None]:
    """Ruta del Parquet de cada objeto publicado, según el manifiesto (None si no la declara)."""
    manifiesto = json.loads(MANIFIESTO.read_text(encoding="utf-8"))
    rutas: dict[str, Path | None] = {}
    for tabla in manifiesto["tables"]:
        file_parquet = tabla.get("file_parquet", "")
        rutas[tabla["id"]] = ruta_parquet(file_parquet) if file_parquet else None
    return rutas


def tablas_del_diccionario() -> list[dict]:
    """Tablas publicadas con sus columnas y la ruta del Parquet que las respalda."""
    datos = json.loads(DICCIONARIO.read_text(encoding="utf-8"))["datos"]
    rutas = rutas_del_manifiesto()
    for tabla in datos:
        tabla["parquet"] = rutas.get(tabla["id"])
    return datos


def _columnas_moneda(tabla: dict) -> list[str]:
    """Columnas que declaran la moneda dentro de una tabla."""
    return [c["name"] for c in tabla.get("columnas", []) if RE_MONEDA.search(c["name"])]


def _probar_codigos(con, origen: str, columna: str, montos: str, registro: str | None = None) -> list[tuple]:
    """Códigos de moneda del último período, con filas y monto en las unidades del archivo.

    Se mira el último período a propósito: el registro arrastra fondos históricos en monedas que
    ya no existen (la unidad de cuenta europea, por ejemplo) y lo que importa para sumar hoy es lo
    que está vivo. Un código histórico no hace fallar la guardia; uno nuevo en el último período, sí.
    """
    filtro = "where c.periodo = (select max(periodo) from {o})"
    if registro:
        sql = (
            f"select {columna} as codigo, count(*) as filas, round(sum({montos}) / 1e6, 1) as monto_mm "
            f"from {origen} c join {registro} r using (run_fondo) "
            f"where c.periodo = (select max(periodo) from {origen}) group by 1 order by filas desc"
        )
    else:
        sql = (
            f"select {columna} as codigo, count(*) as filas, round(sum({montos}) / 1e6, 1) as monto_mm "
            f"from {origen} c " + filtro.format(o=origen) + " group by 1 order by filas desc"
        )
    return con.execute(sql).fetchall()


def inventariar(con, tablas: list[dict]) -> tuple[list[dict[str, str]], list[str], list[str]]:
    """Arma una fila de inventario por objeto con montos; devuelve los avisos y los objetos sin Parquet."""
    avisos: list[str] = []
    sin_parquet: list[str] = []
    filas: list[dict[str, str]] = []
    vistos: set[str] = set()
    for tabla in tablas:
        objeto = tabla["id"]
        monetarias = columnas_monetarias([c["name"] for c in tabla.get("columnas", [])])
        if not monetarias:
            continue
        vistos.add(objeto)
        clave = grupo_de(objeto)
        if clave is None:
            avisos.append(f"{objeto}: tiene montos y no está en el registro de grupos de scripts/auditar_monedas.py")
            continue
        grupo = GRUPOS[clave]
        ruta = tabla.get("parquet")
        if ruta is None or not ruta.exists():
            filas.append(
                {
                    "objeto": objeto,
                    "grupo": clave,
                    "columnas_monetarias": ", ".join(monetarias),
                    "unidad": grupo["unidad"],
                    "donde_esta_la_moneda": grupo["moneda"],
                    "conversion": "sin Parquet publicado: no se puede verificar",
                    "codigos_observados": "",
                    "filas": "",
                    "monto_mm": "",
                }
            )
            sin_parquet.append(objeto)
            continue

        montos = next((m for m in monetarias if not RE_PESO.match(m)), monetarias[0])
        origen = origen_sql(ruta)
        observado: list[tuple] = []
        if clave in ("unidad_columna", "unidad_registro_ffmm", "unidad_registro_fi", "instrumento"):
            monedas = _columnas_moneda(tabla)
            if not monedas and clave in ("unidad_columna", "instrumento"):
                avisos.append(f"{objeto}: declarado con moneda variable pero el diccionario no trae columna de moneda")
                continue
            registro = None
            if clave in ("unidad_registro_ffmm", "unidad_registro_fi") and grupo.get("registro"):
                registro_ruta = rutas_del_manifiesto().get(grupo["registro"])
                if registro_ruta is None and grupo.get("registro_parquet"):
                    registro_ruta = DOCS / "outputs" / grupo["registro_parquet"]
                if registro_ruta and registro_ruta.exists():
                    registro = origen_sql(registro_ruta)
            columna = monedas[0] if monedas else ""
            if registro:
                columna = "upper(r.moneda_funcional)" if clave == "unidad_registro_fi" else "upper(r.moneda)"
            try:
                observado = _probar_codigos(con, origen, columna, montos, registro)
            except Exception as exc:  # una columna ausente no invalida el inventario, pero se avisa
                avisos.append(f"{objeto}: no se pudo leer la moneda ({type(exc).__name__}: {exc})")

        codigos = []
        for codigo, _n, _monto in observado:
            texto = normalizar(codigo) or "(vacío)"
            codigos.append(f"{texto}={unidad_de(codigo) or 'sin regla'}")
        filas.append(
            {
                "objeto": objeto,
                "grupo": clave,
                "columnas_monetarias": ", ".join(monetarias[:3]) + ("…" if len(monetarias) > 3 else ""),
                "unidad": grupo["unidad"],
                "donde_esta_la_moneda": grupo["moneda"],
                "conversion": _conversion_de_grupo(clave, observado),
                "codigos_observados": "; ".join(codigos),
                "filas": str(sum(n for _c, n, _m in observado)) if observado else "",
                "monto_mm": f"{sum(m for _c, _n, m in observado if m):.1f}" if observado else "",
            }
        )
    for clave, grupo in GRUPOS.items():
        for objeto in grupo["objetos"]:
            if objeto not in vistos:
                avisos.append(f"{objeto}: declarado en «{clave}» y el diccionario ya no le conoce montos")
    return filas, avisos, sin_parquet


def _conversion_de_grupo(clave: str, observado: list[tuple]) -> str:
    """Texto de conversión del objeto: la regla de cada código que aparece de verdad."""
    if clave in ("fija_clp", "no_monetaria"):
        return "no requiere conversión"
    if clave == "fija_uf":
        return "× valor de la UF del día"
    reglas = []
    for codigo, _n, _m in observado:
        regla = conversion_de(codigo)
        if regla and regla not in reglas:
            reglas.append(f"{normalizar(codigo) or '(vacío)'}: {regla}")
    return "; ".join(reglas) or "sin códigos observados"


def problemas(filas: list[dict[str, str]], avisos: list[str], sin_parquet: list[str]) -> tuple[list[str], list[str]]:
    """Separa lo que impide sumar (fallas) de lo que hay que saber (avisos)."""
    fallas = list(avisos)
    notas = [f"{objeto}: declarado y sin Parquet publicado: queda documentado, no verificado" for objeto in sin_parquet]
    for fila in filas:
        if fila["grupo"] not in ("unidad_columna", "unidad_registro_ffmm", "unidad_registro_fi"):
            continue
        for trozo in filter(None, fila["codigos_observados"].split("; ")):
            codigo = trozo.split("=")[0]
            codigo = "" if codigo == "(vacío)" else codigo
            if not es_conocida(codigo):
                fallas.append(
                    f"{fila['objeto']}: código «{codigo or '(vacío)'}» sin regla. Agrégalo a MONEDAS en "
                    "scripts/auditar_monedas.py y a la conversión de scripts/cotejar_agregados.py."
                )
                continue
            familia = familia_de(codigo)
            if motor is not None and familia == "usd" and codigo not in motor.MONEDAS_DOLAR:
                fallas.append(f"{fila['objeto']}: «{codigo}» es dólar y el motor de cotejo no lo convierte")
            if motor is not None and familia == "eur" and codigo not in motor.MONEDAS_EURO:
                fallas.append(f"{fila['objeto']}: «{codigo}» es euro y el motor de cotejo no lo convierte")
            if familia == "sin":
                fallas.append(
                    f"{fila['objeto']}: «{codigo or '(vacío)'}» no declara moneda; ese monto no se puede "
                    "sumar con otros sin decidir qué hacer con él"
                )
            if familia == "otra":
                notas.append(
                    f"{fila['objeto']}: «{codigo}» ({unidad_de(codigo)}) no tiene serie de tipo de cambio en el "
                    "proyecto: se deja en su moneda y no se suma a totales en pesos"
                )
    return fallas, notas


def _tabla_md(cabeceras: list[str], filas: list[list[str]]) -> list[str]:
    """Tabla Markdown simple a partir de cabeceras y filas de texto."""
    lineas = ["| " + " | ".join(cabeceras) + " |", "|" + "---|" * len(cabeceras)]
    lineas += ["| " + " | ".join(celda for celda in fila) + " |" for fila in filas]
    return lineas


def render_seccion(filas: list[dict[str, str]]) -> str:
    """Bloque Markdown del inventario: grupos con moneda variable, instrumento y unidad fija."""
    lineas = [
        "### Dónde la moneda es la unidad del monto",
        "",
        "Son las tablas en las que sumar sin convertir **cambia el número**. La columna de monto está",
        "en las unidades del archivo, sin convertir: es el tamaño del bloque, no un total —sumar esa",
        "columna entre monedas distintas es justamente el error que este documento evita—.",
        "",
    ]
    variables = [f for f in filas if f["grupo"].startswith("unidad")]
    lineas += _tabla_md(
        [
            "Objeto",
            "Grupo",
            "Unidad",
            "Dónde está la moneda",
            "Códigos observados",
            "Filas",
            "Monto sin convertir (mm)",
        ],
        [
            [
                f"`{f['objeto']}`",
                f["grupo"],
                f["unidad"],
                f["donde_esta_la_moneda"],
                f["codigos_observados"] or "—",
                f["filas"] or "—",
                f["monto_mm"] or "—",
            ]
            for f in variables
        ],
    )
    lineas += [
        "",
        "### Dónde la columna de moneda es del instrumento y el monto ya está en pesos",
        "",
        "Acá convertir sería un error: `valor_razonable_m_clp` está en pesos aunque el bono sea en",
        "dólares, y `moneda` dice en qué moneda está emitido el instrumento. Solo las columnas sin",
        "sufijo (`_monto`, `monto`) van en la moneda de la fila.",
        "",
    ]
    instrumento = [f for f in filas if f["grupo"] == "instrumento"]
    lineas += _tabla_md(
        ["Objeto", "Columnas monetarias", "Códigos de instrumento observados", "Filas"],
        [
            [f"`{f['objeto']}`", f"`{f['columnas_monetarias']}`", f["codigos_observados"] or "—", f["filas"] or "—"]
            for f in instrumento
        ],
    )
    lineas += [
        "",
        "### Dónde la unidad está en el nombre de la columna",
        "",
        "No hay columna de moneda porque la fuente usa una sola. Se declara para que la ausencia sea",
        "una decisión revisada y no un olvido.",
        "",
    ]
    fijas = [f for f in filas if f["grupo"] in ("fija_clp", "fija_uf", "no_monetaria")]
    lineas += _tabla_md(
        ["Objeto", "Grupo", "Unidad", "Conversión"],
        [[f"`{f['objeto']}`", f["grupo"], f["unidad"], f["conversion"]] for f in fijas],
    )
    lineas.append("")
    return "\n".join(lineas)


def reemplazar_seccion(texto: str, seccion: str) -> str:
    """Pone `seccion` entre los marcadores del documento, conservando el resto del texto."""
    if INICIO not in texto or FIN not in texto:
        raise ValueError(f"a {MD_SALIDA.name} le faltan los marcadores {INICIO} / {FIN}")
    antes, _, resto = texto.partition(INICIO)
    _, _, despues = resto.partition(FIN)
    return f"{antes}{INICIO}\n\n{seccion.strip()}\n\n{FIN}{despues}"


def escribir_csv(filas: list[dict[str, str]], ruta: Path = CSV_SALIDA) -> None:
    """Escribe el inventario como CSV legible por máquina."""
    with ruta.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=list(CAMPOS_CSV))
        escritor.writeheader()
        escritor.writerows(filas)


def cobertura_de_tasas(con) -> list[tuple[str, str, str]]:
    """Cobertura de cada serie de tipo de cambio publicada, para el informe."""
    cubiertas = []
    for nombre, tabla, _columna, unidad in TASAS:
        ruta = DOCS / "outputs" / "macro" / f"{tabla}.parquet"
        if not ruta.exists():
            cubiertas.append((nombre, "falta el Parquet", unidad))
            continue
        desde, hasta = con.execute(
            f"select min(fecha)::varchar, max(fecha)::varchar from read_parquet('{ruta}')"
        ).fetchone()
        cubiertas.append((nombre, f"{desde} a {hasta}", unidad))
    return cubiertas


def main(argv: list[str] | None = None) -> int:
    """Verifica el inventario de monedas y, con `--escribir`, lo regenera."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--escribir", action="store_true", help="regenera monedas.csv y la sección del informe")
    args = parser.parse_args(argv)

    if not DICCIONARIO.exists():
        print(
            f"FALLA falta {DICCIONARIO.relative_to(RAIZ)}: corre scripts/construir_reproducibilidad.py", file=sys.stderr
        )
        return 1

    import duckdb

    con = duckdb.connect()
    try:
        filas, avisos, sin_parquet = inventariar(con, tablas_del_diccionario())
        tasas = cobertura_de_tasas(con)
    finally:
        con.close()

    fallas, notas = problemas(filas, avisos, sin_parquet)
    variables = [f for f in filas if f["grupo"].startswith("unidad")]
    print(
        f"Inventario: {len(filas)} objetos con montos · {len(variables)} con moneda variable · "
        f"{len(filas) - len(variables)} con unidad fija · {len(fallas)} problemas"
    )
    for tasa in tasas:
        print(f"  tasa {tasa[0]:16s} {tasa[1]:28s} {tasa[2]}")
    for nota in notas:
        print(f"  aviso {nota}")
    for falla in fallas:
        print(f"  FALLA {falla}", file=sys.stderr)

    if args.escribir:
        escribir_csv(filas)
        texto = MD_SALIDA.read_text(encoding="utf-8")
        MD_SALIDA.write_text(reemplazar_seccion(texto, render_seccion(filas)), encoding="utf-8")
        print(f"Escrito: {CSV_SALIDA.relative_to(RAIZ)} y {MD_SALIDA.relative_to(RAIZ)}")
    return 1 if fallas else 0


if __name__ == "__main__":
    raise SystemExit(main())
