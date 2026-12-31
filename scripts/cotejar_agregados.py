#!/usr/bin/env python3
"""Cotejo de lo que la fuente publica agregado contra lo que tenemos desagregado.

Las tablas del proyecto salen de los archivos que cada entidad reporta a la CMF
(fila por instrumento, fila por cuenta). La CMF, de vez en cuando, publica el
mismo fenómeno ya sumado: un total de industria en un informe, una serie en BEST+.
Ese total es un ancla externa gratis: si nuestra suma desagregada no se le acerca,
o el perímetro no es el mismo o perdimos filas en la extracción.

Este script no adivina: cruza un registro de anclas declaradas a mano
(`docs/reproducibilidad/agregados_cmf.csv`, con fuente, URL, período y tolerancia)
contra un cálculo explícito sobre los Parquet publicados, y deja el resultado en
`docs/reproducibilidad/cotejo_agregados.csv` y `.md`.

Tres decisiones que conviene leer antes de agregar un ancla:

  * **Comparabilidad declarada.** Cada ancla dice si es `directa` (mismo concepto,
    misma unidad, mismo perímetro) o `aproximada` (mismo concepto con un perímetro
    que no calza exacto: por ejemplo «fondos inscritos» contra «fondos con cartera
    reportada»). Una diferencia en un ancla `aproximada` no es un error de datos:
    es una pregunta sobre el perímetro, y la columna `nota` del registro debe decir
    cuál.
  * **Tolerancia por ancla.** `tolerancia_rel` es relativa y explícita. Un total de
    industria admite 1 %; un conteo de entidades, 5-10 %.
  * **Unidades en el registro, no en el código.** El SQL de cada métrica devuelve el
    valor en la unidad que declara el registro (`unidad`), para que la comparación
    sea número contra número. Las valorizaciones de cartera vienen en miles de
    pesos: dividir por 1e6 las deja en miles de millones de pesos.

Veredictos: `calza` (dentro de tolerancia), `difiere` (fuera), `no_calculable`
(la métrica no se pudo evaluar: falta el Parquet, el período o la columna).

Uso:
    python3 scripts/cotejar_agregados.py             # escribe CSV y MD, informa
    python3 scripts/cotejar_agregados.py --check      # sólo valida el registro (CI)
    python3 scripts/cotejar_agregados.py --estricto    # sale 1 si algo no calza

`--check` comprueba la estructura del registro (IDs únicos, métricas conocidas,
períodos y números legibles) y sale 0 aunque haya diferencias: publicar una
diferencia es información, no una falla de CI. `--estricto` es para cuando ya se
acordó que un ancla debe calzar y se quiere que el build falle si deja de hacerlo.
"""

from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs"
SALIDAS = DOCS / "outputs"
REPRO = DOCS / "reproducibilidad"
REGISTRO = REPRO / "agregados_cmf.csv"
CSV_SALIDA = REPRO / "cotejo_agregados.csv"
MD_SALIDA = REPRO / "cotejo_agregados.md"

CAMPOS_REGISTRO = (
    "id",
    "sector",
    "metrica",
    "parametro",
    "periodo",
    "valor_publicado",
    "unidad",
    "comparabilidad",
    "fuente",
    "url_publicacion",
    "fecha_publicacion",
    "tolerancia_rel",
    "nota",
)

CAMPOS_SALIDA = (
    "id",
    "sector",
    "metrica",
    "parametro",
    "periodo",
    "unidad",
    "comparabilidad",
    "valor_publicado",
    "valor_local",
    "diferencia",
    "diferencia_rel",
    "tolerancia_rel",
    "veredicto",
    "fuente",
    "url_publicacion",
)

VEREDICTOS = ("calza", "difiere", "no_comparable", "no_calculable")
COMPARABILIDADES = ("directa", "aproximada", "no_comparable")

# Rutas relativas a docs/outputs/. Se declaran acá para que el SQL de cada métrica
# se lea de un vistazo y para que un rename de carpeta rompa en un solo lugar.
CARTERA_NACIONAL = "ffmm/cartera_nacional/*.parquet"
CARTERA_EXTRANJERA = "ffmm/cartera_extranjera/*.parquet"
REGISTRO_FONDOS = "ffmm/ffmm_registro_fondos.parquet"
BALANCE_FONDOS = "ffmm/ffmm_balance/*.parquet"
FI_BALANCE = "fi/fi_balance/*.parquet"
SEGUROS_INVERSIONES = "seguros/control_inversiones/*.parquet"
DOLAR_OBSERVADO = "macro/macro_dolar_observado.parquet"
EURO_OBSERVADO = "macro/macro_euro_observado.parquet"


