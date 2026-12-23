#!/usr/bin/env python3
"""Prepara, en una copia aparte, un historial sin los identificadores que ya no se publican.

No hace push ni toca este repositorio: deja lista la copia, la comprueba y escribe en ella
`publicar.sh`, con el push. La reescritura cambia todos los SHA, así que la ejecuta el dueño una sola vez y
siempre **después** de `scripts/rotar_seudonimos.py`; si no, los archivos vigentes serían parte de
lo que hay que borrar, y el script se niega.

Decide por contenido y no por ruta. Un archivo del historial se retira si es anterior a la rotación
y tiene:
  * seudónimos `EMI-` o `BIEN-` (sin sal: se revierten probando RUT);
  * RUT de probables personas naturales en `rut_emisor` de la cartera de fondos de inversión;
  * rol o dirección de los bienes raíces de seguros, también dentro del ZIP original de la CMF;
  * correos de contacto del registro FinTech.
Los registros que publican RUT de personas a propósito (`privacidad.OBJETOS_CON_RUT_DE_PERSONAS`)
no se tocan.

En la misma pasada deja al dueño como autor y committer, y quita los `Co-authored-by`.

    git clone --mirror <url> respaldo.git        # copia de seguridad: guardarla, es privada
    git clone --mirror respaldo.git purga.git
    git -C purga.git remote set-url origin <url>
    pip install git-filter-repo==2.47.0 pyarrow==21.0.0 pandas==2.2.3
    python scripts/purgar_historial.py purga.git              # informa
    python scripts/purgar_historial.py purga.git --apply      # reescribe esa copia
"""
from __future__ import annotations

import argparse
import collections
import csv
import io
import json
import re
import shlex
import subprocess
import sys
import zipfile
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from pipelines.auto import privacidad  # noqa: E402

DUENO = ("joaquinignaciomondaca-code", "234955610+joaquinignaciomondaca-code@users.noreply.github.com")
PREFIJOS = ("EMI-", "BIEN-")
SEUDONIMO = re.compile(rb"\b(?:EMI|BIEN)-[0-9a-f]{12}\b")
CONTACTO_JSON = re.compile(rb'"(?:%s)"\s*:\s*"[^"@]+@' % "|".join(privacidad.COLUMNAS_CONTACTO).encode())
ZIP_CMF = re.compile(r"^[a-z]\d{6}[vg]\.\d{7,8}$")  # archivo de una aseguradora, Circular 1835
MANIFIESTOS = ("docs/outputs/fi/manifest.json", "docs/outputs/seguros/manifest.json")


def git(repo, *args, entrada=None) -> str:
    # En bytes y con UTF-8 explícito: en Windows, el modo texto cambia los finales de línea que
    # recibe git y lee su salida como cp1252.
    datos = entrada.encode("utf-8") if entrada is not None else None
    return subprocess.run(["git", "-C", str(repo), *args], input=datos, check=True,
                          capture_output=True).stdout.decode("utf-8", "replace")


def motivos(ruta: str, datos: bytes, entidades) -> set[str]:
    """Por qué hay que retirar este archivo; vacío si puede quedarse."""
    if datos[:4] == b"PAR1":
        tabla = pq.read_table(io.BytesIO(datos))
        columnas = ((c.name, tabla.column(i).unique().to_pylist()) for i, c in enumerate(tabla.schema)
                    if pa.types.is_string(c.type) or pa.types.is_large_string(c.type)
                    or pa.types.is_dictionary(c.type) or c.name == "rut_emisor")
    elif ruta.lower().endswith(".csv"):
        filas = csv.reader(io.StringIO(datos.decode("utf-8", "replace")))
        cabecera = next(filas, [])
        valores = [set() for _ in cabecera]
        for fila in filas:
            for v, celda in zip(valores, fila):
                v.add(celda)
        columnas = zip(cabecera, valores)
    else:
        hallados = set()
        if SEUDONIMO.search(datos):
            hallados.add("seudónimos sin sal")
        if CONTACTO_JSON.search(datos):
            hallados.add("correos de contacto")
        if datos[:2] == b"PK" and any(ZIP_CMF.match(Path(n).name)
                                      for n in zipfile.ZipFile(io.BytesIO(datos)).namelist()):
            hallados.add("archivo original de la CMF")
        return hallados
    hallados = set()
    for nombre, valores in columnas:
        valores = [str(v) for v in valores if v not in (None, "")]
        if any(v.startswith(PREFIJOS) for v in valores):
            hallados.add("seudónimos sin sal")
        if valores and nombre in privacidad.COLUMNAS_CONTACTO:
            hallados.add("correos de contacto")
        if valores and "bienes_raices" in ruta and nombre in privacidad.COLUMNAS_RETIRADAS:
            hallados.add("rol o dirección de inmuebles")
        if nombre == "rut_emisor" and "cartera_nacional" in ruta and any(
                not v.startswith(PREFIJOS) and privacidad.es_probable_persona_natural(v, entidades)
                for v in valores):
            hallados.add("RUT de probables personas naturales")
    return hallados


