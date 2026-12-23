"""Actualiza la cartera de inversiones de los fondos de inversión (CMF, informes IFRS trimestrales).

La CMF no publica un archivo masivo para fondos de inversión: cada fondo tiene, por trimestre,
una página por tipo de cartera (ifrs_cartera_*.php) y otra de pactos (ifrs_informe_vrc_crv.php).
Este script consulta todas las páginas de los fondos del registro CMF, trimestre a trimestre.

Incremental: solo procesa los trimestres que faltan en docs/outputs/fi/manifest.json.
Un trimestre se publica completo o no se publica (fail-closed):
  - cada página debe traer exactamente el encabezado esperado; números con formato chileno
    (1.234.567,89) y fechas DD/MM/AAAA; nada se rellena con ceros,
  - la suma de cada columna de montos debe cuadrar con la fila TOTAL que publica la CMF para
    ese fondo y cartera (si descuadra más del 2 % de los fondos con datos, el trimestre no se
    publica; los descuadres menores quedan como avisos),
  - más del 1 % de filas ilegibles o páginas inesperadas detiene el trimestre,
  - completitud: fondos con cartera >= 90 % de los del trimestre anterior (si no, se espera).

Montos en miles de la moneda funcional de cada fondo (sufijo _miles_mf); la moneda funcional
se lee del informe de pactos ("Cifras expresadas en miles de: ...") y va en la lista de fondos.

Texto y codificación: cada página se decodifica con el charset que declara, luego UTF-8 y por
último cp1252/latin-1, y se repara el mojibake «UTF-8 leído como latin-1» (ver decodificar_html).
Todo lo que el script escribe va en UTF-8 explícito. Los centinelas de «no aplica» de las
columnas de identificación (NA/N/A/S-I) se publican como vacío, no como texto, y los nombres de
contraparte que traen el carácter de reemplazo (�) se reparan por RUT contra un padrón o contra
una tabla de textos reconstruidos con certeza (ver normalizar_contraparte). Lo que no se puede
reconstruir queda tal cual y se reporta como aviso del trimestre.

Salida (docs/outputs/fi/):
  cartera_nacional/<AAAA-MM>.parquet     un archivo por trimestre
  <tabla>/<AAAA>.parquet                 cartera_extranjera, metodo_participacion, bienes_raices,
                                         futuros_forwards, opciones, pactos: un archivo por año
  <tabla>/manifest.json, manifest.json (control)
  maestro_fondos_inversion.parquet       registro CMF (vigentes y no vigentes) + primer/último
                                         trimestre con cartera + moneda funcional
  fi_registro_fondos_universo.json       el mismo registro en formato JSON (universo vigentes + históricos)
"""
from __future__ import annotations

import argparse
import codecs
import hashlib
import json
import os
import re
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

RAIZ = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RAIZ))
from pipelines.auto import control_monto  # noqa: E402
from pipelines.auto import estable  # noqa: E402
from pipelines.auto import privacidad  # noqa: E402
from pipelines.auto.rut import dv as dv_rut  # noqa: E402

# Tablas cuyo «rut_emisor» puede corresponder a una persona natural (mutuos
# hipotecarios, pagarés y otros instrumentos de deuda): se publica el RUT de las
# entidades y se suprime el de las personas. Detalle y criterio en
# pipelines/auto/privacidad.py. «metodo_participacion» queda fuera a propósito:
# ahí el emisor es una sociedad filial o coligada, siempre una entidad, y además
# la fila ya trae su nombre.
TABLAS_CON_EMISOR_PROTEGIDO = ("cartera_nacional",)


def cargar_entidades() -> set:
    """Entidades jurídicas conocidas, para no suprimir sus RUT (se cachea)."""
    if not hasattr(cargar_entidades, "_cache"):
        cargar_entidades._cache = privacidad.cargar_entidades_conocidas()
    return cargar_entidades._cache
SALIDA = RAIZ / "docs" / "outputs" / "fi"
UA = "Mozilla/5.0 (monitor-financiero-chile)"
BASE_CARTERA = "https://www.cmfchile.cl/sitio/inc/inf_financiera/ifrs_xml/"
URL_PACTOS = "https://www.cmfchile.cl/institucional/inc/inf_financiera/ifrs_xml/ifrs_informe_vrc_crv.php"
URL_LISTA = "https://www.cmfchile.cl/institucional/mercados/consulta.php?mercado=V&Estado={estado}&entidad={tipo}"
TIPOS_FONDO = {"FINRE": "Fondo de Inversión No Rescatable", "FIRES": "Fondo de Inversión Rescatable"}