@dataclass(frozen=True)
class Metrica:
    """Una suma (o conteo) nuestro, declarada como SQL sobre los Parquet publicados.

    El SQL recibe, en orden, el período (`?`, tantas veces como `periodos`) y —si
    `parametro` está en True— el texto a buscar (`?`, tantas veces como `parametros`).
    Devuelve un único número en la unidad del registro.
    """

    clave: str
    descripcion: str
    sql: str
    objetos: tuple[str, ...]
    parametro: bool = False
    parametros: int = 1
    periodos: int = 2
    convierte_moneda: bool = False


# La cartera de cada fondo no está en una sola unidad: viene en miles de la moneda
# funcional del fondo, y en el registro hay dos monedas ($$ pesos y PROM dólar, según
# el diccionario publicado). Sumar sin convertir mezcla unidades: los fondos en dólares
# —los money market en dólares, que no son chicos— quedan subestimados por un factor
# igual al tipo de cambio (≈936 en 2025), y el total de la industria aparece ~11 % bajo.
# Se detectó cotejando contra la CMF; ver archive/notas/cotejo_agregados_cmf_2026-12-31.md
# y docs/reproducibilidad/monedas.md.
#
# La regla es una sola para todo el proyecto: pesos, dólares y euros se convierten con el
# tipo de cambio observado del cierre del período, que ya está publicado en el proyecto
# (macro/macro_dolar_observado y macro/macro_euro_observado, BCCh, desde 2014-01).
MONEDAS_DOLAR = ("PROM", "US$", "USD")
MONEDAS_EURO = ("EUR",)

# Tipos de cambio del período: el último dato publicado de cada mes, en pesos por unidad.
_SQL_TASAS = f"""
cambio as (
    select
        (select dolar_observado_clp_por_usd from read_parquet('{SALIDAS / DOLAR_OBSERVADO}')
         where periodo = ? order by fecha desc limit 1) as clp_por_usd,
        (select euro_observado_clp_por_eur from read_parquet('{SALIDAS / EURO_OBSERVADO}')
         where periodo = ? order by fecha desc limit 1) as clp_por_eur
)
"""

# Expresión de conversión a pesos, para usar dentro de un SQL que tenga el CTE `cambio`.
SQL_A_PESOS = """
    case
        when {moneda} in ('PROM', 'US$', 'USD') then {valor} * coalesce(cambio.clp_por_usd, 1)
        when {moneda} in ('EUR') then {valor} * coalesce(cambio.clp_por_eur, 1)
        else {valor}
    end
"""

_SQL_CARTERA_EN_PESOS = f"""
cartera as (
    select run_fondo, valorizacion_miles_mf as valor
    from read_parquet('{SALIDAS / CARTERA_NACIONAL}')
    where periodo = ?
    union all
    select run_fondo, valorizacion_miles_mf as valor
    from read_parquet('{SALIDAS / CARTERA_EXTRANJERA}')
    where periodo = ?
),
moneda as (
    select run_fondo, any_value(upper(moneda)) as moneda, any_value(tipo_fondo) as tipo_fondo,
           any_value(razon_social_agf) as razon_social_agf, any_value(nombre_fondo) as nombre_fondo
    from read_parquet('{SALIDAS / REGISTRO_FONDOS}')
    group by 1
),
{_SQL_TASAS.strip()},
en_pesos as (
    select {SQL_A_PESOS.format(moneda="moneda.moneda", valor="cartera.valor")} as valor,
           cartera.run_fondo, moneda.tipo_fondo, moneda.razon_social_agf, moneda.nombre_fondo
    from cartera
    left join moneda using (run_fondo)
    cross join cambio
)
"""

_SQL_INVERSIONES = f"""
with {_SQL_CARTERA_EN_PESOS}
select coalesce(sum(valor), 0) / 1e6 from en_pesos
"""

_SQL_FONDOS = f"""
select count(distinct run_fondo) from (
    select run_fondo from read_parquet('{SALIDAS / CARTERA_NACIONAL}') where periodo = ?
    union
    select run_fondo from read_parquet('{SALIDAS / CARTERA_EXTRANJERA}') where periodo = ?
)
"""