def leer_blobs(repo, shas):
    p = subprocess.Popen(["git", "-C", str(repo), "cat-file", "--batch"],
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for sha in shas:
        p.stdin.write(f"{sha}\n".encode())
        p.stdin.flush()
        tamano = int(p.stdout.readline().split()[2])
        datos = p.stdout.read(tamano)
        p.stdout.read(1)
        yield sha, datos
    p.stdin.close()
    p.wait()


def objetos(repo, *revs) -> dict[str, str]:
    """{sha: ruta} de los archivos alcanzables desde `revs`."""
    lista = git(repo, "rev-list", "--objects", *revs)
    rutas = dict(linea.partition(" ")[::2] for linea in lista.splitlines() if " " in linea)
    tipos = git(repo, "cat-file", "--batch-check=%(objectname) %(objecttype)", entrada="\n".join(rutas) + "\n")
    return {s: rutas[s] for s, t in (l.split() for l in tipos.splitlines()) if t == "blob"}


def rotados(repo, commit: str) -> bool:
    """¿Todos los cierres de los dos sectores llevan la marca de la sal en este commit?"""
    for ruta in MANIFIESTOS:
        periodos = json.loads(git(repo, "show", f"{commit}:{ruta}"))["periodos"]
        if not periodos or not all(m.get("seudonimos_con_sal") for m in periodos.values()):
            return False
    return True


def commit_de_rotacion(repo) -> str | None:
    """Primer commit de `main` con toda la serie rotada."""
    if not rotados(repo, "main"):
        return None
    ultimo = None
    for commit in git(repo, "log", "--first-parent", "--format=%H", "main", "--", *MANIFIESTOS).split():
        if not rotados(repo, commit):
            break
        ultimo = commit
    return ultimo


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("copia", type=Path, help="clon --mirror hecho solo para esto")
    ap.add_argument("--apply", action="store_true", help="reescribe la copia (nunca hace push)")
    a = ap.parse_args(argv)
    repo = a.copia.resolve()
    if git(repo, "rev-parse", "--is-bare-repository").strip() != "true" or (repo / "shallow").exists():
        ap.error("la copia tiene que ser un `git clone --mirror` completo")
    rotacion = commit_de_rotacion(repo)
    if rotacion is None:
        ap.error("`main` tiene cierres sin `seudonimos_con_sal`: primero hay que ejecutar la rotación")

    # Lo nuevo desde la rotación ya lleva sal: solo puede sobrar lo que es alcanzable sin ella. Las
    # demás ramas y las copias de PR cuentan como anteriores, salvo lo que también esté en `main`.
    ramas = {r: s for s, r in (l.split() for l in
             git(repo, "for-each-ref", "--format=%(objectname) %(refname)", "refs/heads").splitlines())}
    posteriores = set(objetos(repo, "main", f"^{rotacion}^"))
    candidatos = {s: r for s, r in objetos(repo, "--all").items() if s not in posteriores}
    entidades = privacidad.cargar_entidades_conocidas()
    retirar, resumen, ilegibles = [], collections.Counter(), []
    for sha, datos in leer_blobs(repo, candidatos):
        try:
            hallados = motivos(candidatos[sha], datos, entidades)
        except Exception as e:  # un archivo ilegible se informa, no se da por limpio
            ilegibles.append(f"{candidatos[sha]} ({sha[:10]}): {e!r}"[:200])
            continue
        if hallados:
            retirar.append(sha)
            resumen.update(hallados)
    vigentes = set(retirar) & {l.split()[2] for l in git(repo, "ls-tree", "-r", "main").splitlines()}
    print(f"Rotación: {rotacion[:10]}. Archivos revisados: {len(candidatos):,}. Por retirar: {len(retirar)}")
    for motivo, n in resumen.most_common():
        print(f"  {n:4} con {motivo}")
    for x in ilegibles:
        print(f"  ILEGIBLE {x}")
    if vigentes or ilegibles:
        print(f"Se detiene: {len(vigentes)} archivos por retirar siguen publicados y {len(ilegibles)} no se pudieron leer")
        return 1
    if not a.apply:
        return 0

    url = git(repo, "remote", "get-url", "origin").strip()  # filter-repo borra el remoto
    antes = {r: git(repo, "rev-parse", f"{r}^{{tree}}").strip() for r in ramas}
    commits = git(repo, "rev-list", "--count", "main").strip()
    lista = repo / "retirar.txt"
    lista.write_bytes(("\n".join(retirar) + "\n").encode())
    nombre, correo = (repr(x.encode()) for x in DUENO)
    p = subprocess.run(
        ["git", "filter-repo", "--force", "--strip-blobs-with-ids", str(lista),
         "--prune-empty", "never", "--prune-degenerate", "never",
         "--name-callback", f"return {nombre}", "--email-callback", f"return {correo}",
         "--message-callback",
         r"return re.sub(rb'(?im)^co-authored-by:.*(?:\n|\Z)', b'', message).rstrip() + b'\n'"],
        cwd=repo, capture_output=True)
    (repo / "filter-repo.log").write_bytes(p.stdout + p.stderr)
    if p.returncode:
        print(p.stderr.decode("utf-8", "replace")[-2000:])
        return 1

    fallos = []
    if git(repo, "rev-parse", "main^{tree}").strip() != antes["refs/heads/main"]:
        fallos.append("el contenido de `main` cambió")
    if git(repo, "rev-list", "--count", "main").strip() != commits:
        fallos.append("cambió la cantidad de commits de `main`")
    if set(retirar) & set(objetos(repo, "--all")):
        fallos.append("quedan archivos que había que retirar")
    if set(git(repo, "log", "--all", "--format=%an <%ae>%n%cn <%ce>").splitlines()) != {"%s <%s>" % DUENO}:
        fallos.append("quedan identidades ajenas")
    if re.search(r"(?im)^co-authored-by:", git(repo, "log", "--all", "--format=%B")):
        fallos.append("quedan coautores")
    for f in fallos:
        print(f"[FALLA] {f}")
    if fallos:
        return 1
    otras = [r for r in ramas if r != "refs/heads/main" and git(repo, "rev-parse", f"{r}^{{tree}}").strip() != antes[r]]
    # Todo o nada, y solo si cada rama sigue donde estaba al clonar: un publicador que haya escrito
    # entremedio hace fallar el push completo y hay que empezar de nuevo desde un clon fresco.
    orden = ["git", "push", "--atomic", *(f"--force-with-lease={r}:{s}" for r, s in sorted(ramas.items())),
             url, *(f"{r}:{r}" for r in sorted(ramas))]
    guion = repo / "publicar.sh"
    guion.write_bytes(('#!/bin/sh\nset -e\ncd "$(dirname "$0")"\n' + " \\\n  ".join(map(shlex.quote, orden)) + "\n").encode("utf-8"))
    print(f"\nCopia lista: {commits} commits en `main`, con el mismo contenido final. {len(otras)} de "
          f"{len(ramas) - 1} ramas pierden archivos retirados.\n"
          f"Con los workflows en pausa, publicar desde Git Bash con: sh '{guion.as_posix()}'")
    print("\nQuedan fuera del alcance de git: las copias `refs/pull/*` y la caché de GitHub. Hay que "
          "pedir a GitHub Support que las borre.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
