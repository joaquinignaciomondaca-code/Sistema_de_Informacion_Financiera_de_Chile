"""Fuzz acotado de los parsers ZIP/XML de carteras de AFP.

Contrato bajo prueba (para `parse_single_zip` de parse_sp_carteras y
`parse_zip_stream` de pipeline_stream_history, que comparten lógica):

  * Ante cualquier entrada —XML bien formado con valores hostiles o bytes
    corruptos de un ZIP— el parser **o retorna** `(bonos, acciones,
    derivados)` con montos finitos, **o lanza** `zipfile.BadZipFile` (el
    archivo no es un ZIP legible) o `ET.ParseError` (el XML está corrupto).
    Cualquier otra excepción es un bug: antes de este fuzz escapaban, por
    ejemplo, `IndexError` con un ZIP vacío, `OSError`/`NotImplementedError`
    de zipfile ante headers mutados y `IllegalMonthError` con un nombre de
    archivo `…202413.zip`.
  * Ningún monto llega a las filas como inf/nan: `float("1e999")` es `inf`
    en Python, y sin el guardián de finitud esa fila contaminaba totales.
    Ahora cuenta como descartada.

El trabajador de pipeline_stream_history_parallel NO se fuzzea acá: escribe
Parquet y borra el ZIP al terminar (efectos laterales); recibió los mismos
arreglos por simetría. Su período (`AAAA MM`) se asume válido: viene validado
de la capa que lista los períodos, igual que en los otros dos parsers.

Los ejemplos son chicos (documentos de una fila, ZIPs corruptos sobre una
semilla válida) y están acotados (200 por modo): esto es una red de
regresión, no una campaña de fuzzing. El ruido de los `print` de los parsers
se captura para no ensuciar el log de la corrida.
"""

from __future__ import annotations

import contextlib
import io
import math
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from parse_sp_carteras import parse_single_zip
from pipeline_stream_history import parse_zip_stream

try:
    import hypothesis.strategies as st
    from hypothesis import HealthCheck, given, settings

    HAY_HYPOTHESIS = True
except ImportError:  # sin hypothesis los casos deterministas igual corren
    HAY_HYPOTHESIS = False

NS = "http://www.spensiones.cl/xml"
ET.register_namespace("", NS)
PERIODO = "202412"
NOMBRE_ZIP = "cartera_desagregada202412.zip"


def _q(tag: str) -> str:
    return f"{{{NS}}}{tag}"


def doc_xml(
    glosa="EMISOR UNO",
    emisor="EMISOR UNO",
    monto="123.456",
    pct="1.5",
    listado="12",
    tipo="N",
    numero="76123456",
    dv="7",
) -> bytes:
    """Un XML de carteras mínimo y bien formado, con los campos que lee el parser."""
    root = ET.Element(_q("carteras"))
    lst = ET.SubElement(root, _q("listado"), {"numero": listado})
    fila = ET.SubElement(lst, _q("fila"))

    def t(padre, tag, text):
        e = ET.SubElement(padre, _q(tag))
        e.text = text

    t(fila, "glosa", glosa)
    t(fila, "emisor", emisor)
    t(fila, "tipo_accion", tipo)
    tot = ET.SubElement(fila, _q("total"))
    t(tot, "porcentaje_sobre_emisor", pct)
    t(tot, "monto_dolares", monto)
    t(tot, "porcentaje", pct)
    cols = ET.SubElement(fila, _q("columnas"))
    afp = ET.SubElement(cols, _q("afp"))
    t(afp, "numero", numero)
    t(afp, "dv", dv)
    t(afp, "monto_dolares", monto)
    t(afp, "porcentaje", pct)
    return ET.tostring(root, encoding="utf-8", xml_declaration=True)


def zip_bytes(xml: bytes) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("carteras.xml", xml)
    return buf.getvalue()


def _ejecutar(parser, datos: bytes, nombre=NOMBRE_ZIP):
    """Escribe el ZIP en un temporal y corre el parser capturando su ruido."""
    with tempfile.TemporaryDirectory() as td:
        ruta = os.path.join(td, nombre)
        with open(ruta, "wb") as f:
            f.write(datos)
        with contextlib.redirect_stdout(io.StringIO()):
            return parser(ruta)


def _revisar_contrato(test, parser, datos: bytes) -> None:
    """O retorna filas saneadas, o lanza solo BadZipFile / ParseError."""
    try:
        resultado = _ejecutar(parser, datos)
    except (zipfile.BadZipFile, ET.ParseError):
        return
    bonos, acciones, derivados = resultado
    for filas in (bonos, acciones, derivados):
        test.assertIsInstance(filas, list)
        for fila in filas:
            test.assertIsInstance(fila, dict)
            for valor in fila.values():
                if isinstance(valor, float):
                    test.assertTrue(math.isfinite(valor), f"valor no finito en {fila}")


PARSERS = {
    "parse_single_zip": parse_single_zip,
    "parse_zip_stream": lambda ruta: parse_zip_stream(ruta, PERIODO),
}