_SQL_AGF = f"""
with fondos as (
    select run_fondo from read_parquet('{SALIDAS / CARTERA_NACIONAL}') where periodo = ?
    union
    select run_fondo from read_parquet('{SALIDAS / CARTERA_EXTRANJERA}') where periodo = ?
),
agf as (
    select run_fondo, any_value(razon_social_agf) as razon_social_agf
    from read_parquet('{SALIDAS / REGISTRO_FONDOS}')
    group by 1
)
select count(distinct agf.razon_social_agf)
from fondos join agf using (run_fondo)
"""

# La CMF agrupa por administradora, y una administradora puede no coincidir con la marca
# comercial: los fondos de marca Security los administra Bice desde que la AGF Security
# entró en liquidación. Para esas filas se busca el texto en el nombre del fondo además de
# en la razón social; es una heurística declarada como tal, no una atribución legal.
_SQL_INVERSIONES_AGF = f"""
with {_SQL_CARTERA_EN_PESOS}
select coalesce(sum(valor), 0) / 1e6
from en_pesos
where lower(razon_social_agf) like '%' || lower(?) || '%'
"""

_SQL_INVERSIONES_MARCA = f"""
with {_SQL_CARTERA_EN_PESOS}
select coalesce(sum(valor), 0) / 1e6
from en_pesos
where lower(nombre_fondo) like '%' || lower(?) || '%'
   or lower(razon_social_agf) like '%' || lower(?) || '%'
"""

# Participación de un conjunto de tipos de la Circular 1578 en la cartera del período.
# El parámetro es la lista de tipos separada por comas, p. ej. "1,2,3" (deuda).
_SQL_PCT_TIPOS = f"""
with {_SQL_CARTERA_EN_PESOS},
total as (select sum(valor) as valor from en_pesos)
select 100 * coalesce(sum(en_pesos.valor), 0) / nullif((select valor from total), 0)
from en_pesos
where list_contains(string_split(?, ','), en_pesos.tipo_fondo)
"""

_SQL_PATRIMONIO = f"""
with filas as (
    select upper(coalesce(moneda, 'CLP')) as moneda, valor_miles_mf as valor
    from read_parquet('{SALIDAS / BALANCE_FONDOS}')
    where periodo = ? and codigo_cuenta = 'ActivoNetoAtribuibleALosParticipes'
),
{_SQL_TASAS.strip()}
select coalesce(sum({SQL_A_PESOS.format(moneda="filas.moneda", valor="filas.valor")}), 0) / 1e6
from filas cross join cambio
"""

# Fondos de inversión. Dos cuidados que no son obvios y que costaron una tarde:
#   * `fi_balance` trae, en el mismo período, el saldo actual (`contexto = PeriodoActual`) y el
#     comparativo al cierre del año anterior (`PeriodoAnualAnterior`). Sumar sin filtrar cuenta
#     dos veces: el activo de la industria se ve 77 % más grande.
#   * los montos vienen en miles de la moneda de la fila (`moneda`: CLP, USD, EUR), igual que en
#     los fondos mutuos, y hay que convertir antes de sumar.
# La cuenta de inversiones es la de los activos financieros a valor razonable y a costo amortizado
# más las inversiones valorizadas por el método de la participación.
_SQL_FI_INVERSIONES = f"""
with filas as (
    select upper(coalesce(moneda, 'CLP')) as moneda, valor_miles_mf as valor
    from read_parquet('{SALIDAS / FI_BALANCE}')
    where periodo = ? and contexto = 'PeriodoActual'
      and (codigo_cuenta like 'ActivosFinancieros%' or codigo_cuenta like 'InversionesValorizadas%')
),
{_SQL_TASAS.strip()}
select coalesce(sum({SQL_A_PESOS.format(moneda="filas.moneda", valor="filas.valor")}), 0) / 1e6
from filas cross join cambio
"""

_SQL_FI_FONDOS = f"""
select count(distinct run_fondo)
from read_parquet('{SALIDAS / FI_BALANCE}')
where periodo = ? and contexto = 'PeriodoActual' and codigo_cuenta = 'TotalActivo'
"""

# Por RUT y no por razón social: en `fi_balance` la misma administradora aparece con 71 nombres
# distintos de 47 RUT (mayúsculas, puntos, abreviaturas). Contar nombres infla el conteo 51 %.
_SQL_FI_AGF = f"""
select count(distinct rut_agf)
from read_parquet('{SALIDAS / FI_BALANCE}')
where periodo = ? and contexto = 'PeriodoActual' and codigo_cuenta = 'TotalActivo'
"""