# código -> (tabla, página, [(encabezado CMF, columna, tipo)]) · t texto, n número, f fecha, r rut
CARTERAS = {
    "N": ("cartera_nacional", "ifrs_cartera_nac.php", [
        ("Clasif. del Instr. en ESF", "clasificacion_esf", "t"), ("Nemotécnico", "nemotecnico", "t"),
        ("Rut Emisor", "rut_emisor", "r"), ("Cod. País", "pais_emisor", "t"),
        ("Tipo Instrumento", "tipo_instrumento", "t"), ("Fecha Vencimiento", "fecha_vencimiento", "f"),
        ("Situación del Instr.", "situacion_instrumento", "t"), ("Clasif. De Riesgo", "clasificacion_riesgo", "t"),
        ("Grupo Empresarial", "codigo_grupo_empresarial", "t"), ("Cant Unidades", "cantidad_unidades", "n"),
        ("Tipo Unidades", "tipo_unidades", "t"), ("TIR, Valor par o Precio", "tir_valor_par_precio", "n"),
        ("Código Valolización", "codigo_valorizacion", "t"), ("Base tasa", "base_tasa_dias", "n"),
        ("Tipo de interés", "tipo_interes", "t"), ("Valolización al Cierre", "valorizacion_miles_mf", "n"),
        ("Cód. Moneda Liquidación", "moneda_liquidacion", "t"), ("Cód. Pais Transacción", "pais_transaccion", "t"),
        ("% Capital del Emisor", "pct_capital_emisor", "n"), ("% Tot. Activo del Emisor", "pct_activo_emisor", "n"),
        ("% Tot. Activo del Fondo", "pct_activo_fondo", "n")]),
    "E": ("cartera_extranjera", "ifrs_cartera_ext.php", [
        ("Clasif del Instrumento en ESF", "clasificacion_esf", "t"), ("Código ISIN o CUSIP", "isin", "t"),
        ("Nemotecnico", "nemotecnico", "t"), ("Nombre del emisor", "nombre_emisor", "t"),
        ("Cod. País", "pais_emisor", "t"), ("Tipo Instrumento", "tipo_instrumento", "t"),
        ("Fecha Vencimiento", "fecha_vencimiento", "f"), ("Situación del Instr.", "situacion_instrumento", "t"),
        ("Clasif. De Riesgo", "clasificacion_riesgo", "t"), ("Nombre Grupo Empr.", "grupo_empresarial", "t"),
        ("Cant Unidades", "cantidad_unidades", "n"), ("Tipo Unidades", "tipo_unidades", "t"),
        ("TIR, Valor par o Precio", "tir_valor_par_precio", "n"), ("Código Valolización", "codigo_valorizacion", "t"),
        ("Base tasa", "base_tasa_dias", "n"), ("Tipo de interés", "tipo_interes", "t"),
        ("Valolización al Cierre", "valorizacion_miles_mf", "n"), ("Cód. Moneda Liquidación", "moneda_liquidacion", "t"),
        ("Cód. Pais Transacción", "pais_transaccion", "t"), ("% Capital del Emisor", "pct_capital_emisor", "n"),
        ("% Tot. Activo del Emisor", "pct_activo_emisor", "n"), ("% Tot. Activo del Fondo", "pct_activo_fondo", "n")]),
    "M": ("metodo_participacion", "ifrs_cartera_met_part.php", [
        ("Código ISIN o CUSIP", "isin", "t"), ("Nombre del emisor", "nombre_emisor", "t"),
        ("Rut Emisor", "rut_emisor", "r"), ("Cod. País", "pais_emisor", "t"), ("Tipo Inst.", "tipo_instrumento", "t"),
        ("Sit. del Instr.", "situacion_instrumento", "t"), ("Cant. Uni.", "cantidad_unidades", "n"),
        ("% Cap. del Emi", "pct_capital_emisor", "n"), ("Patrimonio del Emi.", "patrimonio_emisor_miles_mf", "n"),
        ("Val. al Cierre", "valor_cierre_miles_mf", "n"), ("Prov. por Deterioro", "provision_deterioro_miles_mf", "n"),
        ("Plusvalías de la Inv.", "plusvalia_miles_mf", "n"), ("Cód. Mon. Liq.", "moneda_liquidacion", "t"),
        ("Cod Pais T", "pais_transaccion", "t"), ("% Act del Fondo", "pct_activo_fondo", "n")]),
    "B": ("bienes_raices", "ifrs_cartera_bie_rai.php", [
        ("Domicilio", "domicilio", "t"), ("Comuna", "comuna", "t"), ("Ciudad", "ciudad", "t"), ("Region", "region", "t"),
        ("Cod. País", "pais", "t"), ("Tipo BR", "tipo_bien_raiz", "t"), ("%. en Comunidades", "pct_comunidad", "n"),
        ("Destino", "destino", "t"), ("Tipo Renta", "tipo_renta", "t"),
        ("Prohibiciones o Garantías", "prohibiciones_garantias", "t"), ("Val. al cierre", "valor_cierre_miles_mf", "n"),
        ("Ajustes y Prohibiciones", "ajustes_prohibiciones_miles_mf", "n"), ("% act del fondo", "pct_activo_fondo", "n")]),
    "F": ("futuros_forwards", "ifrs_cartera_fut_fw.php", [
        ("Clasif del Instrumento en ESF", "clasificacion_esf", "t"), ("Activo Objeto", "activo_objeto", "t"),
        ("Nemotecnico", "nemotecnico", "t"), ("Unidad de Cotización", "unidad_cotizacion", "t"),
        ("Fecha Ini. Contr.", "fecha_inicio", "f"), ("Fecha Venc.", "fecha_vencimiento", "f"),
        ("Nombre Contraparte", "contraparte", "t"), ("Cód. Mon. Liq.", "moneda_liquidacion", "t"),
        ("Cod. País", "pais", "t"), ("Pos. Compra Venta", "posicion", "t"),
        ("Uni. Nominales Totales", "unidades_nominales", "n"), ("Precio Futuro Contrato", "precio_futuro", "n"),
        ("Monto Comprometido", "monto_comprometido_miles_mf", "n"), ("Val. Merc. Contrato", "valor_mercado_miles_mf", "n")]),
    "O": ("opciones", "ifrs_cartera_op.php", [
        ("Clasif del Instrumento en ESF", "clasificacion_esf", "t"), ("Activo Objeto", "activo_objeto", "t"),
        ("Nemotécnico", "nemotecnico", "t"), ("Forma de Ejercicio", "forma_ejercicio", "t"),
        ("Fecha Inicio Contr.", "fecha_inicio", "f"), ("Fecha Vencimiento", "fecha_vencimiento", "f"),
        ("Nombre Contraparte", "contraparte", "t"), ("Cód. Mon. Liq.", "moneda_liquidacion", "t"),
        ("Cod. País", "pais", "t"), ("Tipo Opción", "tipo_opcion", "t"),
        ("Val. Merc. Uni. Prima", "valor_mercado_unitario_prima", "n"), ("Num. Contratos", "numero_contratos", "n"),
        ("Precio Ejercicio", "precio_ejercicio", "n"), ("Val. Merc. Act. Obj.", "valor_mercado_activo_objeto", "n"),
        ("Num. Uni. Act. Obj.", "unidades_activo_objeto", "n"), ("Inversion Primas", "inversion_primas_miles_mf", "n"),
        ("Valorizacion Prec. Ejerc.", "valorizacion_precio_ejercicio_miles_mf", "n"),
        ("Valorizacion Mercado", "valorizacion_mercado_miles_mf", "n"),
        ("Porc. Inv. Prim. Act. Tot.Fondo", "pct_primas_activo_fondo", "n")]),
}
# Pactos: 12 encabezados, "Instrumento en compromiso" abarca 4 celdas (sub-encabezados).
PACTOS_TH = ["Código de Operación", "Fecha de Inicio", "Fecha de Término", "Nombre contraparte", "RUT contraparte",
             "Valor Inicial (1)", "Moneda de origen", "Tasa de Pacto (2)", "Valor final (1)",
             "Valorización al cierre (1)", "Instrumento en compromiso", "Valor de mercado (3)"]
PACTOS_SUB = ["Código ISIN o CUSIP", "Nemotécnico del instrumento", "Nombre del emisor", "Tipo de instrumento"]
PACTOS = [("tipo_operacion", "t"), ("fecha_inicio", "f"), ("fecha_termino", "f"), ("contraparte", "t"),
          ("rut_contraparte", "r"), ("valor_inicial_miles_mf", "n"), ("moneda_origen", "t"), ("tasa_pacto_pct", "n"),
          ("valor_final_miles_mf", "n"), ("valorizacion_cierre_miles_mf", "n"), ("isin", "t"), ("nemotecnico", "t"),
          ("nombre_emisor", "t"), ("tipo_instrumento", "t"), ("valor_mercado_miles_moneda", "n")]
TABLAS = [v[0] for v in CARTERAS.values()] + ["pactos"]
DESDE = "2020-03"
POR_PERIODO = {"cartera_nacional"}
DIAS_ESPERA = {3: 75, 6: 75, 9: 75, 12: 100}  # EEFF trimestrales: 60 días; anuales: 90 días
COBERTURA_MINIMA = 0.90
MONTO = "valorizacion_miles_mf"
# {tabla: (caída máxima del total, participación de un fondo ausente que se investiga)}. La cartera
# nacional nunca cayó más de 6,1 % en un trimestre; la extranjera oscila más y solo se vigila la
# desaparición de un fondo grande. Bajo 2 % la regla rechazaría liquidaciones reales.
UMBRALES = {"cartera_nacional": (0.08, 0.02), "cartera_extranjera": (None, 0.05)}
MAX_DESCUADRE = 0.02
TRABAJADORES = 12


class NoPublicado(Exception):
    pass


class ErrorValidacion(Exception):
    pass


def columnas(tabla: str) -> list[tuple[str, str]]:
    if tabla == "pactos":
        return PACTOS
    return [(c, t) for _, c, t in next(v[2] for v in CARTERAS.values() if v[0] == tabla)]


def esquema(tabla: str) -> pa.Schema:
    cols = [("periodo", pa.string()), ("run_fondo", pa.string())]
    cols += [(c, pa.float64() if t == "n" else pa.string()) for c, t in columnas(tabla)]
    if tabla in TABLAS_CON_EMISOR_PROTEGIDO:
        # «emisor_tipo» documenta el criterio aplicado sobre rut_emisor
        # (persona_juridica / persona_natural_probable / sin_rut_informado).
        # «rut_omitido_por_ley» distingue los dos contenidos de rut_emisor: el RUT
        # de una persona jurídica y el seudónimo «EMI-…» que reemplaza al de una
        # persona natural. Ambas columnas las agrega
        # privacidad.proteger_cartera_nacional.
        cols.append(("emisor_tipo", pa.string()))
        cols.append((privacidad.COLUMNA_RUT_OMITIDO, pa.bool_()))
    return pa.schema(cols)