class CasosDeterministas(unittest.TestCase):
    """Sin azar: los bordes que el fuzz encontró una vez, fijados para siempre."""

    def test_zip_vacio(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w"):
            pass
        # parse_sp_carteras exige una entrada XML: sin ella es BadZipFile.
        with self.assertRaises(zipfile.BadZipFile):
            _ejecutar(parse_single_zip, buf.getvalue())
        # El stream, en cambio, tolera ausencia de XML devolviendo vacío.
        self.assertEqual(_ejecutar(PARSERS["parse_zip_stream"], buf.getvalue()), ([], [], []))

    def test_mes_inexistente_en_el_nombre(self):
        # 202413 no es un mes: no debe explotar con IllegalMonthError.
        datos = zip_bytes(doc_xml())
        self.assertEqual(
            _ejecutar(parse_single_zip, datos, nombre="cartera_desagregada202413.zip"),
            ([], [], []),
        )

    def test_xml_corrupto_es_parse_error(self):
        datos = zip_bytes(b"<carteras><listado numero='12'><fila>")
        for nombre, parser in PARSERS.items():
            with self.subTest(parser=nombre), self.assertRaises(ET.ParseError):
                _ejecutar(parser, datos)

    def test_monto_infinito_o_nan_se_descarta(self):
        for monto in ("1e999", "inf", "-inf", "nan"):
            with self.subTest(monto=monto):
                datos = zip_bytes(doc_xml(monto=monto))
                for nombre, parser in PARSERS.items():
                    with self.subTest(parser=nombre):
                        _bonos, acciones, _derivados = _ejecutar(parser, datos)
                        self.assertEqual(acciones, [])
                        self.assertEqual(_bonos, [])

    def test_porcentaje_infinito_queda_en_cero(self):
        # El sitio de pct_emisor se rellena en cero (y cuenta como descartada):
        # la fila sobrevive con pct 0,0 pero jamás con inf.
        datos = zip_bytes(doc_xml(pct="inf"))
        for nombre, parser in PARSERS.items():
            with self.subTest(parser=nombre):
                _b, acciones, _d = _ejecutar(parser, datos)
                self.assertEqual(len(acciones), 1)
                self.assertEqual(acciones[0]["pct_emisor"], 0.0)
                self.assertTrue(math.isfinite(acciones[0]["monto_usd_millones"]))


if HAY_HYPOTHESIS:
    NUMS = [
        "",
        "0",
        "-0.5",
        "123.456",
        "1e999",
        "1e-999",
        "nan",
        "NaN",
        "inf",
        "-inf",
        "abc",
        "1,5",
        " 7 ",
        "999999999999999999999999",
        "+3",
        ".5",
        "5.",
        "TOTAL",
    ]
    _texto = st.text(max_size=15)
    _numero = st.one_of(st.sampled_from(NUMS), st.text(max_size=6).filter(str.isdigit))
    XML_DOC = st.builds(
        doc_xml,
        _texto,
        _texto,
        st.sampled_from(NUMS),
        st.sampled_from(NUMS),
        st.sampled_from(["12", "15", "1", "26", "28", "99", ""]),
        st.sampled_from(["N", "E", "", "X"]),
        _numero,
        _texto,
    )

    @st.composite
    def ZIP_CORRUPTO(draw):
        datos = bytearray(zip_bytes(draw(XML_DOC)))
        modo = draw(st.sampled_from(["truncar", "flip", "borrar", "agregar", "vacio", "sin_xml"]))
        if modo == "vacio":
            return b""
        if modo == "sin_xml":
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as z:
                z.writestr("solo.txt", b"hola")
                z.writestr("carpeta/", b"")
            return buf.getvalue()
        if modo == "truncar":
            return bytes(datos[: draw(st.integers(0, len(datos)))])
        if modo == "flip":
            for _ in range(draw(st.integers(1, 8))):
                datos[draw(st.integers(0, len(datos) - 1))] ^= 0xFF
            return bytes(datos)
        if modo == "borrar":
            ini = draw(st.integers(0, len(datos) - 1))
            fin = draw(st.integers(ini, len(datos)))
            return bytes(datos[:ini] + datos[fin:])
        return bytes(datos) + draw(st.binary(max_size=64))

    AJUSTES = settings(
        max_examples=200,
        deadline=5000,
        suppress_health_check=[HealthCheck.too_slow],
    )

    class FuzzLimitado(unittest.TestCase):
        """Ambos modos (estructurado y corrupción) sobre ambos parsers."""

        @AJUSTES
        @given(XML_DOC)
        def test_documentos_estructurados(self, xml):
            for nombre, parser in PARSERS.items():
                with self.subTest(parser=nombre):
                    _revisar_contrato(self, parser, zip_bytes(xml))

        @AJUSTES
        @given(ZIP_CORRUPTO())
        def test_zip_corruptos(self, datos):
            for nombre, parser in PARSERS.items():
                with self.subTest(parser=nombre):
                    _revisar_contrato(self, parser, datos)


if __name__ == "__main__":
    unittest.main()