# Seguros: el control de inversiones trae, por compañía y mes, el valor final de las inversiones
# en miles de pesos (`_m_clp` acá es «miles», no «millones»: se comprueba contra el informe, que
# publica 81,7 mil millones de dólares y nuestra suma da 78.706 miles de millones de pesos).
# El informe publica en dólares, así que la métrica devuelve dólares con el tipo de cambio del
# cierre: es la misma regla del resto del registro, aplicada al revés.
_SQL_SEGUROS_INVERSIONES_USD = f"""
select coalesce(sum(valor_final_m_clp), 0) / 1e6
       / nullif((select dolar_observado_clp_por_usd from read_parquet('{SALIDAS / DOLAR_OBSERVADO}')
                 where periodo = ? order by fecha desc limit 1), 0)
from read_parquet('{SALIDAS / SEGUROS_INVERSIONES}')
where periodo = ?
"""

_SQL_SEGUROS_COMPANIAS = f"""
select count(distinct rut_aseguradora)
from read_parquet('{SALIDAS / SEGUROS_INVERSIONES}')
where periodo = ?
"""

METRICAS: dict[str, Metrica] = {
    "ffmm_inversiones_total": Metrica(
        clave="ffmm_inversiones_total",
        descripcion="Suma de la cartera nacional y extranjera de todos los fondos mutuos, convertida a pesos.",
        sql=_SQL_INVERSIONES,
        objetos=(
            "ffmm_cartera_nacional",
            "ffmm_cartera_extranjera",
            "ffmm_registro_fondos",
            "macro_dolar_observado",
            "macro_euro_observado",
        ),
        periodos=4,
        convierte_moneda=True,
    ),
    "ffmm_fondos_con_cartera": Metrica(
        clave="ffmm_fondos_con_cartera",
        descripcion="Fondos mutuos distintos con al menos una fila de cartera en el período.",
        sql=_SQL_FONDOS,
        objetos=("ffmm_cartera_nacional", "ffmm_cartera_extranjera"),
    ),
    "ffmm_agf_con_cartera": Metrica(
        clave="ffmm_agf_con_cartera",
        descripcion="Administradoras distintas con al menos un fondo con cartera en el período.",
        sql=_SQL_AGF,
        objetos=("ffmm_cartera_nacional", "ffmm_cartera_extranjera", "ffmm_registro_fondos"),
    ),
    "ffmm_patrimonio_neto": Metrica(
        clave="ffmm_patrimonio_neto",
        descripcion="Activo neto atribuible a los partícipes de todos los fondos, según el ESF, convertido a pesos.",
        sql=_SQL_PATRIMONIO,
        objetos=("ffmm_balance", "macro_dolar_observado", "macro_euro_observado"),
        periodos=3,
        convierte_moneda=True,
    ),
    "ffmm_inversiones_marca": Metrica(
        clave="ffmm_inversiones_marca",
        descripcion="Cartera de los fondos cuya marca —nombre del fondo o razón social de la AGF— contiene el texto.",
        sql=_SQL_INVERSIONES_MARCA,
        objetos=(
            "ffmm_cartera_nacional",
            "ffmm_cartera_extranjera",
            "ffmm_registro_fondos",
            "macro_dolar_observado",
            "macro_euro_observado",
        ),
        parametro=True,
        parametros=2,
        periodos=4,
        convierte_moneda=True,
    ),
    "ffmm_inversiones_agf": Metrica(
        clave="ffmm_inversiones_agf",
        descripcion="Cartera total de los fondos de una AGF, buscada por texto en la razón social.",
        sql=_SQL_INVERSIONES_AGF,
        objetos=(
            "ffmm_cartera_nacional",
            "ffmm_cartera_extranjera",
            "ffmm_registro_fondos",
            "macro_dolar_observado",
            "macro_euro_observado",
        ),
        parametro=True,
        periodos=4,
        convierte_moneda=True,
    ),
    "ffmm_pct_tipos": Metrica(
        clave="ffmm_pct_tipos",
        descripcion="Participación en la cartera del período de los tipos de fondo indicados (Circular 1578), en %.",
        sql=_SQL_PCT_TIPOS,
        objetos=(
            "ffmm_cartera_nacional",
            "ffmm_cartera_extranjera",
            "ffmm_registro_fondos",
            "macro_dolar_observado",
            "macro_euro_observado",
        ),
        parametro=True,
        periodos=4,
        convierte_moneda=True,
    ),
    "fi_inversiones_total": Metrica(
        clave="fi_inversiones_total",
        descripcion=(
            "Inversiones de todos los fondos de inversión del período según el ESF (contexto actual), "
            "convertidas a pesos."
        ),
        sql=_SQL_FI_INVERSIONES,
        objetos=("fi_balance", "macro_dolar_observado", "macro_euro_observado"),
        periodos=3,
        convierte_moneda=True,
    ),
    "fi_fondos_con_eeff": Metrica(
        clave="fi_fondos_con_eeff",
        descripcion="Fondos de inversión distintos con estado de situación financiera en el período (contexto actual).",
        sql=_SQL_FI_FONDOS,
        objetos=("fi_balance",),
        periodos=1,
    ),
    "seguros_inversiones_usd": Metrica(
        clave="seguros_inversiones_usd",
        descripcion="Inversiones de las compañías de seguros del período, en millones de dólares al tipo de cambio del cierre.",
        sql=_SQL_SEGUROS_INVERSIONES_USD,
        objetos=("seguros_control_inversiones", "macro_dolar_observado"),
        periodos=2,
        convierte_moneda=True,
    ),
    "seguros_companias": Metrica(
        clave="seguros_companias",
        descripcion="Compañías de seguros distintas —por RUT— con control de inversiones en el período.",
        sql=_SQL_SEGUROS_COMPANIAS,
        objetos=("seguros_control_inversiones",),
        periodos=1,
    ),
    "fi_agf_con_eeff": Metrica(
        clave="fi_agf_con_eeff",
        descripcion=(
            "Administradoras distintas —por RUT— con al menos un fondo con estado de situación financiera en el período."
        ),
        sql=_SQL_FI_AGF,
        objetos=("fi_balance",),
        periodos=1,
    ),
}


