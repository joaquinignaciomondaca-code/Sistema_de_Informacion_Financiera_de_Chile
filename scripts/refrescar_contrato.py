#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Regenera, desde cero y en un solo camino, el contrato derivado de lo publicado.

Existe por una condición de carrera real: `macro.yml` publica filas nuevas y corre
`build_macro_web.py` + `build_metricas_publicadas.py` en su propio commit, mientras
`contrato_publicado.yml` regenera la cadena completa cada dos horas. Si la cadena vieja
empieza antes de que llegue el commit macro y termina después, cada script lee un estado
distinto: `build_macro_web` vio las filas nuevas y `build_api` no. Así apareció en `main`
el 2026-11-04 un catálogo con 19.814.981 filas y descargas con 19.814.992, `catalog.json`
una fila atrás de su Parquet y `web_audit` en rojo sin que nadie hubiera tocado el código.

Dos defensas, en este orden:

  1. cabeza estable: si `HEAD` cambió mientras corría la cadena, otro publicador acaba de
     escribir y el resultado mezcla dos estados. Se reintenta completo sobre la cabeza nueva.
  2. verificación completa: al final se corre cada generador con `--check`, que falla si el
     artefacto no coincide con lo que producen los datos publicados. Sin esa compuerta, un
     valor a medio generar se publica y lo descubre el siguiente `web_audit`.

Uso (lo llama `.github/workflows/contrato_publicado.yml`):
    python3 scripts/refrescar_contrato.py
"""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from scripts.cadena_contrato import CADENA  # noqa: E402

GIT = ["git", "-C", str(RAIZ)]


def cpu() -> str:
    """`HEAD` actual, para detectar que la rama se movió mientras corría la cadena."""
    return subprocess.run(
        [*GIT, "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()


class PasoFallido(Exception):
    """Un eslabón de la cadena terminó con error."""


# Código de salida cuando el error se repetiría igual en cualquier reintento. El workflow lo
# distingue de «la rama se movió» (1), que sí se arregla volviendo a empezar.
RC_DETERMINISTA = 2


def correr(script: str, *args: str) -> None:
    print(f"::group::{script} {' '.join(args)}".rstrip(), flush=True)
    try:
        r = subprocess.run([sys.executable, str(RAIZ / "scripts" / script), *args], cwd=RAIZ)
        if r.returncode:
            raise PasoFallido(f"{script} {' '.join(args)}".rstrip() + f" (código {r.returncode})")
    finally:
        print("::endgroup::", flush=True)


def intento(verificar: bool) -> bool:
    """Una pasada completa. Devuelve False si la cabeza se movió a mitad de camino."""
    inicial = cpu()
    for script in CADENA:
        if script == "auditar_contrato.py":
            # `auditar_contrato.py` ya termina con `--check`; sin la bandera enumera y audita.
            correr(script, "--check")
            continue
        correr(script)
        if cpu() != inicial:
            print(f"La cabeza cambió durante {script}: otra publicación entró en la rama.")
            return False
    if verificar:
        for script in CADENA:
            if script in {"verificar_claves.py", "auditar_contrato.py"}:
                continue  # no generan artefactos: solo miden y auditan
            correr(script, "--check")
    return True


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--intentos", type=int, default=3, help="pasadas completas si la cabeza se mueve")
    ap.add_argument("--sin-verificar", action="store_true", help="omite la pasada final de --check")
    a = ap.parse_args(argv)
    for n in range(1, a.intentos + 1):
        inicial = cpu()
        try:
            completo = intento(not a.sin_verificar)
        except PasoFallido as e:
            if cpu() == inicial:
                # Mismos datos y mismo código: repetir da el mismo error. Entre el 21 y el 22 de
                # diciembre de 2026 nueve corridas seguidas gastaron 30 minutos cada una así, y
                # al morir por tiempo quedaron como «cancelled», que nadie miraba.
                print(f"::error title=Contrato derivado::falló {e}; no se reintenta porque ni los "
                      "datos ni el código cambiaron")
                return RC_DETERMINISTA
            print(f"Falló {e}, pero la rama se movió mientras corría: se rehace sobre la cabeza nueva.")
            completo = False
        if completo:
            print(f"Contrato derivado regenerado y verificado (intento {n}/{a.intentos}).")
            return 0
        if n < a.intentos:
            time.sleep(15)
    print("::error title=Contrato derivado::la rama no dejó de moverse; no se publica un contrato a medias")
    return 1


if __name__ == "__main__":
    sys.exit(main())
