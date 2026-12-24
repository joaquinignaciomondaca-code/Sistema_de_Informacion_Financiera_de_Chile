#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Compuerta de autoría: ningún commit nuevo puede sumar identidades al panel «Contributors».

GitHub arma el panel y el gráfico de contribuyentes con los **autores** de los commits
alcanzables desde la rama predeterminada, y suma como contribuyente a cada
`Co-authored-by:` del mensaje. El `.mailmap` sólo unifica nombres en `git log`: no
interviene en ese panel. Por eso un commit firmado por un bot, por un agente o por un
alias del dueño vuelve a abrir la lista aunque el historial esté purgado.

Esta compuerta corre sobre el rango de commits de un PR o de un push y falla si:

  * el **autor** de un commit no es la cuenta dueña (es lo que cuenta el panel);
  * el mensaje lleva `Co-authored-by:` de alguien distinto del dueño;
  * con `--workflows`, algún workflow que hace `git commit` no fija esa identidad
    (o pasa `--author=` con otro correo), que es cómo volvería `github-actions[bot]`.

El **committer** se informa como aviso y no hace fallar la compuerta: no alimenta el
panel y GitHub lo reescribe en las fusiones hechas desde la web
(`GitHub <noreply@github.com>`). Con `--estricto-committer` también se exige.

Uso:
    python3 scripts/auditar_autoria.py                      # origin/main..HEAD
    python3 scripts/auditar_autoria.py --rango A..B
    python3 scripts/auditar_autoria.py --todos --workflows
    python3 scripts/auditar_autoria.py --json

Salida: código 0 si el rango está limpio; 1 si hay hallazgos que el panel contaría;
2 si no se puede auditar (clon superficial, rango inexistente, git ausente).
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]

DUENO = (
    "joaquinignaciomondaca-code",
    "234955610+joaquinignaciomondaca-code@users.noreply.github.com",
)
CERO = "0" * 40
COAUTOR = re.compile(r"^\s*co-authored-by:\s*(?P<nombre>[^<]*?)\s*<(?P<email>[^>]+)>\s*$", re.I | re.M)
AUTOR_FORZADO = re.compile(r"--author=[\"']?[^<\"'\n]*<(?P<email>[^>]+)>")
COMMIT_EN_WORKFLOW = re.compile(r"git\s+commit\b")

# tipo → ¿hace fallar la compuerta?
TIPOS = {
    "autor": True,
    "coautor": True,
    "workflow": True,
    "committer": False,  # aviso: no alimenta el panel
}

Hallazgo = collections.namedtuple("Hallazgo", "tipo donde detalle")


def git(*args: str, repo: Path = RAIZ) -> str:
    """Ejecuta git en `repo` y devuelve la salida como texto UTF-8."""
    proceso = subprocess.run(
        ["git", *args],
        cwd=str(repo),
        capture_output=True,
    )
    if proceso.returncode != 0:
        error = proceso.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError(error or f"git {' '.join(args)} falló sin mensaje")
    return proceso.stdout.decode("utf-8", "replace")


def normalizar_rango(rango: str) -> str | None:
    """Un `before` en ceros (rama nueva) equivale a revisar todo lo alcanzable desde `after`."""
    if ".." not in rango:
        return rango
    izquierda, _, derecha = rango.partition("..")
    izquierda = izquierda.lstrip("^")
    if izquierda and set(izquierda) == {"0"}:
        return derecha or None
    return rango


def commits(rango: str | None, repo: Path = RAIZ) -> list[dict[str, str]]:
    """Lee autor, committer y mensaje de cada commit del rango (o de todo el historial)."""
    formato = "%H%x1f%an%x1f%ae%x1f%cn%x1f%ce%x1f%B%x1e"
    argumentos = ["log", f"--format={formato}"]
    if rango:
        argumentos.append(rango)
    salida = git(*argumentos, repo=repo)
    leidos = []
    for bruto in salida.split("\x1e"):
        bruto = bruto.strip("\n")
        if not bruto:
            continue
        campos = bruto.split("\x1f")
        if len(campos) < 6:
            continue
        sha, autor_nombre, autor_email, committer_nombre, committer_email = campos[:5]
        leidos.append(
            {
                "sha": sha.strip(),
                "autor_nombre": autor_nombre,
                "autor_email": autor_email,
                "committer_nombre": committer_nombre,
                "committer_email": committer_email,
                "mensaje": "\x1f".join(campos[5:]),
            }
        )
    return leidos


def coautores(mensaje: str) -> list[tuple[str, str]]:
    """Trailers `Co-authored-by:` del mensaje: (nombre, correo)."""
    return [(m.group("nombre").strip(), m.group("email").strip()) for m in COAUTOR.finditer(mensaje)]