@dataclass
class Ancla:
    """Una fila del registro, ya validada."""

    id: str
    sector: str
    metrica: Metrica
    parametro: str
    periodo: str
    valor_publicado: float
    unidad: str
    comparabilidad: str
    fuente: str
    url_publicacion: str
    fecha_publicacion: str
    tolerancia_rel: float
    nota: str


@dataclass
class Resultado:
    """El cotejo de un ancla: lo publicado, lo nuestro y el veredicto."""

    ancla: Ancla
    valor_local: float | None
    error: str = ""

    @property
    def diferencia(self) -> float | None:
        if self.valor_local is None:
            return None
        return self.valor_local - self.ancla.valor_publicado

    @property
    def diferencia_rel(self) -> float | None:
        if self.valor_local is None or not self.ancla.valor_publicado:
            return None
        return (self.valor_local - self.ancla.valor_publicado) / self.ancla.valor_publicado

    @property
    def veredicto(self) -> str:
        if self.valor_local is None:
            return "no_calculable"
        rel = self.diferencia_rel
        if rel is None:
            return "no_calculable"
        if self.ancla.comparabilidad == "no_comparable":
            return "no_comparable"
        return "calza" if abs(rel) <= self.ancla.tolerancia_rel else "difiere"


def leer_registro(ruta: Path = REGISTRO) -> list[Ancla]:
    """Lee y valida el registro de anclas. Lanza ValueError con el detalle del problema."""
    if not ruta.exists():
        raise ValueError(f"no existe el registro de anclas: {ruta}")
    with ruta.open(encoding="utf-8", newline="") as f:
        lector = csv.DictReader(f)
        faltantes = [c for c in CAMPOS_REGISTRO if c not in (lector.fieldnames or [])]
        if faltantes:
            raise ValueError(f"al registro le faltan columnas: {', '.join(faltantes)}")
        filas = list(lector)

    anclas: list[Ancla] = []
    vistos: set[str] = set()
    problemas: list[str] = []
    for numero, fila in enumerate(filas, start=2):
        ident = (fila["id"] or "").strip()
        if not ident:
            problemas.append(f"línea {numero}: id vacío")
            continue
        if ident in vistos:
            problemas.append(f"línea {numero}: id repetido '{ident}'")
            continue
        vistos.add(ident)

        clave = (fila["metrica"] or "").strip()
        metrica = METRICAS.get(clave)
        if metrica is None:
            problemas.append(f"línea {numero}: métrica desconocida '{clave}' (válidas: {', '.join(sorted(METRICAS))})")
            continue

        parametro = (fila["parametro"] or "").strip()
        if metrica.parametro and not parametro:
            problemas.append(f"línea {numero}: la métrica '{clave}' exige 'parametro'")

        periodo = (fila["periodo"] or "").strip()
        if not _periodo_valido(periodo):
            problemas.append(f"línea {numero}: período '{periodo}' no tiene formato AAAA-MM")

        try:
            valor = float((fila["valor_publicado"] or "").replace(",", "."))
        except ValueError:
            problemas.append(f"línea {numero}: valor_publicado '{fila['valor_publicado']}' no es un número")
            continue

        try:
            tolerancia = float((fila["tolerancia_rel"] or "").replace(",", "."))
        except ValueError:
            problemas.append(f"línea {numero}: tolerancia_rel '{fila['tolerancia_rel']}' no es un número")
            continue
        if tolerancia < 0:
            problemas.append(f"línea {numero}: tolerancia_rel negativa")

        comparabilidad = (fila["comparabilidad"] or "").strip()
        if comparabilidad not in COMPARABILIDADES:
            problemas.append(
                f"línea {numero}: comparabilidad '{comparabilidad}' debe ser una de {', '.join(COMPARABILIDADES)}"
            )

        anclas.append(
            Ancla(
                id=ident,
                sector=(fila["sector"] or "").strip(),
                metrica=metrica,
                parametro=parametro,
                periodo=periodo,
                valor_publicado=valor,
                unidad=(fila["unidad"] or "").strip(),
                comparabilidad=comparabilidad,
                fuente=(fila["fuente"] or "").strip(),
                url_publicacion=(fila["url_publicacion"] or "").strip(),
                fecha_publicacion=(fila["fecha_publicacion"] or "").strip(),
                tolerancia_rel=tolerancia,
                nota=(fila["nota"] or "").strip(),
            )
        )

    if problemas:
        raise ValueError("registro de anclas inválido:\n  - " + "\n  - ".join(problemas))
    if not anclas:
        raise ValueError("el registro de anclas está vacío")
    return anclas


