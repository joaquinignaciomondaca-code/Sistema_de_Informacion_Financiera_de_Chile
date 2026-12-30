"""Pruebas del SDK sin red (tarea 1b.5).

Se ejecutan contra la copia local del repositorio (`base=docs`), así que no
hacen ninguna petición y sirven en cualquier CI. Lo que se prueba es lo que
puede romperse en silencio: que el cliente lea el contrato y no una lista
propia, que respete los alias, que el guardia bloquee escrituras y que las
descargas verifiquen el hash.

    python3 -m unittest discover -s sdk/python/tests -t sdk/python
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import pyarrow.parquet
import sif_chile
from sif_chile import guardia


def _buscar_docs() -> Path:
    """La carpeta docs/ del repo, subiendo desde este archivo.

    No es `parents[3]`: dentro del árbol de mutmut el archivo vive en
    `mutants/tests/`, y la búsqueda encuentra el `docs/` real del checkout
    (las pruebas solo leen de ahí).
    """
    for padre in Path(__file__).resolve().parents:
        candidata = padre / "docs"
        if (candidata / "api" / "v2" / "catalog.json").is_file():
            return candidata
    raise RuntimeError("no se encontró docs/api/v2/catalog.json sobre este archivo")


DOCS = _buscar_docs()
RAIZ = DOCS.parent


class Contrato(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sif = sif_chile.connect(base=str(DOCS))

    @classmethod
    def tearDownClass(cls):
        cls.sif.cerrar()

    def test_lee_el_catalogo_publicado(self):
        catalogo = json.loads((DOCS / "api" / "v2" / "catalog.json").read_text(encoding="utf-8"))
        self.assertEqual(len(self.sif.tablas()), catalogo["totales"]["objetos"])
        self.assertEqual(len(self.sif.tablas()), 90)

    def test_base_file_uri_funciona_en_windows_y_posix(self):
        with sif_chile.connect(base=DOCS.as_uri()) as sif:
            self.assertEqual(len(sif.tablas()), 90)

    def test_file_uri_local_decodifica_espacios(self):
        with tempfile.TemporaryDirectory(prefix="sif base local ") as temporal:
            ruta = Path(temporal) / "contrato.txt"
            ruta.write_text("lectura local", encoding="utf-8")
            cliente = sif_chile.cliente.Sif(base=Path(temporal).as_uri(), conectar=False)
            self.assertEqual(cliente._leer("contrato.txt"), b"lectura local")

    def test_esquema_coincide_con_el_archivo(self):
        doc = json.loads((DOCS / "api" / "v2" / "schema" / "bancos_balance.json").read_text(encoding="utf-8"))
        leido = self.sif.esquema("bancos_balance")
        self.assertEqual([c["nombre"] for c in leido["columnas"]],
                         [c["nombre"] for c in doc["columnas"]])
        self.assertEqual(leido["primaryKey"], doc["primaryKey"])
        self.assertTrue(leido["primaryKey"], "bancos_balance tiene clave verificada")

    def test_alias_heredado_resuelve_al_objeto(self):
        self.assertEqual(self.sif.tabla("seguros_maestro")["id"], "seguros_lista_entidades")
        self.assertIn("seguros_maestro", self.sif.tabla("seguros_lista_entidades")["aliases"])

    def test_base_publicada_de_datos_no_apunta_a_pages(self):
        remoto = sif_chile.Sif(conectar=False)
        with patch.dict(os.environ, {}, clear=True):
            ddl = remoto._reescribir_base("SET VARIABLE sif_base = 'vieja';")
        self.assertIn(sif_chile.BASE_DATOS_CANONICA, ddl)
        self.assertNotIn("github.io", ddl)

    def test_base_local_sigue_apuntando_a_parquet_de_la_copia(self):
        remoto = sif_chile.Sif(base=str(DOCS), conectar=False)
        ddl = remoto._reescribir_base("SET VARIABLE sif_base = 'vieja';")
        self.assertIn(DOCS.as_uri(), ddl)

    def test_objeto_desconocido_da_error_util(self):
        with self.assertRaises(KeyError) as ctx:
            self.sif.tabla("no_existe")
        self.assertIn("no_existe", str(ctx.exception))

    def test_las_consultas_publicadas_corren(self):
        consultas = self.sif.consultas()
        # El catálogo crece con el sitio; lo que no puede pasar es que falte una
        # consulta o que el número publicado en el gesto no cuadre con él.
        publicado = json.loads((DOCS / "api" / "v2" / "queries.json").read_text(encoding="utf-8"))
        self.assertEqual(len(consultas), publicado["total"])
        self.assertGreaterEqual(len(consultas), 156)
        primera = consultas[0]
        filas = self.sif.consulta(primera["id"], limite=2).fetchall()
        self.assertLessEqual(len(filas), 2)

    def test_consulta_acepta_id_historico_de_resultado(self):
        resultado = self.sif.consulta("acciones-en-seguros-4057a4", limite=1)
        self.assertEqual([columna[0] for columna in resultado.description],
                         ["periodo", "nemotecnico", "aseguradoras", "valor_final_m_clp"])
        self.assertEqual(len(resultado.fetchall()), 1)

    def test_consulta_acepta_id_historico_con_esquema_actualizado(self):
        resultado = self.sif.consulta(
            "cartera-nacional-por-tipo-de-instrumento-ultimo--9f57f6", limite=2
        )
        self.assertIn("moneda_funcional", [columna[0] for columna in resultado.description])
        self.assertEqual(len(resultado.fetchall()), 2)

    def test_consulta_acepta_id_historico_de_ranking_redefinido(self):
        resultado = self.sif.consulta("mayores-emisores-nacionales-ultimo-mes-4fa894", limite=1)
        self.assertEqual([columna[0] for columna in resultado.description],
                         ["periodo", "rut_emisor", "fondos", "posiciones"])
        self.assertEqual(len(resultado.fetchall()), 1)

    def test_toda_tabla_con_datos_responde(self):
        # Una vista creada no sirve de nada si al consultarla revienta.
        for objeto in self.sif.tablas(estado="publicado")[:10]:
            n = self.sif.sql(f'SELECT count(*) FROM "{objeto["id"]}"').fetchone()[0]
            self.assertGreaterEqual(n, 0, objeto["id"])


class Datos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sif = sif_chile.connect(base=str(DOCS))

    @classmethod
    def tearDownClass(cls):
        cls.sif.cerrar()

    def test_read_table_devuelve_datos(self):
        tabla = self.sif.read_table("macro_dolar_observado", limite=5)
        self.assertEqual(len(tabla), 5)
        self.assertGreaterEqual(len(tabla.columns), 2)

    def test_limite_no_cambia_el_resultado_solo_lo_corta(self):
        completo = self.sif.sql("SELECT count(*) FROM seguros_lista_entidades").fetchone()[0]
        # El conteo se toma del Parquet publicado: un alta de la CMF no es una regresión.
        real = pyarrow.parquet.ParquetFile(
            DOCS / "outputs" / "seguros" / "aseguradoras.parquet").metadata.num_rows
        self.assertEqual(completo, real)
        self.assertEqual(len(self.sif.sql("SELECT * FROM seguros_lista_entidades", limite=3).fetchall()), 3)

    def test_descarga_verifica_el_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            rutas = self.sif.descargar("afp_lista_entidades", tmp)
            self.assertTrue(rutas and rutas[0].exists())
            # Una segunda descarga reconoce el archivo intacto y no lo reescribe.
            antes = rutas[0].stat().st_mtime_ns
            otra = self.sif.descargar("afp_lista_entidades", tmp)
            self.assertEqual(otra[0], rutas[0])
            self.assertEqual(otra[0].stat().st_mtime_ns, antes)

    def test_descarga_remota_usa_la_ruta_raw_del_contrato(self):
        datos = b"parquet de prueba"
        parte = {
            "archivo": "outputs/macro/macro_uf.parquet",
            "path": "https://raw.example/sif/docs/outputs/macro/macro_uf.parquet",
            "sha256": hashlib.sha256(datos).hexdigest(),
        }
        cliente = sif_chile.Sif(base=sif_chile.BASE_CANONICA, conectar=False)
        with patch.object(cliente, "_objeto", return_value={"id": "macro_uf"}), \
                patch.object(cliente, "particiones", return_value={"particiones": [parte]}), \
                patch.dict(os.environ, {}, clear=True), \
                patch("urllib.request.urlopen", return_value=io.BytesIO(datos)) as abrir, \
                tempfile.TemporaryDirectory() as tmp:
            rutas = cliente.descargar("macro_uf", tmp)
            self.assertEqual(rutas[0].read_bytes(), datos)
        abrir.assert_called_once_with(parte["path"], timeout=120)

    def test_base_de_datos_remota_permite_override_de_descarga(self):
        datos = b"parquet de prueba"
        parte = {
            "archivo": "outputs/macro/macro_uf.parquet",
            "path": "https://raw.example/original.parquet",
            "sha256": hashlib.sha256(datos).hexdigest(),
        }
        cliente = sif_chile.Sif(base=sif_chile.BASE_CANONICA, conectar=False)
        override = "https://mirror.example/docs/"
        with patch.object(cliente, "_objeto", return_value={"id": "macro_uf"}), \
                patch.object(cliente, "particiones", return_value={"particiones": [parte]}), \
                patch.dict(os.environ, {"SIF_CHILE_DATA_BASE": override}), \
                patch("urllib.request.urlopen", return_value=io.BytesIO(datos)) as abrir, \
                tempfile.TemporaryDirectory() as tmp:
            cliente.descargar("macro_uf", tmp)
        abrir.assert_called_once_with(
            "https://mirror.example/docs/outputs/macro/macro_uf.parquet", timeout=120
        )

    def test_override_local_de_base_de_datos_descarga_archivo_local(self):
        datos = b"parquet local de prueba"
        parte = {
            "archivo": "outputs/macro/macro_uf.parquet",
            "path": "https://raw.example/original.parquet",
            "sha256": hashlib.sha256(datos).hexdigest(),
        }
        cliente = sif_chile.Sif(base=sif_chile.BASE_CANONICA, conectar=False)
        with tempfile.TemporaryDirectory() as base_datos, \
                tempfile.TemporaryDirectory() as destino:
            fuente = Path(base_datos) / parte["archivo"]
            fuente.parent.mkdir(parents=True)
            fuente.write_bytes(datos)
            with patch.object(cliente, "_objeto", return_value={"id": "macro_uf"}), \
                    patch.object(cliente, "particiones", return_value={"particiones": [parte]}), \
                    patch.dict(os.environ, {"SIF_CHILE_DATA_BASE": base_datos}), \
                    patch("urllib.request.urlopen") as abrir:
                rutas = cliente.descargar("macro_uf", destino)
                self.assertEqual(rutas[0].read_bytes(), datos)
        abrir.assert_not_called()


class Guardia(unittest.TestCase):
    def test_permite_lectura(self):
        for sql in ("SELECT 1", "  with x as (select 1) select * from x",
                    "DESCRIBE SELECT 1", "SUMMARIZE SELECT 1"):
            ok, motivo = guardia.validar(sql)
            self.assertTrue(ok, f"{sql!r}: {motivo}")

    def test_bloquea_escrituras(self):
        for sql in ("DROP VIEW agf_balance", "CREATE TABLE x AS SELECT 1",
                    "INSERT INTO x VALUES (1)", "ATTACH 'x.db'", "INSTALL httpfs"):
            ok, _ = guardia.validar(sql)
            self.assertFalse(ok, f"debió bloquear: {sql!r}")

    def test_bloquea_ctas_disfrazado(self):
        ok, motivo = guardia.validar("SELECT * FROM t INTO nueva")
        self.assertFalse(ok)
        self.assertIn("INTO", motivo)

    def test_bloquea_varias_sentencias(self):
        ok, motivo = guardia.validar("SELECT 1; DROP VIEW x")
        self.assertFalse(ok)
        self.assertIn("2", motivo)

    def test_un_literal_o_un_comentario_no_bloquean(self):
        # Una cuenta que se llame "drop" no puede impedir una consulta legítima.
        for sql in ("SELECT 'drop table'", "SELECT 1 -- drop",
                    "SELECT * FROM t WHERE nombre = 'COPY'"):
            ok, motivo = guardia.validar(sql)
            self.assertTrue(ok, f"{sql!r}: {motivo}")

    def test_un_comentario_no_esconde_una_sentencia(self):
        ok, _ = guardia.validar("-- SELECT 1\nDROP VIEW x")
        self.assertFalse(ok)

    def test_bloquea_funciones_de_tabla_y_archivos(self):
        # El esqueleto borra los literales y no veía read_text('···'); el AST sí.
        for sql in (
            "SELECT * FROM read_text('/etc/passwd')",
            "SELECT read_text('/etc/passwd')",
            "SELECT * FROM '/etc/passwd'",
            "SELECT * FROM glob('/etc/*')",
            "SELECT * FROM read_parquet('datos.parquet')",
            "SELECT * FROM datos.parquet",
            "SELECT/**/ * FROM read_text('/etc/passwd')",
            "SELECT current_setting('threads')",
            "EXPLAIN ANALYZE SELECT * FROM t",
        ):
            ok, motivo = guardia.validar(sql)
            self.assertFalse(ok, f"debió bloquear: {sql!r}")
            self.assertTrue(motivo, f"sin motivo: {sql!r}")

    def test_permite_cte_y_vistas_nombradas(self):
        for sql in (
            "WITH x AS (SELECT 1 AS a) SELECT * FROM x",
            "SELECT * FROM bancos_balance",
            "SELECT count(*) FROM bancos_balance",
        ):
            ok, motivo = guardia.validar(sql)
            self.assertTrue(ok, f"{sql!r}: {motivo}")

    def test_bloquea_bypass_de_barra_antes_de_comilla(self):
        # En DuckDB la barra no escapa la comilla: 'a\' cierra el literal y lo
        # que sigue es otra sentencia. El esqueleto trataba \' como escape,
        # veía un solo literal y aprobaba (mutación/bypass del humo). Servidor
        # (AST) ya lo rechazaba; la consola JS tenía el mismo hueco.
        ok, _ = guardia.validar(r"SELECT 'a\' ; DROP VIEW IF EXISTS t -- '")
        self.assertFalse(ok)

    def test_limpiar_casos_borde(self):
        # Comentario de línea tras saltos previos: corta solo su línea.
        esqueleto = guardia.limpiar("SELECT 1\nSELECT 2 -- oculto ; DROP\nSELECT 3")
        self.assertIn("SELECT 3", esqueleto)
        self.assertNotIn("DROP", esqueleto)
        self.assertNotIn("oculto", esqueleto)
        # Bloque sin cerrar: el resto es comentario.
        self.assertNotIn("DROP", guardia.limpiar("SELECT 1 /* sin cerrar DROP"))
        # Dos bloques: el segundo también se quita entero.
        esqueleto = guardia.limpiar("SELECT /*a*/ 1 /*b DROP*/ FROM t")
        self.assertNotIn("DROP", esqueleto)
        self.assertIn("FROM t", esqueleto)
        # `--` y `/*` dentro de un literal no abren comentario.
        esqueleto = guardia.limpiar("SELECT '--x', '/*y*/'")
        self.assertNotIn("--", esqueleto)
        self.assertNotIn("/*", esqueleto)
        # La comilla duplicada '' no cierra el literal (y el ; de adentro no parte).
        ok, motivo = guardia.validar("SELECT * FROM t WHERE x = 'it''s a drop; trick'")
        self.assertTrue(ok, motivo)
        # None y solo-comentarios se tratan como consulta vacía.
        self.assertEqual(guardia.limpiar(None), "")
        self.assertEqual(guardia.limpiar(""), "")
        for sql in (None, "   -- solo un comentario\n/* y otro */"):
            ok, _ = guardia.validar(sql)
            self.assertFalse(ok, f"debió bloquear: {sql!r}")

    def test_capa_ast_casos_borde(self):
        # La función de tabla escondida en una CTE sigue siéndolo.
        ok, _ = guardia.validar(
            "WITH t AS (SELECT * FROM read_parquet('x.parquet')) SELECT * FROM t")
        self.assertFalse(ok)
        ok, _ = guardia.validar(
            "WITH x AS (SELECT * FROM '/tmp/datos.parquet') SELECT * FROM x")
        self.assertFalse(ok)
        # Vista calificada por esquema y CTE recursiva: permitidas.
        for sql in (
            "SELECT * FROM main.bancos_balance",
            "WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r WHERE n < 3) SELECT * FROM r",
        ):
            ok, motivo = guardia.validar(sql)
            self.assertTrue(ok, f"{sql!r}: {motivo}")

    def test_sql_lanza_valueerror(self):
        sif = sif_chile.connect(base=str(DOCS))
        try:
            with self.assertRaises(ValueError):
                sif.sql("DROP VIEW afp_lista_entidades")
        finally:
            sif.cerrar()


if __name__ == "__main__":
    unittest.main()


class MaterializarFormato(unittest.TestCase):
    """Ramas de formato de _materializar que no necesitan conexión."""

    def test_formato_desconocido_rechaza(self):
        from sif_chile.cliente import _materializar

        with self.assertRaises(ValueError):
            _materializar(None, "SELECT 1", formato="xml")

    def test_pandas_pedido_sin_pandas_instalado(self):
        from sif_chile.cliente import _materializar

        with patch("sif_chile.cliente._hay_pandas", return_value=False), self.assertRaises(ImportError):
            _materializar(None, "SELECT 1", formato="pandas")


class LeerConCache(unittest.TestCase):
    """_leer con caché HTTP: golpea la caché o descarga y la guarda."""

    def test_lee_de_la_cache_sin_red(self):
        from sif_chile.cliente import Sif

        with tempfile.TemporaryDirectory() as tmp:
            sif = Sif(base="https://ejemplo.invalid", cache=tmp, conectar=False)
            destino = Path(tmp) / "contrato" / "api__v2__catalog.json"
            destino.parent.mkdir(parents=True)
            destino.write_bytes(b"{}")
            # Si intentara HTTP, el DNS de ejemplo.invalid fallaría.
            self.assertEqual(sif._leer("api/v2/catalog.json"), b"{}")

    def test_descarga_y_guarda_en_cache(self):
        from sif_chile.cliente import Sif

        with tempfile.TemporaryDirectory() as tmp:
            sif = Sif(base="https://ejemplo.invalid", cache=tmp, conectar=False)
            with patch(
                "sif_chile.cliente.urllib.request.urlopen",
                return_value=io.BytesIO(b"datos"),
            ):
                self.assertEqual(sif._leer("api/v2/catalog.json"), b"datos")
            guardado = Path(tmp) / "contrato" / "api__v2__catalog.json"
            self.assertEqual(guardado.read_bytes(), b"datos")
