# Autoría de los commits: una sola cuenta en «Contributors»

El historial de `main` está purgado: un solo commit, firmado por la cuenta dueña
(`joaquinignaciomondaca-code <234955610+joaquinignaciomondaca-code@users.noreply.github.com>`).
Esta nota fija cómo evitar que un PR futuro vuelva a abrir el panel de contribuyentes.

## 1. Qué cuenta GitHub (y qué no)

| Mecanismo | ¿Suma al panel «Contributors»? | Comentario |
| :--- | :--- | :--- |
| Autor (`Author`) de un commit en la rama predeterminada | **Sí** | Es la fuente del panel y del gráfico. |
| `Co-authored-by:` en el mensaje | **Sí** | GitHub lo agrega como coautor del commit. |
| Committer | No | GitHub lo reescribe en las fusiones hechas desde la web (`GitHub <noreply@github.com>`). |
| `.mailmap` | No | Sólo unifica nombres en `git log`; el panel no lo lee. |
| Autor de un PR sin commits propios | No | Cuenta el commit, no el PR. |

Conclusión: lo que hay que cuidar es **quién firma los commits** que llegan a `main`.

## 2. Compuerta en CI (bloqueante)

`.github/workflows/autoria_contribuyentes.yml` corre en cada `pull_request` y en cada
push a `main`, y ejecuta `scripts/auditar_autoria.py` sobre el rango del PR. Falla si:

* el autor de un commit no es la cuenta dueña;
* el mensaje trae `Co-authored-by:` de alguien más;
* con `--workflows`, un workflow que hace `git commit` no fija esa identidad o pasa
  `--author` con otro correo (así volvería `github-actions[bot]`).

El committer ajeno aparece como aviso y no bloquea. La compuerta tiene autoprueba
(`scripts/test_auditar_autoria.py`) que se ejecuta en el mismo workflow.

Ejecución local, con el mismo criterio:

```bash
python3 scripts/auditar_autoria.py                       # origin/main..HEAD
python3 scripts/auditar_autoria.py --todos --workflows    # todo el historial + workflows
```

## 3. Hook local (evita el commit antes de que exista)

```bash
git config user.name  "joaquinignaciomondaca-code"
git config user.email "234955610+joaquinignaciomondaca-code@users.noreply.github.com"
git config core.hooksPath .githooks        # instala el hook versionado
```

`.githooks/commit-msg` **aborta** el commit si el autor no es el dueño, **quita** los
trailers `Co-authored-by:` ajenos y avisa si el committer no coincide. No se activa
solo: `core.hooksPath` es configuración de cada clon.

## 4. Reparar un PR que falla la compuerta

```bash
git config user.name  "joaquinignaciomondaca-code"
git config user.email "234955610+joaquinignaciomondaca-code@users.noreply.github.com"

git commit --amend --reset-author --no-edit                    # sólo el último commit
git rebase --exec 'git commit --amend --reset-author --no-edit' origin/main   # todo el PR
grep -ni 'co-authored-by' $(git rev-list --format=%B origin/main..HEAD -- | grep . )  # trailers
```

Después hay que reescribir la rama remota con `git push --force-with-lease`, nunca con
`--force` a ciegas, y volver a esperar los checks. Si el PR ya estaba abierto, GitHub
conserva la conversación; sólo cambian los SHA.

## 5. Bots: qué hacer con sus PRs

* **GitHub Actions.** Todos los workflows que publican datos ya fijan `git config
  user.email` al del dueño, así que sus commits no suman identidades. La compuerta
  `--workflows` impide que uno nuevo lo olvide.
* **Dependabot.** Sus commits se firman como `dependabot[bot]`, así que al fusionar
  cualquiera de sus PRs esa cuenta volvería al panel. Por eso `.github/dependabot.yml`
  queda con `open-pull-requests-limit: 0`: **deja de abrir PRs**, pero se conserva el
  archivo (ecosistema, horario, agrupación) para reactivarlo si algún día se acepta la
  identidad del bot.
* **Cómo se mantienen las actions entonces.** Revisión manual, una vez por trimestre:

  ```bash
  grep -rho "uses: [^ ]*@" .github/workflows | sed 's/uses: //' | sort | uniq -c
  ```

  Se compara con la última versión publicada de cada action (la pestaña *Releases* del
  repositorio de la action), se sube la etiqueta en los workflows y se commitea como
  dueño; la compuerta `--workflows` verifica esa firma. Son seis actions, casi todas
  oficiales de GitHub, y los publicadores corren una vez al mes: el trabajo es pequeño
  y espaciado.
* **Alertas de seguridad: sí; actualizaciones automáticas por seguridad: no.**
  Conviene distinguir las dos cosas de GitHub, porque sólo la primera es gratis para el
  panel:
  * *Dependabot alerts* — avisan de una vulnerabilidad y **no** crean commits ni PRs.
    Se dejan activas en Settings → Code security.
  * *Dependabot security updates* — abren un PR de arreglo cuando hay aviso. **No** las
    frena `open-pull-requests-limit` (GitHub les da un límite propio de 10 y no se
    configura ahí), así que si están activadas el bot igual puede firmar PRs. Para no
    tener ninguno, desactívalas también (Settings → Code security → *Dependabot security
    updates*) y aplica esos parches a mano cuando llegue el aviso.
  * Los PRs de versión, en cambio, quedan desactivados con la configuración actual:
    `open-pull-requests-limit: 0` desactiva las *actualizaciones de versión* del
    ecosistema y conserva el resto del archivo.
  * Si aun así aparece un PR de Dependabot (configuración anterior, o seguridad), se
    cierra sin fusionar y el cambio se aplica en un commit del dueño.
* **Fusión de PRs.** `gh pr merge --merge` o desde la web producen un commit cuyo autor
  es la cuenta que fusiona (la dueña, si se usa su sesión). Evitar fusionar con una
  cuenta ajena o con `--rebase` sobre commits de otros: el autor original se conserva.

## 6. Límites

* El panel y el gráfico pueden tardar hasta 24 horas en reflejar cambios de historial;
  GitHub lo indica en su documentación.
* La compuerta revisa commits, no la caché del panel: si el historial está limpio y el
  panel sigue mostrando cuentas viejas, es espera, no un commit nuevo.
* Ramas locales de otros clones basadas en la historia anterior necesitan
  `git fetch && git reset --hard origin/main` tras una reescritura.

## Referencia

[GitHub Docs: Viewing a project's contributors](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/viewing-a-projects-contributors) ·
[GitHub Docs: Why are my contributions not showing up](https://docs.github.com/en/account-and-profile/setting-up-and-managing-your-github-profile/managing-contribution-settings-on-your-profile/why-are-my-contributions-not-showing-up-on-my-profile) ·
`git help mailmap`