def _periodo_valido(periodo: str) -> bool:
    """True si el período es AAAA-MM con mes entre 01 y 12."""
    if len(periodo) != 7 or periodo[4] != "-":
        return False
    anio, mes = periodo[:4], periodo[5:]
    return anio.isdigit() and mes.isdigit() and 1 <= int(mes) <= 12


def conectar():
    """Conexión DuckDB en memoria. Se importa acá para que el registro se pueda validar sin DuckDB."""
    # Import local a propósito: validar el registro (--check) no debe exigir DuckDB.
    import duckdb

    return duckdb.connect()


def calcular(con, ancla: Ancla) -> Resultado:
    """Evalúa la métrica del ancla contra los Parquet publicados."""
    parametros: list[str] = [ancla.periodo] * ancla.metrica.periodos
    if ancla.metrica.parametro:
        parametros.extend([ancla.parametro] * ancla.metrica.parametros)
    try:
        fila = con.execute(ancla.metrica.sql, parametros).fetchone()
    except Exception as exc:  # cualquier fallo de datos o de esquema deja el ancla sin calcular
        return Resultado(ancla=ancla, valor_local=None, error=f"{type(exc).__name__}: {exc}")
    valor = None if fila is None else fila[0]
    if valor is None:
        return Resultado(ancla=ancla, valor_local=None, error="la métrica no devolvió valor")
    if float(valor) == 0 and ancla.valor_publicado > 0:
        # Un cero donde la fuente publica un monto no es una diferencia de datos: es la
        # consulta apuntando a una cuenta, columna o período que no existe. Se declara rota
        # en vez de publicarla como una diferencia de -100 %.
        return Resultado(
            ancla=ancla,
            valor_local=None,
            error="la métrica devolvió 0 y la fuente publica un valor positivo: revisa la consulta",
        )
    return Resultado(ancla=ancla, valor_local=float(valor))


def cotejar(anclas: list[Ancla], ruta_docs: Path = DOCS) -> list[Resultado]:
    """Coteja todas las anclas. Si falta un Parquet, cada ancla queda `no_calculable`."""
    if not (ruta_docs / "outputs").exists():
        return [Resultado(ancla=a, valor_local=None, error="no existe docs/outputs") for a in anclas]
    con = conectar()
    try:
        return [calcular(con, ancla) for ancla in anclas]
    finally:
        con.close()


