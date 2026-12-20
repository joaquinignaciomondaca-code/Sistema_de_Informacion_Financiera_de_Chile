# Revisión externa del 2026-12-20: qué se corrigió y qué queda abierto

**Qué:** revisión externa del repositorio completo (2.048 archivos, 22 workflows, ~783 pruebas)
y del sitio publicado, con seis hallazgos; esta nota registra la disposición de cada uno.
**Fecha:** 2026-12-20.

La revisión no ejecutó pruebas ni abrió el sitio en un navegador real: se basó en el código,
los workflows, la documentación y el HTML obtenido. Lo que sigue distingue lo corregido en
esta entrega de lo que queda abierto.

## 1. Privacidad: seudónimos reversibles (lo más urgente) — corregido, con la historia en curso

**Hallazgo.** `fi.cartera_nacional` publica `EMI-` = SHA-256 del cuerpo del RUT sin sal
(`SIF_PRIV_SALT` no aparecía en ningún workflow), y `seguros` publica `BIEN-` con el mismo
problema: un atacante puede calcular una tabla de hashes sobre ~10⁸ cuerpos de RUT y revertir
los seudónimos. Además existía una propuesta no ejecutada de publicar 31.215 RUT de personas
naturales, con vigencia legal de la Ley 21.719 desde el 2026-12-01.

**Corregido en esta entrega:**

- `fi_carteras.yml` y `seguros_carteras.yml` leen `SIF_PRIV_SALT` desde los secrets del repo y
  **fallan antes de publicar si la sal falta** (compuerta dura): ningún seudónimo nuevo se
  publica sin sal.
- El extractor FI aprende `--releer`: relee desde la fuente los trimestres cuyos seudónimos se
  calcularon sin sal y los marca como `seudonimos_con_sal`, de modo que la rotación es resumible
  entre corridas. En seguros ya existía `--forzar` con rango `--desde/--hasta`.
- `SIF_PUBLICAR_RUT_EMISOR=publicar` exige además `SIF_RUT_LEGAL_REVISION=aprobada`
  (`pipelines/auto/privacidad.py`): sin revisión jurídica registrada, el modo lanza error.
  La nota `decision_publicacion_rut_2026-10-22.md` quedó sellada con la misma advertencia.
- `PRIVACIDAD.md` (v1.1) y `docs/privacidad.html` documentan la sal, la rotación pendiente y
  la compuerta legal.

**Pendiente (requiere el secreto `SIF_PRIV_SALT` en Settings → Actions):** ejecutar la
rotación de la historia — `workflow_dispatch` de `fi_carteras.yml` con `releer=true` (por
tramos, hasta agotar los trimestres sin marca) y de `seguros_carteras.yml` con
`forzar=true` desde `2016-11` (por tramos anuales). Hasta entonces, los seudónimos antiguos
siguen siendo reproducibles: queda declarado en `PRIVACIDAD.md`.

## 2. Motor SQL no inicia en el navegador — diagnóstico mejorado, matriz de navegadores abierta

**Hallazgo.** El HTML estático del aviso decía «Motivo no informado». Ese texto es el
renglón inicial del `div`, que en un navegador real se rellena con el intento fallido;
probablemente fue un artefacto de obtener la página sin ejecutar JavaScript, pero el mensaje
por sí solo no ayudaba.

**Corregido:** el texto inicial ahora explica qué hacer (esperar el intento y usar «Copiar
diagnóstico»), y `ux_shell.js` detecta el caso en que `duckdb_client.js` ni siquiera carga
(bloqueo, 404, extensión) y lo dice en el aviso en vez de dejar el texto inicial.

**Abierto:** probar el sitio en Chrome, Firefox, Safari y un móvil (no es posible desde el
entorno de esta revisión; el motor usa una copia local del wasm con respaldo por CDN).

## 3. Exceso de documentación y tono de venta — recortado en lo esencial

- El párrafo de definiciones del README quedó reducido a la mitad, con enlace a
  `docs/api/README.md` y `docs/NAMING.md`.
- Se quitó del encabezado el enlace al «plan gratuito de visibilidad orgánica».
- `readme_como_pieza_de_venta` y `auditoria_visibilidad_ia` pasaron a
  `archive/notas/internas/` (fuera del índice de notas); las evaluaciones de herramientas
  se quedaron en `archive/notas/` por estar referidas por otras notas.
- «Nunca un número inventado» se reemplazó por una frase sin absoluto.

## 4. Inconsistencias — corregidas y ampliadas

- README: 21 → **22 workflows** (y los cuatro sin `schedule`), calendario con los `cron`
  reales —los nueve flujos de extracción corren **un día fijo al mes**, escalonado, no «cada
  3 días»—, cobertura 2001-01 → **2026-11**, tabla sectorial y ejemplo SQL recalculados desde
  los Parquet publicados (2026-11), sección de pactos y estado FI al día.
- Los comentarios de cron en los nueve workflows decían «Los días 1,4,7,…,28» sobre un cron
  de un solo día; se corrigió la frase (el diseño de un día por flujo es el del 2026-11-05,
  ver `revision_compuerta_y_crons_2026-11-05.md`).

## 5. Repositorio pesado y sin historial — abierto (recomendación)

Mover los Parquet publicados (~488 MB) a Releases de GitHub o Git LFS, dejando en Git sólo
código y metadatos. No se tocó en esta entrega: cambia la forma en que se publican los datos
y exige una migración propia.

## 6. Dependencia de una sola persona — abierto (sin acción de código)

Los flujos de pensiones siguen dependiendo de runner privado y gates manuales; un segundo
mantenedor es una decisión de organización, no del repositorio.

## Atribución

Los commits de esta entrega llevan al autor y committer del dueño del repositorio, sin
trailers de coautoría; `.mailmap` unifica las identidades históricas. El panel
**Contributors** debe seguir mostrando una sola cuenta.
