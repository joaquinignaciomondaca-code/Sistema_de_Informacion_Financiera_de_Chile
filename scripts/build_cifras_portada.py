#!/usr/bin/env python3
"""Pone al día las cifras de respaldo (sin JavaScript) de `docs/index.html`.

La portada repinta esas cifras en el navegador, pero el HTML las trae escritas para quien entra sin
JavaScript y para los buscadores. Este paso las escribe con el mismo código que usa la página
(`alcance.js` y `portada.js`), así que necesita `node`, que los runners de GitHub ya traen.

    python3 scripts/build_cifras_portada.py            # escribe
    python3 scripts/build_cifras_portada.py --check    # falla si alguna quedó atrás
"""
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

if __name__ == "__main__":
    modo = "--respaldo" if "--check" in sys.argv else "--escribir"
    sys.exit(subprocess.run(["node", str(RAIZ / "scripts" / "audit_cifras.js"), modo], cwd=RAIZ).returncode)