def _numero(valor: float | None, decimales: int = 0) -> str:
    """Formatea un número sin separadores ni locale: lo que va al CSV se puede volver a leer."""
    if valor is None:
        return ""
    return f"{valor:.{decimales}f}"


def _miles(valor: float | None, decimales: int = 0) -> str:
    """Formatea un número con separador de miles para las tablas del informe."""
    if valor is None:
        return "—"
    entero, _, resto = f"{valor:,.{decimales}f}".partition(".")
    entero = entero.replace(",", "\u00a0")
    return f"{entero},{resto}" if resto else entero


def _pct(valor: float | None) -> str:
    """Porcentaje con signo, un decimal y coma decimal (estilo del sitio)."""
    if valor is None:
        return ""
    return f"{valor * 100:+.2f} %".replace(".", ",")


def filas_csv(resultados: list[Resultado]) -> list[dict[str, str]]:
    """Proyecta los resultados a las columnas del CSV de salida."""
    filas = []
    for r in resultados:
        a = r.ancla
        filas.append(
            {
                "id": a.id,
                "sector": a.sector,
                "metrica": a.metrica.clave,
                "parametro": a.parametro,
                "periodo": a.periodo,
                "unidad": a.unidad,
                "comparabilidad": a.comparabilidad,
                "valor_publicado": _numero(a.valor_publicado, 2),
                "valor_local": _numero(r.valor_local, 2),
                "diferencia": _numero(r.diferencia, 2),
                "diferencia_rel": "" if r.diferencia_rel is None else f"{r.diferencia_rel:.6f}",
                "tolerancia_rel": f"{a.tolerancia_rel:.4f}",
                "veredicto": r.veredicto,
                "fuente": a.fuente,
                "url_publicacion": a.url_publicacion,
            }
        )
    return filas


