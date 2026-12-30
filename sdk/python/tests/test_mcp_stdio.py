"""El servidor MCP por stdio, tal como lo arranca un cliente, y `main()`.

La integración levanta `python -m sif_chile.mcp` en un subproceso y habla
JSON-RPC por stdin/stdout: initialize, tools/list y tools/call legítimas y
hostiles, además de que el proceso termina limpio al cerrar stdin. Es la
prueba que faltaba para cubrir `main()` (integración de transporte): antes
de ella, ese tramo solo se ejercitaba a mano.

Las rutas de `main()` sin servidor real (errores de arranque y modo HTTP)
se prueban con stubs, sin abrir sockets.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import queue
import subprocess
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

from sif_chile import mcp as sif_mcp


def _buscar_docs() -> Path:
    """La carpeta docs/ del repo, subiendo desde este archivo."""
    for padre in Path(__file__).resolve().parents:
        candidata = padre / "docs"
        if (candidata / "api" / "v2" / "catalog.json").is_file():
            return candidata
    raise RuntimeError("no se encontró docs/api/v2/catalog.json sobre este archivo")


DOCS = _buscar_docs()
RAIZ = DOCS.parent
SDK = Path(__file__).resolve().parents[1]

try:
    import mcp  # noqa: F401

    HAY_MCP = True
except ImportError:
    HAY_MCP = False


@unittest.skipUnless(HAY_MCP, "requiere el paquete mcp (pip install mcp)")
class MCPStdio(unittest.TestCase):
    """Habla con el subproceso como lo haría Claude Desktop u otro cliente."""

    def setUp(self):
        env = {
            **os.environ,
            "SIF_CHILE_BASE": str(DOCS),
            "PYTHONPATH": str(SDK) + os.pathsep + os.environ.get("PYTHONPATH", ""),
        }
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "sif_chile.mcp"],
            cwd=str(RAIZ),
            env=env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
        )
        self.cola: queue.Queue = queue.Queue()
        self.hilo = threading.Thread(target=self._lector, daemon=True)
        self.hilo.start()

    def tearDown(self):
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
        except OSError:
            pass
        try:
            self.proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.proc.kill()
            self.proc.wait(timeout=5)

    def _lector(self):
        for linea in self.proc.stdout:  # type: ignore[union-attr]
            try:
                self.cola.put(json.loads(linea))
            except json.JSONDecodeError:
                continue  # el servidor puede imprimir avisos por stdout; se ignoran

    def _enviar(self, objeto: dict) -> None:
        self.proc.stdin.write(json.dumps(objeto) + "\n")  # type: ignore[union-attr]
        self.proc.stdin.flush()

    def _esperar(self, ident: int, timeout: float = 30) -> dict:
        try:
            while True:
                msg = self.cola.get(timeout=timeout)
                if msg.get("id") == ident:
                    return msg
        except queue.Empty:
            self.fail(f"sin respuesta para id={ident} en {timeout}s")

    def _inicializar(self) -> None:
        self._enviar(
            {
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2024-11-05",
                    "capabilities": {},
                    "clientInfo": {"name": "prueba", "version": "0"},
                },
            }
        )
        respuesta = self._esperar(1)
        self.assertIn("result", respuesta)
        self.assertIn("sif_ejecutar", json.dumps(respuesta["result"], ensure_ascii=False))
        self._enviar({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def _llamar(self, ident: int, sql: str) -> dict:
        self._enviar(
            {
                "jsonrpc": "2.0",
                "id": ident,
                "method": "tools/call",
                "params": {"name": "sif_ejecutar", "arguments": {"sql": sql}},
            }
        )
        respuesta = self._esperar(ident)
        texto = respuesta["result"]["content"][0]["text"]
        return json.loads(texto)

    def test_flujo_completo_y_cierre_limpio(self):
        self._inicializar()
        self._enviar({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
        nombres = {t["name"] for t in self._esperar(2)["result"]["tools"]}
        self.assertEqual(nombres, {"sif_buscar", "sif_ejecutar"})

        # La otra herramienta también está viva a través del transporte.
        self._enviar(
            {
                "jsonrpc": "2.0",
                "id": 25,
                "method": "tools/call",
                "params": {"name": "sif_buscar", "arguments": {"texto": "seguros renta fija"}},
            }
        )
        ficha = json.loads(self._esperar(25)["result"]["content"][0]["text"])
        self.assertEqual(ficha["objetos"][0]["id"], "seguros_renta_fija")

        datos = self._llamar(3, "SELECT count(*) AS c FROM seguros_lista_entidades")
        self.assertEqual(datos["columnas"], ["c"])
        self.assertEqual(len(datos["datos"]), 1)

        # El guardia rechaza leer archivos también vía MCP, con sobre de error.
        hostil = self._llamar(4, "SELECT * FROM read_text('/etc/passwd')")
        self.assertIn("error", hostil)
        self.assertEqual(hostil.get("clase"), "refused")
        self.assertNotIn("root:", json.dumps(hostil, ensure_ascii=False))

        # Al cerrar stdin el proceso termina por sí solo, con código 0.
        self.proc.stdin.close()  # type: ignore[union-attr]
        self.assertEqual(self.proc.wait(timeout=10), 0)

    def test_dos_llamadas_en_paralelo_no_colisionan(self):
        # Regresión del humo: dos tools/call simultáneas sobre el cliente
        # singleton devolvían «connection is busy» antes de serializar.
        self._inicializar()
        self._enviar(
            {
                "jsonrpc": "2.0",
                "id": 10,
                "method": "tools/call",
                "params": {
                    "name": "sif_ejecutar",
                    "arguments": {"sql": "SELECT count(*) AS c FROM seguros_lista_entidades"},
                },
            }
        )
        self._enviar(
            {
                "jsonrpc": "2.0",
                "id": 11,
                "method": "tools/call",
                "params": {"name": "sif_ejecutar", "arguments": {"sql": "SELECT count(*) AS c FROM bancos_balance"}},
            }
        )
        for ident in (10, 11):
            datos = self._llamar_directo(ident)
            self.assertNotIn("error", datos, datos)

    def _llamar_directo(self, ident: int) -> dict:
        respuesta = self._esperar(ident)
        return json.loads(respuesta["result"]["content"][0]["text"])


class ServidorFalso:
    """Registra cómo lo arrancó main(), sin servir nada."""

    def __init__(self):
        self.arranques: list[str] = []

    def run(self, transporte: str) -> None:
        self.arranques.append(transporte)


class MainMcp(unittest.TestCase):
    """Las rutas de arranque de `main()`: errores y modo HTTP, con stubs."""

    def _correr_main(self, argv, **parches):
        salida = io.StringIO()
        with (
            contextlib.redirect_stderr(salida),
            contextlib.ExitStack() as pila,
        ):
            for destino, valor in parches.items():
                pila.enter_context(mock.patch(destino, valor))
            codigo = sif_mcp.main(argv)
        return codigo, salida.getvalue()

    def test_ayuda_sale_con_codigo_cero(self):
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit) as ctx:
            sif_mcp.main(["--help"])
        self.assertEqual(ctx.exception.code, 0)

    def test_sin_paquete_mcp_avisa_y_devuelve_2(self):
        codigo, error = self._correr_main(
            [], **{"sif_chile.mcp.crear_servidor": mock.Mock(side_effect=ImportError("no"))}
        )
        self.assertEqual(codigo, 2)
        self.assertIn("pip install mcp", error)

    def test_stdio_arranca_y_devuelve_0(self):
        falso = ServidorFalso()
        codigo, _ = self._correr_main([], **{"sif_chile.mcp.crear_servidor": lambda: falso})
        self.assertEqual(codigo, 0)
        self.assertEqual(falso.arranques, ["stdio"])

    def test_http_sin_uvicorn_devuelve_2(self):
        with mock.patch.dict(sys.modules, {"uvicorn": None}):
            codigo, error = self._correr_main(["--http"], **{"sif_chile.mcp.crear_servidor": ServidorFalso})
        self.assertEqual(codigo, 2)
        self.assertIn("uvicorn", error)

    def test_http_sin_transporte_seguro_devuelve_2(self):
        uvicorn_falso = mock.Mock()
        with mock.patch.dict(sys.modules, {"uvicorn": uvicorn_falso}):
            codigo, error = self._correr_main(
                ["--http"],
                **{
                    "sif_chile.mcp.crear_servidor": ServidorFalso,
                    "sif_chile.mcp.crear_app_http": mock.Mock(side_effect=RuntimeError("El modo HTTP requiere mcp>=2")),
                },
            )
        self.assertEqual(codigo, 2)
        self.assertIn("mcp>=2", error)
        uvicorn_falso.run.assert_not_called()

    def test_http_ubicuo_arranca_uvicorn_y_devuelve_0(self):
        uvicorn_falso = mock.Mock()
        app_centinela = object()
        with mock.patch.dict(sys.modules, {"uvicorn": uvicorn_falso}):
            codigo, _ = self._correr_main(
                ["--http", "--port", "18099"],
                **{
                    "sif_chile.mcp.crear_servidor": ServidorFalso,
                    "sif_chile.mcp.crear_app_http": mock.Mock(return_value=app_centinela),
                },
            )
        self.assertEqual(codigo, 0)
        _, kwargs = uvicorn_falso.run.call_args
        self.assertEqual(kwargs["port"], 18099)
        self.assertEqual(kwargs["host"], "127.0.0.1")

    def test_lista_de_hosts_parsea_y_descarta_vacios(self):
        self.assertEqual(sif_mcp._lista("a:1, b:2,,  c:3 "), ["a:1", "b:2", "c:3"])
        self.assertEqual(sif_mcp._lista(None), [])
        self.assertEqual(sif_mcp._lista(""), [])


class ServidorHTTPFalso:
    """Captura la configuración de transporte sin levantar nada."""

    def __init__(self):
        self.llamada = None

    def streamable_http_app(self, transport_security=None, host=None):
        self.llamada = (transport_security, host)
        return object()


@unittest.skipUnless(HAY_MCP, "requiere mcp>=2 (transporte HTTP)")
class CrearAppHttp(unittest.TestCase):
    """Hosts/orígenes por defecto y por entorno de `crear_app_http`."""

    def _crear(self, entorno):
        falso = ServidorHTTPFalso()
        with mock.patch.dict(os.environ, entorno, clear=False):
            for clave in ("SIF_MCP_ALLOWED_HOSTS", "SIF_MCP_ALLOWED_ORIGINS"):
                if clave not in entorno:
                    os.environ.pop(clave, None)
            try:
                sif_mcp.crear_app_http(falso, host="127.0.0.1", port=8001)
            except RuntimeError as exc:
                self.skipTest(f"sin transporte HTTP: {exc}")
        return falso.llamada

    def test_sin_entorno_usa_loopback(self):
        seguridad, _host = self._crear({})
        self.assertIn("127.0.0.1:8001", seguridad.allowed_hosts)
        self.assertIn("localhost:*", seguridad.allowed_hosts)
        self.assertTrue(any(o.startswith("http://127.0.0.1") for o in seguridad.allowed_origins))

    def test_con_entorno_usa_lo_declarado(self):
        seguridad, _host = self._crear(
            {
                "SIF_MCP_ALLOWED_HOSTS": "datos.example.cl",
                "SIF_MCP_ALLOWED_ORIGINS": "https://datos.example.cl",
            }
        )
        self.assertEqual(seguridad.allowed_hosts, ["datos.example.cl"])
        self.assertEqual(seguridad.allowed_origins, ["https://datos.example.cl"])


if __name__ == "__main__":
    unittest.main()
