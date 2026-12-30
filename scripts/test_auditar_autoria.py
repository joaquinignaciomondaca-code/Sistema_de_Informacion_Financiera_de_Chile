"""La compuerta de autoría detecta autores, coautores y workflows que no fijan la identidad del dueño."""
from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from scripts import auditar_autoria as a

AJENO = ("Arena Agent", "agent@arena.ai")
OTRO = ("Otra Persona", "otra@example.com")


def git(cwd: Path, *args: str, env: dict[str, str] | None = None) -> str:
    completo = dict(os.environ, **(env or {}))
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True, env=completo
    ).stdout


@unittest.skipUnless(shutil.which("git"), "requiere git")
class CommitsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        git(self.repo, "init", "-q", "-b", "main")
        git(self.repo, "config", "user.name", a.DUENO[0])
        git(self.repo, "config", "user.email", a.DUENO[1])
        (self.repo / "a.txt").write_text("1", encoding="utf-8")
        git(self.repo, "add", "a.txt")

    def commit(self, mensaje: str, autor=AJENO, committer=None) -> None:
        committer = committer or autor
        env = {
            "GIT_AUTHOR_NAME": autor[0],
            "GIT_AUTHOR_EMAIL": autor[1],
            "GIT_COMMITTER_NAME": committer[0],
            "GIT_COMMITTER_EMAIL": committer[1],
        }
        git(self.repo, "commit", "-q", "--allow-empty", "-m", mensaje, env=env)

    def auditar(self, estricto: bool = False) -> list[a.Hallazgo]:
        return a.hallazgos_commits(a.commits("HEAD", repo=self.repo), estricto_committer=estricto)

    def tipos(self, estricto: bool = False) -> list[str]:
        return [h.tipo for h in self.auditar(estricto)]

    def test_commit_del_dueno_queda_limpio(self):
        self.commit("Datos: publicar período", autor=a.DUENO)
        self.assertEqual(self.tipos(), [])

    def test_autor_ajeno_es_hallazgo(self):
        self.commit("Datos: publicar período", autor=AJENO)
        self.assertIn("autor", self.tipos())

    def test_coautor_ajeno_es_hallazgo(self):
        self.commit("Datos: publicar período\n\nCo-authored-by: Arena Agent <agent@arena.ai>", autor=a.DUENO)
        self.assertIn("coautor", self.tipos())

    def test_coautor_igual_al_dueno_no_es_hallazgo(self):
        self.commit(f"Datos: publicar período\n\nCo-authored-by: {a.DUENO[0]} <{a.DUENO[1]}>", autor=a.DUENO)
        self.assertEqual(self.tipos(), [])

    def test_committer_ajeno_solo_avisa_salvo_estricto(self):
        self.commit("Datos: publicar período", autor=a.DUENO, committer=OTRO)
        self.assertEqual(self.tipos(), ["committer"])
        self.assertFalse(a.TIPOS["committer"])
        self.assertIn("committer", self.tipos(estricto=True))

    def test_rango_en_ceros_equivale_a_todo_el_historial(self):
        self.commit("Datos: uno", autor=a.DUENO)
        self.commit("Datos: dos", autor=AJENO)
        self.assertEqual(a.normalizar_rango("0" * 40 + "..HEAD"), "HEAD")
        self.assertEqual(a.normalizar_rango("main..HEAD"), "main..HEAD")

    def test_mailmap_no_oculta_la_firma(self):
        (self.repo / ".mailmap").write_text(
            f"{a.DUENO[0]} <{a.DUENO[1]}> {AJENO[0]} <{AJENO[1]}>\n", encoding="utf-8"
        )
        git(self.repo, "add", ".mailmap")
        self.commit("Datos: publicar período", autor=AJENO)
        # `git log` ya unifica el nombre, pero el correo crudo sigue delatando al autor ajeno.
        self.assertIn("autor", self.tipos())


@unittest.skipUnless(shutil.which("git"), "requiere git")
class WorkflowsTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.raiz = Path(tmp.name)
        (self.raiz / ".github" / "workflows").mkdir(parents=True)

    def workflow(self, nombre: str, texto: str) -> None:
        (self.raiz / ".github" / "workflows" / nombre).write_text(texto, encoding="utf-8")

    def test_workflow_que_commitea_sin_identidad_es_hallazgo(self):
        self.workflow("x.yml", "run: |\n  git commit -m 'Publica'\n")
        self.assertEqual([h.tipo for h in a.hallazgos_workflows(self.raiz)], ["workflow"])

    def test_workflow_que_fija_al_dueno_queda_limpio(self):
        self.workflow(
            "x.yml",
            f"run: |\n  git config user.name \"{a.DUENO[0]}\"\n"
            f"  git config user.email \"{a.DUENO[1]}\"\n  git commit -m 'Publica'\n",
        )
        self.assertEqual(a.hallazgos_workflows(self.raiz), [])

    def test_workflow_con_autor_forzado_ajeno_es_hallazgo(self):
        self.workflow(
            "x.yml",
            f"run: |\n  git config user.email \"{a.DUENO[1]}\"\n"
            "  git commit --author='Bot <bot@example.com>' -m 'Publica'\n",
        )
        self.assertEqual([h.tipo for h in a.hallazgos_workflows(self.raiz)], ["workflow"])


if __name__ == "__main__":
    unittest.main()