def escribir_csv(resultados: list[Resultado], ruta: Path = CSV_SALIDA) -> None:
    """Escribe el CSV de resultados."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8", newline="") as f:
        escritor = csv.DictWriter(f, fieldnames=CAMPOS_SALIDA)
        escritor.writeheader()
        escritor.writerows(filas_csv(resultados))


def render_markdown(resultados: list[Resultado]) -> str:
    """Arma el informe en Markdown: resumen, tabla de cotejo y notas del registro."""
    calzan = [r for r in resultados if r.veredicto == "calza"]
    difieren = [r for r in resultados if r.veredicto == "difiere"]
    no_comparables = [r for r in resultados if r.veredicto == "no_comparable"]
    sin_calcular = [r for r in resultados if r.veredicto == "no_calculable"]

    lineas = [
        "# Cotejo de agregados publicados por la fuente",
        "",
        "Generado por `scripts/cotejar_agregados.py` a partir de "
        "`docs/reproducibilidad/agregados_cmf.csv` (anclas declaradas a mano, con fuente y fecha) "
        "y de los Parquet publicados en `docs/outputs/`.",
        "",
        "Un **ancla** es un número que la fuente publica agregado —un total de industria, un conteo "
        "de entidades— y que aquí se recalcula sumando nuestras filas desagregadas. El cotejo no "
        "prueba que los datos sean correctos: prueba si dos caminos independientes hacia el mismo "
        "fenómeno llegan al mismo número, y cuando no llegan, deja la diferencia a la vista con su "
        "perímetro declarado.",
        "",
        f"**{len(resultados)} anclas** · calzan {len(calzan)} · difieren {len(difieren)} · "
        f"no comparables {len(no_comparables)} · no calculables {len(sin_calcular)}",
        "",
        "| Ancla | Período | Publicado | Nuestro | Diferencia | Tolerancia | Perímetro | Veredicto |",
        "|---|---|---:|---:|---:|---:|---|---|",
    ]
    for r in resultados:
        a = r.ancla
        lineas.append(
            f"| `{a.id}` | {a.periodo} | {_miles(a.valor_publicado, 2)} | {_miles(r.valor_local, 2)} | "
            f"{_pct(r.diferencia_rel)} | ±{_numero(a.tolerancia_rel * 100, 1).replace('.', ',')} % | "
            f"{a.comparabilidad} | "
            f"**{r.veredicto}** |"
        )

    if difieren:
        lineas += [
            "",
            "## Diferencias abiertas",
            "",
            "Cada diferencia es una pregunta, no una conclusión: puede ser perímetro de la fuente, "
            "unidad, o filas perdidas en la extracción. La columna «qué mirar» recuerda el perímetro "
            "declarado de cada ancla.",
            "",
        ]
        for r in difieren:
            a = r.ancla
            lineas += [
                f"### `{a.id}` — {_pct(r.diferencia_rel)}",
                "",
                f"- Publicado: **{_miles(a.valor_publicado, 2)}** {a.unidad} · nuestro: "
                f"**{_miles(r.valor_local, 2)}**.",
                f"- Métrica local: `{a.metrica.clave}`"
                + (f" (parámetro «{a.parametro}»)" if a.parametro else "")
                + f" — {a.metrica.descripcion}",
                f"- Comparabilidad declarada: **{a.comparabilidad}**.",
                f"- Fuente: {a.fuente}" + (f" — {a.url_publicacion}" if a.url_publicacion else ""),
            ]
            if a.nota:
                lineas.append(f"- Qué mirar: {a.nota}")
            lineas.append("")

    if no_comparables:
        lineas += [
            "",
            "## Anclas no comparables",
            "",
            "Se conservan en el registro porque documentan un desacuerdo de perímetro conocido. El número se "
            "calcula y se muestra; no entra en el conteo de calces ni hace fallar `--estricto`.",
            "",
        ]
        for r in no_comparables:
            a = r.ancla
            lineas += [
                f"- `{a.id}` — publicado {_miles(a.valor_publicado, 2)}, nuestro {_miles(r.valor_local, 2)} "
                f"({_pct(r.diferencia_rel)}). {a.nota}",
            ]
        lineas.append("")

    if sin_calcular:
        lineas += ["", "## Anclas no calculables", ""]
        for r in sin_calcular:
            lineas.append(f"- `{r.ancla.id}`: {r.error or 'sin detalle'}")
        lineas.append("")

    lineas += [
        "",
        "## Cómo agregar un ancla",
        "",
        "1. Copia el número tal como lo publica la fuente, con su período, su unidad y su URL.",
        "2. Elige una métrica de `METRICAS` en `scripts/cotejar_agregados.py`; si no existe, escríbela en SQL "
        "sobre los Parquet de `docs/outputs/` y devuélvela en la unidad del registro.",
        "3. Declara `comparabilidad` (`directa` o `aproximada`) y, si es aproximada, di en `nota` cuál es la "
        "diferencia de perímetro: es la parte que evita leer una diferencia de perímetro como un bug de datos.",
        "4. Fija `tolerancia_rel` según el tipo de número: 1 % para un total de industria, 5-10 % para conteos.",
        "5. Corre `python3 scripts/cotejar_agregados.py` y revisa el veredicto.",
        "",
    ]
    return "\n".join(lineas)


def escribir_markdown(resultados: list[Resultado], ruta: Path = MD_SALIDA) -> None:
    """Escribe el informe Markdown."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(render_markdown(resultados), encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    """Punto de entrada: valida el registro, coteja, escribe salidas e informa por stdout."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--check", action="store_true", help="sólo valida el registro de anclas (no escribe)")
    parser.add_argument("--estricto", action="store_true", help="sale con 1 si alguna ancla no calza")
    parser.add_argument("--registro", type=Path, default=REGISTRO, help="registro de anclas a usar")
    args = parser.parse_args(argv)

    try:
        anclas = leer_registro(args.registro)
    except ValueError as exc:
        print(f"FALLA {exc}", file=sys.stderr)
        return 1

    print(f"Registro válido: {len(anclas)} anclas · {len({a.metrica.clave for a in anclas})} métricas distintas")
    if args.check:
        return 0

    resultados = cotejar(anclas)
    escribir_csv(resultados)
    escribir_markdown(resultados)

    for r in resultados:
        print(
            f"  {r.veredicto:13s} {r.ancla.id:46s} publicado {_numero(r.ancla.valor_publicado, 2):>12s} · "
            f"nuestro {_numero(r.valor_local, 2):>12s} · {_pct(r.diferencia_rel):>9s}"
        )
    print(f"\nEscrito: {CSV_SALIDA.relative_to(RAIZ)} y {MD_SALIDA.relative_to(RAIZ)}")

    if any(r.veredicto == "no_calculable" for r in resultados):
        print("FALLA hay anclas no calculables: revisa el error de cada una en el informe", file=sys.stderr)
        return 1
    if args.estricto and any(r.veredicto == "difiere" for r in resultados):
        print("FALLA hay anclas fuera de tolerancia (modo --estricto)", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