# --- lectura de HTML ---------------------------------------------------------
class _Tablas(HTMLParser):
    """Extrae cada <table> como {th: [filas de encabezado], filas: [filas de datos]}."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tablas, self._fila, self._celda, self._tipo = [], None, None, None

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.tablas.append({"th": [], "filas": []})
        elif tag == "tr":
            self._fila = []
        elif tag in ("td", "th"):
            self._celda, self._tipo = [], tag

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._celda is not None and self._fila is not None:
            self._fila.append((self._tipo, " ".join("".join(self._celda).split())))
            self._celda = None
        elif tag == "tr" and self._fila is not None:
            if self._fila and self.tablas:
                destino = "th" if all(k == "th" for k, _ in self._fila) else "filas"
                self.tablas[-1][destino].append([v for _, v in self._fila])
            self._fila = None

    def handle_data(self, data):
        if self._celda is not None:
            self._celda.append(data)


_CHARSET_META = re.compile(br"charset\s*=\s*[\"']?\s*([A-Za-z0-9_\-]+)", re.I)
_MOJIBAKE = re.compile(r"[ÃÂ][\u0080-\u00bf]|ï¿½")


def _charset_declarado(raw: bytes) -> str | None:
    """Nombre del charset declarado por el propio documento, si lo trae."""
    m = _CHARSET_META.search(raw[:4096])
    return m.group(1).decode("ascii", "ignore").lower() if m else None


def _reparar_mojibake(texto: str) -> str:
    """Deshace «EuroamÃ©rica» (bytes UTF-8 leídos como latin-1) cuando el texto lo delata.

    La página de la CMF es UTF-8 salvo excepciones; si un byte suelto la vuelve inválida, el
    respaldo en latin-1 convierte todas las tildes en mojibake. El viaje de vuelta sólo se
    aplica si el texto contiene las secuencias típicas y vuelve a ser UTF-8 válido, así que un
    documento sano nunca se toca.
    """
    if not _MOJIBAKE.search(texto):
        return texto
    for errores in ("strict", "replace"):
        try:
            candidato = texto.encode("latin-1").decode("utf-8", errores)
        except (UnicodeEncodeError, UnicodeDecodeError):
            continue
        # Sólo se acepta si de verdad desaparecen las secuencias de mojibake; el byte suelto que
        # forzó el respaldo queda como carácter de reemplazo y lo reporta el aviso del trimestre.
        if len(_MOJIBAKE.findall(candidato)) < len(_MOJIBAKE.findall(texto)):
            return candidato
    return texto


def decodificar_html(raw: bytes) -> str:
    """Decodifica una página de la CMF con el charset correcto, sin adivinar.

    Orden: UTF-8 estricto (el caso normal), el charset que declara el documento (varias páginas
    antiguas son ISO-8859-1) y, como último recurso, cp1252 y latin-1, que no fallan. Después se
    repara el mojibake de UTF-8 leído como latin-1.
    """
    candidatos = ["utf-8"]
    declarado = _charset_declarado(raw)
    if declarado and declarado.replace("_", "-") not in ("utf-8", "utf8"):
        candidatos.append(declarado)
    candidatos += ["cp1252", "iso8859-1"]
    for nombre in candidatos:
        try:
            codec = codecs.lookup(nombre)
        except LookupError:
            continue
        try:
            return _reparar_mojibake(raw.decode(codec.name))
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def tablas_html(raw: bytes) -> list[dict]:
    p = _Tablas()
    p.feed(decodificar_html(raw))
    return p.tablas


def _norm(s: str) -> str:
    return " ".join(s.split()).strip()


_NUM = re.compile(r"-?(\d{1,3}(\.\d{3})+|\d+)(,\d+)?")


def num(txt: str):
    s = txt.strip()
    if s in ("", "NA", "-"):
        return None
    if not _NUM.fullmatch(s):
        raise ValueError(f"número {txt!r}")
    return float(s.replace(".", "").replace(",", "."))


def fecha(txt: str):
    s = txt.strip()
    if s in ("", "NA", "-", "99999999") or s.endswith("9999"):
        return None
    # Desde 2024-06 algunas páginas traen la hora ("24/01/2019 00:00:00"); se descarta.
    hora = r"(?:\s+\d{1,2}:\d{2}(?::\d{2})?(?:\s*[AaPp]\.?\s*[Mm]\.?)?)?"
    m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})" + hora, s)
    if m:
        d, mth, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
    else:
        m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})" + hora, s)
        if not m:
            raise ValueError(f"fecha {txt!r}")
        y, mth, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
    datetime(y, mth, d)
    return f"{y:04d}-{mth:02d}-{d:02d}"


def rut(txt: str):
    s = txt.strip().replace(".", "")
    if s in ("", "NA", "0"):
        return None if s != "0" else "0"
    if not re.fullmatch(r"\d+(-[\dkK])?", s):
        raise ValueError(f"rut {txt!r}")
    return s.upper()


def convertir(valor: str, tipo: str, col: str | None = None):
    if tipo == "n":
        return num(valor)
    if tipo == "f":
        return fecha(valor)
    if tipo == "r":
        return rut(valor)
    s = valor.strip()
    # En las columnas de identificación «NA», «N/A» o «S/I» son el «no aplica» de la CMF: se
    # publican como vacío para no mezclar texto con ausencia de dato. En columnas de
    # codificación (tipo_interes, grupo_empresarial, país) «NA» es un código válido y se conserva.
    if col in CENTINELAS_TEXTO and s.upper() in TEXTO_VACIO:
        return None
    return TEXTOS_REPARADOS.get(s) or s or None


# Centinelas de «no aplica» de la CMF y columnas donde se traducen a vacío.
TEXTO_VACIO = frozenset({"", "NA", "N/A", "N/A.", "S/I", "--"})
CENTINELAS_TEXTO = frozenset({"isin", "nemotecnico", "nombre_emisor"})

# Textos que traen el carácter de reemplazo Unicode (�) y se pueden reconstruir con certeza:
# la entidad es identificable sin ambigüedad (empresa chilena conocida) o el nemotécnico
# coincide con el patrón que la CMF publica sana en el resto de la serie (FNB??-ddmmyy).
# El � está dentro del dato recibido: la lectura de la página no puede recuperar el carácter
# perdido, así que se restituye sólo cuando no hay duda. Lo que no está acá no se toca.
TEXTOS_REPARADOS = {
    "Euroam\ufffdrica AGF S.A.": "Euroamérica AGF S.A.",
    "QUI\ufffdENCO": "QUIÑENCO",
    "QUI\ufffdENCO S.A.": "QUIÑENCO S.A.",
    "Banco Ita\ufffd": "Banco Itaú",
    "COMPA\ufffdA GENERAL DE ELECTRICIDAD S.A": "COMPAÑIA GENERAL DE ELECTRICIDAD S.A",
    "FNBNS-220923\ufffd": "FNBNS-220923",
    "FNBNS-130525\ufffd": "FNBNS-130525",
}

# Padrón de contrapartes de pactos. La clave es el cuerpo del RUT y el nombre canónico sale del
# padrón CMF publicado en el repositorio (docs/outputs/corredoras_bolsa/corredoras_bolsa_maestro.parquet
# y docs/outputs/agf/agf_maestro.parquet) o de la grafía mayoritaria de los cierres sin daño.
CONTRAPARTES_CANONICAS = {
    "80537000": "LARRAIN VIAL S.A. CORREDORA DE BOLSA",
    "76081215": "LARRAIN VIAL ACTIVOS S.A. ADM. GRAL. DE FONDOS",
    "96921130": "MBI CORREDORES DE BOLSA S.A.",
    "96899230": "EUROAMERICA CORREDORES DE BOLSA S.A.",
    "96772490": "CONSORCIO CORREDORES DE BOLSA S.A.",
    "96519800": "BCI CORREDOR DE BOLSA S.A.",
}

# Grafías alternativas del mismo RUT que la CMF usa en algunos cierres (abreviaturas, siglas y
# plurales/singulares), en clave compacta, más allá de la del propio nombre canónico. Se registran
# sólo las entidades cuyo mismo RUT aparece con más de una grafía en la serie de pactos. Una fila
# cuyo nombre calza toma el nombre canónico del padrón; una que no calza se deja tal cual, porque
# el mismo RUT con otro nombre puede ser otra entidad o el nombre histórico de una fusión
# (p. ej. 96489000: IM Trust y Credicorp Capital conviven en la serie y no se fusionan).
CONTRAPARTES_VARIANTES = {
    "80537000": frozenset({"larrainvialsacorredoradebolsas"}),
    "76081215": frozenset({"larrainvialactivossa"}),
    "96899230": frozenset({"euroamericacdeb", "euroamericacorredoradebolsasa"}),
    "96772490": frozenset({"consorciofinanciero"}),
    "96921130": frozenset({"mbicorredoresdebolsa", "mbicb"}),
    "96519800": frozenset({"bcicorredoresdebolsa", "bcicorredoresdebolsasa", "bcicorredoradebolsasa"}),
}


def cuerpo_contraparte(rut_contraparte: str | None) -> str | None:
    """Cuerpo del RUT de la contraparte, sin puntos ni DV.

    La CMF publica el mismo RUT de dos formas: sólo el cuerpo (80537000) o con el DV pegado
    (805370009). Si los 9 dígitos traen como último carácter el DV correcto del cuerpo de 8,
    se descarta; el resto de los formatos se conserva tal como llegó.
    """
    s = re.sub(r"[^0-9K]", "", str(rut_contraparte or "").upper())
    if len(s) == 9 and s[-1] == dv_rut(s[:8]):
        return s[:8]
    return s or None


def _clave_compacta(nombre: str) -> str:
    """Clave sin caso, tildes, espacios ni puntuación: «LARRAIN VIAL S.A.» ~ «larrain vial sa»."""
    texto = unicodedata.normalize("NFKD", str(nombre)).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"[^a-z0-9]+", "", texto.casefold())


def _grafias_del_padron() -> dict[str, tuple[str, str]]:
    """Clave compacta de cada grafía aceptada → (cuerpo del RUT del padrón, nombre canónico)."""
    mapa: dict[str, tuple[str, str]] = {}
    for rut, canonico in CONTRAPARTES_CANONICAS.items():
        claves = {_clave_compacta(canonico)} | set(CONTRAPARTES_VARIANTES.get(rut, ()))
        for clave in claves:
            mapa.setdefault(clave, (rut, canonico))
    return mapa


GRAFIAS_PADRON = _grafias_del_padron()


def normalizar_contraparte(rut_contraparte: str | None, nombre: str | None) -> str | None:
    """Estandariza el nombre de la contraparte de pactos usando el RUT como identificador.

    En distintos cierres el informe trae el mismo RUT con el nombre escrito de varias formas y
    algunas filas incluyen el carácter de reemplazo Unicode (�), que no se puede recuperar
    cambiando la codificación del archivo. Reglas, en orden:

      1. nombre dañado con reconstrucción verificada → tabla de textos reparados;
      2. nombre vacío o dañado → nombre canónico del padrón por RUT (también completa la celda);
      3. RUT del padrón con una grafía conocida de ese mismo RUT (sin caso, tildes, puntuación,
         abreviaturas ni plurales) → se usa el canónico: es la misma entidad escrita distinto,
         nunca otra contraparte;
      4. RUT fuera del padrón cuya grafía identifica a una sola contraparte del padrón (cierres
         antiguos con el RUT mal armado) → se usa ese canónico.
    """
    if nombre and nombre in TEXTOS_REPARADOS:
        nombre = TEXTOS_REPARADOS[nombre]
    cuerpo = cuerpo_contraparte(rut_contraparte)
    canonico = CONTRAPARTES_CANONICAS.get(cuerpo)
    if not nombre or "\ufffd" in nombre:
        return canonico or nombre
    grafia = GRAFIAS_PADRON.get(_clave_compacta(nombre))
    if grafia is None:
        return nombre
    rut_grafia, canonico_grafia = grafia
    if canonico is not None and rut_grafia != cuerpo:
        # El nombre es de otra entidad del padrón: se deja la inconsistencia a la vista.
        return nombre
    return canonico_grafia


# Columnas donde la CMF publica texto libre y por lo tanto pueden traer el carácter de reemplazo.
COLUMNAS_TEXTO = ("contraparte", "nemotecnico", "nombre_emisor", "isin", "activo_objeto")


def avisos_texto_danado(datos: dict[str, list[dict]]) -> list[str]:
    """Un aviso si algún texto conserva el carácter de reemplazo (�) después de reparar lo conocido.

    Cuando no hay reconstrucción verificada (TEXTOS_REPARADOS) el dato se publica tal cual, pero
    el trimestre lo deja anotado: así el daño de la fuente se coteja en vez de pasar en silencio.
    """
    total, ejemplos = 0, []
    for tabla, filas in datos.items():
        for fila in filas:
            for col in COLUMNAS_TEXTO:
                v = fila.get(col)
                if isinstance(v, str) and "\ufffd" in v:
                    total += 1
                    if len(ejemplos) < 3:
                        ejemplos.append(f"{tabla}.{col}={v!r}")
    if not total:
        return []
    return [f"{total} celdas de texto con carácter de reemplazo (�) sin reconstruir; ej.: " + ", ".join(ejemplos)]


def _cuadrar(detalle: list[list[str]], total: list[str], cols: list[tuple[str, str]]) -> list[str]:
    """Compara cada celda numérica de la fila TOTAL con la suma de su columna."""
    difs = []
    for j, celda in enumerate(total):
        if j >= len(cols) or cols[j][1] != "n" or not celda.strip() or celda.strip().upper().startswith("TOTAL"):
            continue
        try:
            t = num(celda)
            s = sum(num(f[j]) or 0.0 for f in detalle)
        except ValueError:
            continue
        if t is None:
            continue
        n = max(len(detalle), 1)
        # porcentajes con 4 decimales; montos enteros en miles: se tolera el redondeo de cada fila
        tol = 0.0001 * n + 0.01 if cols[j][0].startswith("pct_") else 0.5 * n + 1e-7 * abs(t)
        if abs(s - t) > tol:
            difs.append(f"{cols[j][0]}: suma {s:,.4f} vs TOTAL {t:,.4f}")
    return difs


def leer_cartera(cod: str, raw: bytes) -> tuple[list[dict], list[str], list[str]]:
    """Filas de una página de cartera, filas ilegibles y descuadres contra el TOTAL."""
    _, _, spec = CARTERAS[cod]
    esperado = [h for h, _, _ in spec]
    tablas = [t for t in tablas_html(raw) if t["th"] and [_norm(h) for h in t["th"][0]] == esperado]
    if len(tablas) != 1:
        encontrados = [t["th"][0] for t in tablas_html(raw) if t["th"]]
        raise ErrorValidacion(f"cartera {cod}: encabezado inesperado {encontrados[:1]}")
    cols = [(c, t) for _, c, t in spec]
    detalle, totales, filas, malas = [], [], [], []
    for f in tablas[0]["filas"]:
        if len(f) <= 1:
            continue  # título, línea en blanco o nota
        if any(c.upper().startswith("TOTAL") for c in f):
            totales.append(f)
            continue
        if len(f) != len(spec):
            malas.append(f"{len(f)} celdas en vez de {len(spec)}")
            continue
        fila, malo = {}, None
        for (_, col, tipo), v in zip(spec, f):
            try:
                fila[col] = convertir(v, tipo, col)
            except ValueError as e:
                fila[col], malo = None, malo or f"{col} ({e})"
        if malo:
            malas.append(malo)
        detalle.append(f)
        filas.append(fila)
    descuadres = []
    for t in totales:
        descuadres += _cuadrar(detalle, t, cols)
    return filas, malas, descuadres


def _clave_placeholder(valor) -> str:
    """Normaliza los rótulos genéricos que la CMF inserta en filas de relleno."""
    texto = unicodedata.normalize("NFKD", str(valor or "")).encode("ascii", "ignore").decode("ascii")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", texto.casefold()).split())


def es_relleno_pacto(fila: dict) -> bool:
    """Reconoce filas de plantilla VRC/CRV y las separa de operaciones reales.

    La CMF ha usado más de una plantilla: además de «Nombre Contraparte»/RUT 0,
    en cierres antiguos aparece «Nombre Contraparte 1» junto a los RUT ficticios
    111111111 o 999234999. Las fechas de esas filas pueden ser fechas de cobertura
    reales, así que no se usan como señal. Se exige la combinación de operación,
    contraparte genérica, RUT de plantilla, varios rótulos de columna repetidos y
    todos los montos/tasa en cero. Un monto cero por sí solo nunca descarta una fila.
    """
    if _clave_placeholder(fila.get("tipo_operacion")) not in {"vrc", "crv"}:
        return False
    contraparte = _clave_placeholder(fila.get("contraparte"))
    if not re.fullmatch(r"nombre contraparte(?: \d+)?", contraparte):
        return False
    marcadores = (
        _clave_placeholder(fila.get("isin")) == "isin",
        _clave_placeholder(fila.get("nemotecnico")) in {"nomotecnico", "nemotecnico"},
        _clave_placeholder(fila.get("nombre_emisor")) == "nombre emisor",
        _clave_placeholder(fila.get("tipo_instrumento")) == "cfi",
    )
    if sum(marcadores) < 3:
        return False
    rut_plantilla = str(fila.get("rut_contraparte") or "0")
    if rut_plantilla not in {"0", "111111111", "999234999"}:
        return False
    montos = ("valor_inicial_miles_mf", "tasa_pacto_pct", "valor_final_miles_mf",
              "valorizacion_cierre_miles_mf", "valor_mercado_miles_moneda")
    return all(fila.get(c) is None or fila[c] == 0 for c in montos)


def leer_pactos_detallado(raw: bytes) -> tuple[list[dict], list[str], list[str], str | None, int]:
    """Lee operaciones, avisos, cuadraturas, moneda y número de filas ficticias excluidas."""
    tablas = [t for t in tablas_html(raw) if t["th"] and [_norm(h) for h in t["th"][0]] == PACTOS_TH]
    if not tablas or any(len(t["th"]) < 2 or [_norm(h) for h in t["th"][1]] != PACTOS_SUB for t in tablas):
        raise ErrorValidacion("pactos: encabezado inesperado")
    filas, malas, descuadres, moneda, rellenos = [], [], [], None, 0
    for t in tablas:
        detalle = []
        for f in t["filas"]:
            if len(f) == 1:
                m = re.search(r"miles de:\s*([^.\s]+(?:\s[^.\s]+)*)\s*\.?$", f[0])
                if m and f[0].startswith("Período"):
                    moneda = moneda or m.group(1).strip()
                continue
            if any(c.upper().startswith("TOTAL") for c in f):
                descuadres += _cuadrar(detalle, f, PACTOS)
                continue
            if len(f) != len(PACTOS):
                malas.append(f"pactos: {len(f)} celdas en vez de {len(PACTOS)}")
                continue
            fila, malo = {}, None
            for (col, tipo), v in zip(PACTOS, f):
                try:
                    fila[col] = convertir(v, tipo, col)
                except ValueError as e:
                    fila[col], malo = None, malo or f"{col} ({e})"
            if not malo:
                fila["contraparte"] = normalizar_contraparte(
                    fila["rut_contraparte"], fila["contraparte"]
                )
            if not malo and es_relleno_pacto(fila):
                rellenos += 1
                continue
            if malo:
                malas.append(malo)
            else:
                fila["rut_contraparte"] = cuerpo_contraparte(fila["rut_contraparte"])
            detalle.append(f)
            filas.append(fila)
    return filas, malas, descuadres, moneda, rellenos


def leer_pactos(raw: bytes) -> tuple[list[dict], list[str], list[str], str | None]:
    """Interfaz histórica del parser; las filas de relleno ya vienen excluidas."""
    filas, malas, descuadres, moneda, _ = leer_pactos_detallado(raw)
    return filas, malas, descuadres, moneda

# --- descargas ---------------------------------------------------------------
def _get(url: str, timeout: int = 90) -> bytes:
    for intento in range(1, 5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception:
            if intento == 4:
                raise
            time.sleep(5 * intento)


def url_pagina(cod: str, run: str, periodo: str) -> str:
    q = {"rut": run, "periodo": periodo.replace("-", "")}
    if cod == "V":
        return URL_PACTOS + "?" + urllib.parse.urlencode(q)
    q.update({"tipo": "fi", "cartera": cod})
    return BASE_CARTERA + CARTERAS[cod][1] + "?" + urllib.parse.urlencode(q)


def descargar_lista() -> list[dict]:
    fondos, vistos = [], set()
    for tipo, desc in TIPOS_FONDO.items():
        for estado in ("VI", "NV"):
            raw = _get(URL_LISTA.format(estado=estado, tipo=tipo))
            tablas = [t for t in tablas_html(raw) if t["th"] and _norm(t["th"][0][0]) == "R.U.T."]
            if len(tablas) != 1:
                raise ErrorValidacion(f"lista {tipo} {estado}: no se encontró la tabla de fondos")
            for f in tablas[0]["filas"]:
                if len(f) < 3 or not re.fullmatch(r"\d+-[\dkK]", f[0].strip()):
                    continue
                run = f[0].split("-")[0]
                if (run, tipo) in vistos:
                    continue
                vistos.add((run, tipo))
                fondos.append({"run_fondo": run, "rut_fondo_dv": f[0].strip().upper(), "nombre_fondo": f[1],
                               "administradora": f[2], "estado_vigencia": "Vigente" if estado == "VI" else "No Vigente",
                               "tipo_entidad": tipo, "tipo_entidad_desc": desc})
    return fondos


# --- control y escritura -----------------------------------------------------
def trimestres(desde: str, hasta: str) -> list[str]:
    y, m = int(desde[:4]), int(desde[5:])
    out = []
    while f"{y}-{m:02d}" <= hasta:
        out.append(f"{y}-{m:02d}")
        y, m = (y + 1, 3) if m == 12 else (y, m + 3)
    return out


def ultimo_trimestre_disponible(hoy: date | None = None) -> str:
    hoy = hoy or date.today()
    y, m = hoy.year, (hoy.month - 1) // 3 * 3  # trimestre anterior al actual
    if m == 0:
        y, m = y - 1, 12
    while True:
        fin = date(y, m, {3: 31, 6: 30, 9: 30, 12: 31}[m])
        if fin + timedelta(days=DIAS_ESPERA[m]) <= hoy:
            return f"{y}-{m:02d}"
        y, m = (y - 1, 12) if m == 3 else (y, m - 3)


def trimestres_reintentables(control: dict) -> list[str]:
    """Trimestres sondeados sin datos que deben reintentarse.
    
    Regla: reintentar TODOS los sondeados_sin_datos, sin importar si son anteriores
    o posteriores al primer dato publicado. La CMF puede completar datos históricos
    o subir data nueva en cualquier momento. La única excepción son los ya publicados
    (que sí tienen datos y no necesitan reintentarse).
    """
    return control.get("sondeados_sin_datos", [])


def cargar_control() -> dict:
    ruta = SALIDA / "manifest.json"
    control = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {"periodos": {}, "fondos": {}}
    control.setdefault("sondeados_sin_datos", [])
    return control


def guardar_control(control: dict) -> None:
    control["periodos"] = dict(sorted(control["periodos"].items()))
    control["sondeados_sin_datos"] = sorted(control.get("sondeados_sin_datos", []))
    control["desde"] = DESDE
    control["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    estable.escribir_json((SALIDA / "manifest.json"), control)


def revisar_montos(periodo: str, datos: dict, control: dict) -> tuple[list[str], bool]:
    """(problemas, reemplaza). Un cierre ya publicado se compara consigo mismo; uno nuevo, con el anterior."""
    reemplaza = periodo in control["periodos"]
    anteriores = [p for p in control["periodos"] if p < periodo]
    referencia = periodo if reemplaza else (max(anteriores) if anteriores else None)
    problemas = []
    for tabla, (caida, participacion) in UMBRALES.items():
        if referencia is None or tabla not in datos:
            continue
        antes = control_monto.sumar(control_monto.publicado(ruta_particion(tabla, referencia), referencia,
                                                            "run_fondo", MONTO), "run_fondo", MONTO)
        ahora = control_monto.sumar(datos[tabla], "run_fondo", MONTO)
        problemas += [f"{tabla}: {x}" for x in control_monto.evaluar(antes, ahora, caida, participacion)]
    return problemas, reemplaza


def contar_cierres(control: dict, runs) -> None:
    """Primer cierre, último y cantidad de cierres con cartera de cada fondo, desde el propio control.

    Antes se sumaba uno por cada lectura, así que releer un cierre ya contado inflaba
    `trimestres_con_cartera`. Contado desde `fondos_con_cartera` da lo mismo las veces que se relea.
    """
    presentes: dict[str, list[str]] = {}
    for p, meta in control["periodos"].items():
        for run in meta.get("fondos_con_cartera", []):
            presentes.setdefault(str(run), []).append(p)
    for run in runs:
        i = control["fondos"].setdefault(run, {"primer": None, "ultimo": None, "trimestres": 0})
        cierres = presentes.get(run, [])
        i["primer"], i["ultimo"] = (min(cierres), max(cierres)) if cierres else (None, None)
        i["trimestres"] = len(cierres)


def ruta_particion(tabla: str, periodo: str) -> Path:
    return SALIDA / tabla / (f"{periodo}.parquet" if tabla in POR_PERIODO else f"{periodo[:4]}.parquet")


def escribir(tabla: str, periodo: str, filas: list[dict]) -> int:
    ruta = ruta_particion(tabla, periodo)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    nuevo = pd.DataFrame(filas).reindex(columns=esquema(tabla).names)
    partes = []
    if ruta.exists():
        viejo = pq.read_table(ruta).to_pandas()
        partes.append(viejo[viejo["periodo"] != periodo])
    partes.append(nuevo)
    partes = [p for p in partes if len(p)]
    if partes:
        df = pd.concat(partes, ignore_index=True).reindex(columns=esquema(tabla).names)
    elif ruta.exists():
        # Reprocesar con cero filas debe borrar las filas viejas de ese cierre, aunque sean las
        # únicas del archivo anual; de otro modo --forzar dejaría datos obsoletos.
        df = nuevo.reindex(columns=esquema(tabla).names)
    else:
        return 0
    df["_run"] = pd.to_numeric(df["run_fondo"], errors="coerce")
    df = df.sort_values(["periodo", "_run"], kind="stable").drop(columns="_run")
    # Protección de identificadores: se aplica al publicar, sobre la tabla ya
    # armada, para que también cubra las filas de periodos anteriores que se
    # reescriben. Ver pipelines/auto/privacidad.py.
    if tabla in TABLAS_CON_EMISOR_PROTEGIDO:
        df = privacidad.proteger_cartera_nacional(df, cargar_entidades())
    tmp = ruta.with_suffix(".tmp")
    pq.write_table(pa.Table.from_pandas(df, schema=esquema(tabla), preserve_index=False), tmp,
                   compression="zstd", compression_level=9)
    os.replace(tmp, ruta)
    return len(nuevo)


def fondos_a_consultar(periodo: str, registro: list[dict], control: dict, reciente: bool) -> list[str]:
    """Trimestres recientes: vigentes + los que reportaron el trimestre anterior. Antiguos: todo el registro."""
    if not reciente:
        return sorted({f["run_fondo"] for f in registro}, key=int)
    previos = [p for p in control["periodos"] if p < periodo]
    anteriores = set(control["periodos"][max(previos)].get("fondos_con_cartera", [])) if previos else set()
    vig = {f["run_fondo"] for f in registro if f["estado_vigencia"] == "Vigente"}
    if not previos:
        vig |= {f["run_fondo"] for f in registro}
    return sorted(vig | anteriores, key=int)


def procesar_trimestre(periodo: str, fondos: list[str], control: dict, reciente: bool, hilos: int = TRABAJADORES):
    tareas = [(run, cod) for run in fondos for cod in list(CARTERAS) + ["V"]]
    def bajar(t):
        run, cod = t
        return t, _get(url_pagina(cod, run, periodo))
    datos = {t: [] for t in TABLAS}
    malas, descuadres, inesperadas, monedas, con_cartera, fondos_con_datos = [], [], [], {}, set(), 0
    fondos_descuadre = set()
    paginas = []  # «fondo|cartera|sha256» de cada página tal como la devolvió la CMF
    with ThreadPoolExecutor(max_workers=hilos) as ex:
        for (run, cod), raw in ex.map(bajar, tareas):
            paginas.append(f"{run}|{cod}|{hashlib.sha256(raw).hexdigest()}")
            try:
                if cod == "V":
                    filas, m, d, moneda = leer_pactos(raw)
                    if moneda:
                        monedas[run] = moneda
                    tabla = "pactos"
                else:
                    filas, m, d = leer_cartera(cod, raw)
                    tabla = CARTERAS[cod][0]
            except ErrorValidacion as e:
                inesperadas.append(f"fondo {run} {cod}: {e}")
                continue
            for f in filas:
                f["periodo"], f["run_fondo"] = periodo, run
            datos[tabla] += filas
            if filas:
                con_cartera.add(run)
            malas += [f"fondo {run} {cod}: {x}" for x in m]
            if d:
                fondos_descuadre.add(run)
                descuadres += [f"fondo {run} {cod}: {x}" for x in d]
    total_filas = sum(len(v) for v in datos.values())
    if len(inesperadas) > 0.01 * len(tareas):
        raise ErrorValidacion(f"{periodo}: {len(inesperadas)} de {len(tareas)} páginas inesperadas:\n  - "
                              + "\n  - ".join(inesperadas[:15]))
    if len(malas) > 0.01 * max(total_filas, 1):
        raise ErrorValidacion(f"{periodo}: {len(malas)} de {total_filas} filas ilegibles:\n  - " + "\n  - ".join(malas[:15]))
    if len(fondos_descuadre) > MAX_DESCUADRE * max(len(con_cartera), 1):
        raise ErrorValidacion(f"{periodo}: {len(fondos_descuadre)} de {len(con_cartera)} fondos no cuadran con el "
                              "TOTAL de la CMF:\n  - " + "\n  - ".join(descuadres[:15]))
    previos = [v.get("n_fondos_con_cartera") for p, v in control["periodos"].items() if p < periodo]
    previo = next((x for x in reversed(previos) if x), None)
    Falta = NoPublicado if reciente else ErrorValidacion
    if not con_cartera:
        raise Falta(f"{periodo}: ningún fondo con cartera publicada")
    if previo and len(con_cartera) < COBERTURA_MINIMA * previo:
        raise Falta(f"{periodo}: {len(con_cartera)} fondos con cartera (trimestre anterior {previo}); "
                    "se espera a que la CMF complete el trimestre")
    avisos = inesperadas + malas + descuadres
    avisos += avisos_texto_danado(datos)
    # Son miles de páginas por trimestre: el manifiesto guarda un hash que las resume (SHA-256 de la
    # lista ordenada «fondo|cartera|sha256»); la lista completa se puede recalcular al re-descargar.
    origen = {"paginas": len(paginas),
              "sha256_resumen": hashlib.sha256("\n".join(sorted(paginas)).encode()).hexdigest()}
    return datos, avisos, con_cartera, monedas, len(tareas), origen


def _periodos_pactos_publicados() -> list[str]:
    periodos = set()
    for ruta in (SALIDA / "pactos").glob("*.parquet"):
        if ruta.name == "_vacio.parquet" or pq.ParquetFile(ruta).metadata.num_rows == 0:
            continue
        periodos.update(str(p) for p in pq.read_table(ruta, columns=["periodo"])["periodo"].to_pylist() if p)
    return sorted(periodos)


def escribir_salidas(control: dict, registro: list[dict]) -> None:
    for tabla in TABLAS:
        (SALIDA / tabla).mkdir(parents=True, exist_ok=True)
        vacio = SALIDA / tabla / "_vacio.parquet"
        rutas = sorted(r for r in (SALIDA / tabla).glob("*.parquet") if r.name != vacio.name)
        if rutas:
            vacio.unlink(missing_ok=True)
        else:
            # Ningún fondo informó esta cartera todavía (p. ej. bienes raíces directos): se publica
            # un archivo sin filas con el esquema, para que la vista web exista y responda vacía.
            pq.write_table(esquema(tabla).empty_table(), vacio)
            rutas = [vacio]
        man = {"tabla": tabla, "files": [f"outputs/fi/{tabla}/{r.name}" for r in rutas],
               "total_records": sum(pq.ParquetFile(r).metadata.num_rows for r in rutas),
               "periodos": sorted(control["periodos"]),
               "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
        if tabla == "pactos":
            # El histórico de pactos tiene un control propio porque no depende de que las otras
            # carteras del fondo tengan registros en el mismo trimestre.
            hist_path = SALIDA / "pactos" / "historico_control.json"
            hist = json.loads(hist_path.read_text(encoding="utf-8")) if hist_path.exists() else {}
            sondeados = set(hist.get("periodos", {})) | set(control["periodos"])
            sondeados |= set(control.get("sondeados_sin_datos", []))
            periodos = _periodos_pactos_publicados()
            man["periodos"] = periodos
            man["periodos_sondeados"] = sorted(sondeados)
            if hist.get("fallidos"):
                man["cierres_fallidos"] = sorted(hist["fallidos"])
            if sondeados:
                ss = sorted(sondeados)
                man["sondeo_historico"] = {"desde": ss[0], "hasta": ss[-1],
                                           "cierres_completados": len(sondeados),
                                           "cierres_con_operaciones": len(set(periodos) & sondeados)}
        estable.escribir_json((SALIDA / tabla / "manifest.json"), man)
    ultimo = max(control["periodos"]) if control["periodos"] else None
    filas = []
    for f in sorted(registro, key=lambda f: (int(f["run_fondo"]), f["tipo_entidad"])):
        info = control["fondos"].get(f["run_fondo"], {})
        filas.append({**{k: f[k] for k in ("run_fondo", "rut_fondo_dv", "nombre_fondo", "administradora",
                                           "tipo_entidad", "estado_vigencia")},
                      "moneda_funcional": info.get("moneda"), "primer_periodo_cartera": info.get("primer"),
                      "ultimo_periodo_cartera": info.get("ultimo"), "trimestres_con_cartera": info.get("trimestres", 0),
                      "reporta_ultimo_periodo": bool(ultimo and info.get("ultimo") == ultimo)})
    df = pd.DataFrame(filas)
    df["trimestres_con_cartera"] = df["trimestres_con_cartera"].astype("int64")
    pq.write_table(pa.Table.from_pandas(df, preserve_index=False), SALIDA / "maestro_fondos_inversion.parquet",
                   compression="zstd")
    universo = [{"id": f"FI_{f['run_fondo']}", **f} for f in registro]
    (SALIDA / "fi_registro_fondos_universo.json").write_text(
        json.dumps(universo, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


ORIGEN = ("CMF — Informes IFRS de cartera de inversiones y de pactos (VRC/CRV) de cada fondo de inversión, "
          "https://www.cmfchile.cl (ifrs_cartera_*.php, ifrs_informe_vrc_crv.php), y registro de fondos "
          "(consulta.php, FINRE y FIRES).")
WEB = {
    "fi_maestro": (None, "fi.lista_entidades", "Registro CMF de fondos de inversión (rescatables y no rescatables, "
                   "vigentes y no vigentes) con administradora, moneda funcional y primer y último trimestre con "
                   "cartera publicada."),
    "fi_cartera_nacional": ("cartera_nacional", "fi.cartera_nacional", "Inversiones en instrumentos de emisores "
                            "nacionales, instrumento por instrumento, al cierre de cada trimestre. Montos en miles de "
                            "la moneda funcional del fondo."),
    "fi_cartera_extranjera": ("cartera_extranjera", "fi.cartera_extranjera", "Inversiones en instrumentos de "
                              "emisores extranjeros al cierre de cada trimestre."),
    "fi_metodo_participacion": ("metodo_participacion", "fi.metodo_participacion", "Inversiones valorizadas por "
                                "el método de la participación (sociedades filiales y coligadas)."),
    "fi_bienes_raices": ("bienes_raices", "fi.bienes_raices", "Bienes raíces nacionales y extranjeros de los "
                         "fondos."),
    "fi_futuros": ("futuros_forwards", "fi.futuros_forwards", "Contratos de futuro, forward y swap vigentes al "
                   "cierre de cada trimestre."),
    "fi_opciones": ("opciones", "fi.opciones", "Contratos de opciones vigentes al cierre de cada trimestre."),
    "fi_pactos": ("pactos", "fi.pactos", "Operaciones de venta con compromiso de retrocompra (VRC) y de compra con "
                  "compromiso de retroventa (CRV) vigentes al cierre de cada trimestre."),
}


def actualizar_data_manifest(control: dict) -> None:
    ruta = RAIZ / "data_manifest.json"
    if not ruta.exists() or not (SALIDA / "maestro_fondos_inversion.parquet").exists():
        return
    man = json.loads(ruta.read_text(encoding="utf-8"))
    hoy = date.today().isoformat()
    periodos = sorted(control["periodos"])
    entradas = []
    for vista, (tabla, nombre, descripcion) in WEB.items():
        if tabla is None:
            archivo = "outputs/fi/maestro_fondos_inversion.parquet"
            registros = pq.ParquetFile(SALIDA / "maestro_fondos_inversion.parquet").metadata.num_rows
            periodos_tabla = periodos
        else:
            archivo = f"outputs/fi/{tabla}/manifest.json"
            manifiesto_tabla = json.loads((SALIDA / tabla / "manifest.json").read_text(encoding="utf-8"))
            registros = manifiesto_tabla["total_records"]
            periodos_tabla = sorted(manifiesto_tabla.get("periodos", [])) if tabla == "pactos" else periodos
        entradas.append({
            "id": vista, "name": nombre, "view_name": vista, "sector": "fi", "sector_label": "Fondos de Inversión",
            "norma": "IFRS · informes de cartera CMF",
            "corte": f"{periodos_tabla[0]} a {periodos_tabla[-1]}" if periodos_tabla else "sin trimestres publicados",
            "frescura": f"Último trimestre publicado: {periodos_tabla[-1]}" if periodos_tabla else "",
            "modo": "Automático · 3 veces al mes, incremental", "ultima_actualizacion": hoy,
            "file_parquet": archivo, "registros_reales": registros, "descripcion": descripcion, "origen": ORIGEN,
        })
    ids = {e["id"] for e in entradas}
    man["tables"] = entradas + [t for t in man["tables"] if t["id"] not in ids]
    man["total_tables"] = len(man["tables"])
    man["total_records"] = sum(int(t.get("registros_reales") or 0) for t in man["tables"])
    man["updated_at"] = hoy
    estable.escribir_json(ruta, man)


def descubrir_primer_trimestre(registro: list[dict], control: dict, hilos: int = TRABAJADORES) -> tuple[str, list[str]]:
    """Descubre automáticamente el trimestre más antiguo con datos de cartera en la CMF.
    
    Prueba TODOS los fondos del registro para cada trimestre, caminando hacia atrás
    desde DESDE. Retorna una tupla (primer_trimestre, trimestres_sin_datos).
    Los trimestres_sin_datos son los que se sondearon sin encontrar nada, para
    no reintentarlos si son anteriores al primer dato encontrado.
    """
    runs = [f["run_fondo"] for f in registro]
    print(f"Descubriendo primer trimestre disponible con {len(runs)} fondos del registro...")
    
    def probar_fondo(run, periodo):
        """Retorna True si el fondo tiene datos de cartera para ese trimestre."""
        try:
            raw = _get(url_pagina("N", run, periodo), timeout=20)
            filas, _, _ = leer_cartera("N", raw)
            return len(filas) > 0
        except Exception:
            return False
    
    # Caminar hacia atrás desde DESDE
    y, m = int(DESDE[:4]), int(DESDE[5:])
    trimestre_valido = DESDE
    trimestres_sin_datos = []
    trimestres_consecutivos_sin_datos = 0
    
    while True:
        # Retroceder un trimestre
        y, m = (y - 1, 12) if m == 3 else (y, m - 3)
        
        # Detenerse si llegamos a 2015 (límite razonable; antes de eso la CMF no publicaba en este formato)
        if y < 2015:
            print(f"  Límite 2015 alcanzado sin encontrar corte.")
            break
        
        periodo = f"{y}-{m:02d}"
        
        # Probar TODOS los fondos en paralelo
        fondos_con_datos = 0
        with ThreadPoolExecutor(max_workers=hilos) as ex:
            futuros = [ex.submit(probar_fondo, run, periodo) for run in runs]
            for fut in futuros:
                if fut.result():
                    fondos_con_datos += 1
        
        if fondos_con_datos > 0:
            trimestre_valido = periodo
            print(f"  {periodo}: {fondos_con_datos}/{len(runs)} fondos con datos ✓")
            trimestres_consecutivos_sin_datos = 0
        else:
            trimestres_sin_datos.append(periodo)
            trimestres_consecutivos_sin_datos += 1
            print(f"  {periodo}: 0/{len(runs)} fondos con datos")
            # Si 2 trimestres consecutivos sin datos, asumir que llegamos al límite
            if trimestres_consecutivos_sin_datos >= 2:
                print(f"  Dos trimestres consecutivos sin datos. Límite detectado.")
                break
    
    print(f"→ Primer trimestre disponible: {trimestre_valido}")
    print(f"→ Trimestres sondeados sin datos: {len(trimestres_sin_datos)}")
    return trimestre_valido, trimestres_sin_datos


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--desde", default=None, help="primer cierre (AAAA-MM); default: autodescubre el más antiguo disponible en CMF")
    ap.add_argument("--hasta", default=None)
    ap.add_argument("--max-periodos", type=int, default=100, help="máximo de cierres a revisar por corrida (0 = sin tope)")
    ap.add_argument("--minutos", type=float, default=240, help="no empezar trimestres nuevos pasado este tiempo")
    ap.add_argument("--hilos", type=int, default=TRABAJADORES, help="descargas simultáneas (máx 32)")
    ap.add_argument("--fondos", nargs="*", help="solo estos RUN (pruebas; no escribe)")
    ap.add_argument("--solo-data-manifest", action="store_true")
    ap.add_argument("--releer", action="store_true",
                    help="relee también los trimestres ya publicados cuyos seudónimos EMI- se "
                         "calcularon sin sal; exige SIF_PRIV_SALT (rotación de la sal de privacidad)")
    ap.add_argument("--releer-ultimos", type=int, default=0, metavar="N",
                    help="volver a leer los últimos N cierres publicados y reemplazarlos si la CMF los "
                         "corrigió o completó (nunca por una versión que pierda monto)")
    ap.add_argument("--aceptar-caida", nargs="*", default=[], metavar="AAAA-MM",
                    help="cierres revisados a mano que se publican aunque la compuerta por monto los rechace")
    a = ap.parse_args(argv)
    if a.solo_data_manifest:
        actualizar_data_manifest(cargar_control())
        return 0
    if a.releer and not privacidad.sal_privada():
        ap.error("--releer exige SIF_PRIV_SALT: sin sal los seudónimos no cambian y la corrida no sirve")
    inicio = time.monotonic()
    gha = bool(os.environ.get("GITHUB_ACTIONS"))
    SALIDA.mkdir(parents=True, exist_ok=True)
    control = cargar_control()
    registro = descargar_lista()
    previo = control.get("fondos_registro")
    if previo and len(registro) < 0.9 * previo:
        raise ErrorValidacion(f"el registro CMF trae {len(registro)} fondos (antes {previo})")
    print(f"Registro CMF: {len(registro)} fondos "
          f"({sum(f['estado_vigencia'] == 'Vigente' for f in registro)} vigentes)")
    hasta = a.hasta or ultimo_trimestre_disponible()
    if a.desde:
        desde = a.desde
    elif control["periodos"]:
        # Si ya hay periodos publicados, partir del más antiguo conocido (evita sondear la CMF)
        desde = min(control["periodos"])
    else:
        # Primera corrida: descubrir automáticamente hasta dónde llega la historia CMF
        desde, nuevos_sin_datos = descubrir_primer_trimestre(registro, control, a.hilos)
        # Persistir los trimestres sondeados sin datos (los anteriores al primer dato no se reintentan)
        control["sondeados_sin_datos"] = sorted(
            set(control.get("sondeados_sin_datos", [])) | set(nuevos_sin_datos)
        )
        guardar_control(control)
    # Pendientes: trimestres no publicados, más los sondeados sin datos que son reintentables
    # (posteriores al primer dato publicado, donde la CMF pudo haber subido data nueva)
    publicados = set(control["periodos"].keys())
    reintentables = set(trimestres_reintentables(control))
    todos = set(trimestres(desde, hasta))
    if a.fondos:
        # Con --fondos, procesar todo (incluye periodos ya publicados; para pruebas)
        pendientes = sorted(todos)
    else:
        pendientes = sorted((todos - publicados) | (reintentables & todos))
        if a.releer:
            # Rotación de sal: sólo los trimestres cuyos seudónimos se calcularon sin ella
            # (los publicados antes de fijar SIF_PRIV_SALT no traen la marca o la traen falsa).
            # Al reescribirlos se marcan con la sal presente, así que una segunda corrida
            # --releer los salta: el progreso de la rotación es resumible entre corridas.
            sin_sal = {p for p, meta in control["periodos"].items()
                       if not (meta or {}).get("seudonimos_con_sal")}
            pendientes = sorted(set(pendientes) | (todos & sin_sal))
            print(f"Releer con sal: {len(todos & sin_sal)} trimestres publicados sin sal.")
    recientes = set(trimestres(desde, hasta)[-2:])
    print(f"Trimestres publicados: {len(control['periodos'])}. "
          f"Pendientes: {len(pendientes)} ({len(reintentables)} reintentables).")
    hechos, rechazados = [], []
    limite = pendientes if a.max_periodos <= 0 else pendientes[:a.max_periodos]
    if not a.fondos:
        # Solo los cierres cuyos seudónimos ya llevan la sal: uno suelto con otra sal no enlazaría
        # con el resto. Los demás esperan la rotación conjunta (--releer). Van al final porque
        # cada cierre son unas 7.200 páginas y lo pendiente tiene prioridad.
        ultimos = set(control_monto.cierres_a_releer(control["periodos"], a.releer_ultimos)) - set(limite)
        con_sal = [p for p in control_monto.cierres_a_releer(control["periodos"], a.releer_ultimos, exige_sal=True)
                   if p in ultimos]
        if len(con_sal) < len(ultimos):
            control_monto.aviso("notice", "FI: relectura",
                                f"{len(ultimos) - len(con_sal)} cierre(s) no se releen: sus seudónimos son "
                                "anteriores a la sal y esperan la rotación conjunta")
        limite = limite + con_sal
    for periodo in limite:
        if time.monotonic() - inicio > a.minutos * 60:
            print(f"Tiempo agotado ({a.minutos:.0f} min); el resto sigue en la próxima corrida.")
            break
        reciente = periodo in recientes
        fondos = a.fondos or fondos_a_consultar(periodo, registro, control, reciente)
        t0 = time.monotonic()
        try:
            datos, avisos, con_cartera, monedas, n, origen = procesar_trimestre(periodo, fondos, control, reciente and not a.fondos, a.hilos)
        except (NoPublicado, ErrorValidacion) as e:
            if periodo in control["periodos"] and not a.fondos:
                # Relectura: lo publicado sigue siendo válido y no se marca como «sin datos».
                rechazados.append(str(e))
                continue
            if isinstance(e, ErrorValidacion):
                raise
            print(f"{e}. Se marca como sondeado sin datos y continúa con el siguiente.")
            # Marcar como sondeado sin datos (puede ser data que la CMF aún no subió)
            control.setdefault("sondeados_sin_datos", [])
            if periodo not in control["sondeados_sin_datos"]:
                control["sondeados_sin_datos"].append(periodo)
                guardar_control(control)
            continue
        resumen = ", ".join(f"{t} {len(v)}" for t, v in datos.items())
        print(f"{periodo}: {len(fondos)} fondos consultados ({n} páginas, {time.monotonic() - t0:.0f} s), "
              f"{len(con_cartera)} con cartera · {resumen}" + (f" · {len(avisos)} avisos" if avisos else ""))
        for x in avisos[:10]:
            print(f"   aviso: {x}")
        if a.fondos:
            continue
        previa = control["periodos"].get(periodo, {})
        if (previa.get("seudonimos_con_sal") and (previa.get("sha256_origen") or {}).get("sha256_resumen")
                == origen["sha256_resumen"]):
            print(f"{periodo}: releído, la CMF entrega las mismas páginas.")
            continue
        problemas, reemplaza = revisar_montos(periodo, datos, control)
        if problemas and periodo not in a.aceptar_caida:
            detalle = (f"{periodo}: " + "; ".join(problemas)
                       + f". Si la caída es real, repetir con --aceptar-caida {periodo}")
            if not reemplaza:
                raise ErrorValidacion(detalle)
            rechazados.append(detalle)
            continue
        conteo = {t: escribir(t, periodo, v) for t, v in datos.items()}
        control["periodos"][periodo] = {"registros": conteo, "n_fondos_con_cartera": len(con_cartera),
                                        "fondos_con_cartera": sorted(con_cartera, key=int),
                                        "avisos": len(avisos), "detalle_avisos": avisos[:20],
                                        "sha256_origen": origen,
                                        # Marca de rotación: ¿los seudónimos EMI- de este cierre se
                                        # calcularon con SIF_PRIV_SALT? Sin la marca (o en falsa) el
                                        # cierre entra en --releer hasta que se relee con sal.
                                        "seudonimos_con_sal": bool(privacidad.sal_privada())}
        contar_cierres(control, set(con_cartera) | set(previa.get("fondos_con_cartera", [])))
        for run, moneda in monedas.items():
            i = control["fondos"].setdefault(run, {"primer": None, "ultimo": None, "trimestres": 0})
            if periodo >= (i.get("moneda_periodo") or ""):
                i["moneda"], i["moneda_periodo"] = moneda, periodo
        control["fondos_registro"] = len(registro)
        # Si se publicó exitosamente, remover de sondeados_sin_datos
        if periodo in control.get("sondeados_sin_datos", []):
            control["sondeados_sin_datos"].remove(periodo)
        guardar_control(control)
        escribir_salidas(control, registro)
        hechos.append(periodo)
    if not a.fondos and (hechos or not (SALIDA / "maestro_fondos_inversion.parquet").exists()) and control["periodos"]:
        escribir_salidas(control, registro)
        actualizar_data_manifest(control)
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as fh:
            fh.write(f"publicados={len(hechos)}\n")
    msg = f"{len(hechos)} trimestres publicados" + (f" ({hechos[0]} a {hechos[-1]})" if hechos else "")
    print("Listo: " + msg)
    if gha:
        print(f"::notice title=FI carteras::{msg}")
    for r in rechazados:
        control_monto.aviso("error", "FI: se conserva la versión publicada", r)
    return 2 if rechazados else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ErrorValidacion as e:
        print(f"ERROR DE VALIDACIÓN (no se publicó el trimestre): {e}", file=sys.stderr)
        if os.environ.get("GITHUB_ACTIONS"):
            print("::error title=FI carteras::" + str(e).replace("\n", "%0A")[:3000])
        sys.exit(2)
