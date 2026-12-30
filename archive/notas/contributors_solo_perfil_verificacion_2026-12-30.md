# Contributors: verificación «sólo mi perfil» y guía adaptada — 2026-12-30

**Encargo:** aplicar/contemplar la guía recibida para dejar un solo perfil
en el panel **Contributors** de GitHub (reescribir el historial atribuyendo
autor y committer a la cuenta dueña, quitar coautorías, `force-with-lease`,
reconstruir PRs, verificar Pages).
**Conclusión anticipada:** en este repositorio el objetivo **ya está
cumplido sin reescribir nada más**. Esta nota deja la evidencia, la
decisión y el runbook resguardado por si alguna vez hiciera falta.

---

## 1. Evidencia (2026-12-30, vía API de GitHub)

| Verificación | Resultado |
|---|---|
| Rama predeterminada (`gh repo view`) | `main` |
| Panel Contributors (`GET /repos/.../contributors`) | **1 sola cuenta**: `joaquinignaciomondaca-code` (1.719 contribuciones) |
| Autores/committer crudos en `main` (1.719 commits vía API) | 1.696× dueño `234955610+joaquinignaciomondaca-code@users.noreply.github.com` (autor y committer); 20+2 commits con autor «Joaquín Mondaca (Parada)» `<joaquinignaciomondaca@gmail.com>` y committer `GitHub <noreply@github.com>`; 1 commit del dueño con committer GitHub |
| Identidades ajenas al dueño en la rama predeterminada | **Ninguna persona**: sólo variantes del propio dueño (gmail/sin tilde) y el committer de las fusiones web |
| `.mailmap` en `main` | Existe y mapea a la cuenta dueña: los alias gmail/sin tilde del dueño, `github-actions[bot]`, los bots/agentes de Arena y `GitHub <noreply@github.com>` |

Es decir: el historial ya fue purgado en una operación anterior (así lo
declara el cuerpo del PR #136: «El historial ya está purgado») y
`.mailmap` cubre el resto. La advertencia genérica de la guía («`.mailmap`
puede no bastar») no se cumple acá: la API de contributors —la misma
fuente del panel— devuelve una sola cuenta.

## 2. La compuerta que falta fusionar (PR #136, abierto)

El PR **#136 «Compuerta de autoría: una sola cuenta en el panel
Contributors»** (`arena/5e53d4bb-…` → `main`) existe para que nada futuro
devuelva cuentas al panel. Al 2026-12-30 trae:

- `scripts/auditar_autoria.py` + pruebas (`scripts/test_auditar_autoria.py`,
  10 pruebas): falla si el **autor** de un commit no es la cuenta dueña,
  si hay `Co-authored-by:` ajeno, o si un workflow que hace `git commit`
  no fija la identidad del dueño (el committer ajeno sólo se informa:
  GitHub lo reescribe en fusiones web y no alimenta el panel).
- `.github/workflows/autoria_contribuyentes.yml` (job `autoria`),
  `.githooks/commit-msg` versionado, `docs/AUTORIA.md` y config de
  Dependabot para no sumar `dependabot[bot]`.

Estado al consultar: **todos los checks en verde** (`audit`, `pruebas`,
`servidor`, `lighthouse`, `api_anything`, `automatizacion`, `autoria`,
`r_ejemplos`, Vercel). `mergeable: UNKNOWN` al momento de la consulta:
puede necesitar actualización de rama antes de fusionar. Es el único PR
abierto del repositorio.

**Decisión registrada:** no reescribir el historial otra vez. Hacerlo
cambiaría todos los SHA, obligaría a reconstruir el PR #136 (y cualquier
otro abierto) y a resincronizar clones, sin mejorar un panel que ya
muestra una sola cuenta. La acción pendiente es humana y explícita:
**fusionar el PR #136** cuando se decida, y luego repetir la verificación
de la §1 (panel, Insights → Contributors y respuesta de Pages; GitHub
puede tardar en refrescar estadísticas tras cambios de historial).

En esta rama de trabajo la identidad local ya es la del dueño
(`joaquinignaciomondaca-code <234955610+…@users.noreply.github.com>`),
cubierta además por `.mailmap`; la regla para quien revise el PR es la
misma de siempre: sin `Co-authored-by:` de terceros (ver CONTRIBUTING.md,
sección «Autoría»).

## 3. Runbook resguardado (sólo si alguna vez hiciera falta reescribir)

Adaptación de la guía recibida a este repo. Ejecutar en una ventana
dedicada, con el repositorio en reposo, nunca como parte de otro cambio:

1. **Confirmar permiso y estado.** Ser propietario (o tenerlo por
   escrito). Anotar rama predeterminada (`main`), PRs abiertos (hoy sólo
   el #136), tags y qué automatizaciones escriben sobre `main`
   (publicadores con horario, Pages). Avisar a quien tenga clones.
2. **Copia de seguridad de referencias.** Clonar en carpeta independiente
   y guardar el SHA y el árbol de cada referencia actual
   (`main`, ramas de PR, tags) fuera del repo de trabajo.
3. **Identificar qué muestra GitHub.** Listar autores, committers y
   trailers `Co-authored-by:` de la rama predeterminada (API o
   `git log --format=…` con historial completo). Cambiar sólo la
   visibilidad o el `.mailmap` no equivale a reescribir.
4. **Reescribir conservando los árboles.** Con `git filter-repo` (o
   equivalente), atribuir autor y committer a la cuenta dueña y retirar
   los trailers ajenos, **sin tocar ningún árbol**. Verificación
   obligatoria: `git diff <sha-viejo> <sha-nuevo> --stat` vacío respecto
   de cada commit — si un árbol difiere, parar: el objetivo era sólo
   atribución.
5. **Re-auditar antes de publicar.** Sobre la historia nueva: cero
   identidades ajenas en autor/committer/trailers, y la compuerta del
   PR #136 en verde si ya está fusionada.
6. **Publicar con `force-with-lease` explícito**
   (`--force-with-lease=<ref>:<sha-remoto-esperado>`), nunca `force`
   seco. Esperar a que terminen las automatizaciones y a que Pages
   publique; comprobar que el sitio responde.
7. **Reconstruir los PRs abiertos** sobre la nueva historia conservando
   sus cambios; verificar que sigan abiertos, a la base correcta y sin
   perder commits. (Reescribir invalida la base de todo PR abierto.)
8. **Refrescar el panel sólo si hace falta.** Primero esperar (GitHub
   advierte que el gráfico puede tardar hasta 24 horas). Renombrar la
   rama predeterminada es el último recurso —en este repo hay workflows
   programados que commitean sobre `main`—, preferir siempre el cambio
   desde Settings y vigilar las automatizaciones en la ventana.
9. **Verificación final.** Panel del repo e Insights → Contributors con
   una sola cuenta; `main` como predeterminada en Settings; PRs y
   checks en verde; Pages respondiendo; automatizaciones al día.
   No borrar ramas de respaldo ni tags sin comprobar que su contenido
   está preservado en la historia nueva.

**Límites que conviene tener presentes:** reescribir cambia los SHA y
rompe clones/ramas derivados; no borra la existencia pública de otras
cuentas fuera de este repo, sólo cómo se atribuye este historial; y las
contribuciones futuras de terceros volverán a aparecer normalmente (para
eso está la compuerta del PR #136, no la reescritura).