def hallazgos_commits(lista: list[dict[str, str]], estricto_committer: bool = False) -> list[Hallazgo]:
    dueño = DUENO[1].lower()
    encontrados = []
    for commit in lista:
        corto = commit["sha"][:9]
        if commit["autor_email"].lower() != dueño:
            encontrados.append(
                Hallazgo("autor", corto, f'autor «{commit["autor_nombre"]} <{commit["autor_email"]}>»')
            )
        if commit["committer_email"].lower() != dueño:
            encontrados.append(
                Hallazgo(
                    "committer",
                    corto,
                    f'committer «{commit["committer_nombre"]} <{commit["committer_email"]}>»',
                )
            )
        for nombre, email in coautores(commit["mensaje"]):
            if email.lower() != dueño:
                encontrados.append(Hallazgo("coautor", corto, f'coautor «{nombre} <{email}>»'))
    return encontrados


def hallazgos_workflows(raiz: Path = RAIZ) -> list[Hallazgo]:
    """Todo workflow que commitea debe fijar la identidad del dueño (y no forzar otra con --author)."""
    encontrados = []
    for ruta in sorted((raiz / ".github" / "workflows").glob("*.y*ml")):
        # Se ignoran las líneas de comentario: un `git commit` explicado en un comentario
        # no commitea nada y no debe hacer fallar la compuerta.
        texto = re.sub(r"^\s*#.*$", "", ruta.read_text(encoding="utf-8", errors="replace"), flags=re.M)
        if not COMMIT_EN_WORKFLOW.search(texto):
            continue
        if DUENO[1] not in texto:
            encontrados.append(
                Hallazgo("workflow", ruta.name, "hace `git commit` sin fijar el `user.email` de la cuenta dueña")
            )
        for forzado in AUTOR_FORZADO.finditer(texto):
            if forzado.group("email").lower() != DUENO[1].lower():
                encontrados.append(
                    Hallazgo("workflow", ruta.name, f'usa `--author` con «{forzado.group("email")}»')
                )
    return encontrados


def describir(hallazgo: Hallazgo) -> str:
    etiqueta = "aviso" if not TIPOS.get(hallazgo.tipo, True) else "hallazgo"
    return f"{etiqueta}: {hallazgo.donde} · {hallazgo.detalle}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Falla si un commit del rango sumaría identidades ajenas al panel «Contributors»."
    )
    parser.add_argument(
        "--rango",
        default=None,
        help="rango de git a auditar; por omisión origin/main..HEAD si existe, o HEAD",
    )
    parser.add_argument("--todos", action="store_true", help="audita todo el historial alcanzable desde HEAD")
    parser.add_argument("--workflows", action="store_true", help="audita también los workflows que hacen git commit")
    parser.add_argument("--estricto-committer", action="store_true", help="también exige el committer del dueño")
    parser.add_argument("--json", action="store_true", help="salida JSON")
    args = parser.parse_args(argv)

    rango = None
    if args.todos:
        rango = None
    elif args.rango:
        rango = normalizar_rango(args.rango)
    else:
        try:
            git("rev-parse", "--verify", "--quiet", "origin/main")
            rango = "origin/main..HEAD"
        except RuntimeError:
            rango = "HEAD"

    try:
        lista = commits(rango)
    except RuntimeError as error:
        print(f"::error title=Autoría::no se pudo auditar el rango {rango or 'historial'}: {error}")
        return 2

    encontrados = hallazgos_commits(lista, estricto_committer=args.estricto_committer)
    if args.workflows:
        encontrados += hallazgos_workflows()

    fallos = [h for h in encontrados if TIPOS.get(h.tipo, True)]
    avisos = [h for h in encontrados if not TIPOS.get(h.tipo, True)]

    if args.json:
        print(
            json.dumps(
                {
                    "rango": rango or "historial completo",
                    "commits": len(lista),
                    "hallazgos": [h._asdict() for h in fallos],
                    "avisos": [h._asdict() for h in avisos],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        for hallazgo in fallos:
            print(f"::error title=Autoría::{describir(hallazgo)}" if os.environ.get("GITHUB_ACTIONS") else describir(hallazgo))
        for hallazgo in avisos:
            print(f"::warning title=Autoría::{describir(hallazgo)}" if os.environ.get("GITHUB_ACTIONS") else describir(hallazgo))
        if fallos:
            print(
                f"\n{len(fallos)} hallazgo(s) en {len(lista)} commit(s) ({rango or 'historial completo'}).\n"
                f"El panel «Contributors» cuenta a esos autores. Corrige la firma antes de fusionar:\n"
                "  git commit --amend --reset-author -m \"...\"        # último commit\n"
                "  git rebase --exec 'git commit --amend --reset-author --no-edit' origin/main\n"
                "y deja la identidad con `git config user.name` / `user.email` (ver docs/AUTORIA.md)."
            )
        else:
            print(f"autoría limpia: {len(lista)} commit(s) sin identidades ajenas ({rango or 'historial completo'}).")

    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
