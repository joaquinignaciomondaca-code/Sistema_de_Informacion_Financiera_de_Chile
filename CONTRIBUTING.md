# Cómo contribuir a SIF Chile

Guía práctica para trabajar en este repositorio: entorno, verificación,
estilo de código y documentación, rendimiento web y autoría de commits.
La investigación que respalda estos criterios está en
`archive/notas/investigacion_herramientas_calidad_rendimiento_2026-12-30.md`;
lo aplicado el 2026-12-30, en `archive/notas/mejora_calidad_aplicada_2026-12-30.md`.

## Entorno

- Python **3.11** (el mismo de los workflows) y Node **22** para las
  auditorías JS de `scripts/`.
- Dependencias principales: `requirements.txt`. Para el servidor HTTP
  opcional y sus pruebas: `servidor/requirements-dev.txt` y el SDK
  editable (`pip install -e sdk/python`), igual que el job `servidor`
  de `.github/workflows/web_audit.yml`.
- Herramientas de calidad (opcionales en local, obligatorias en CI):
  `pip install ruff==0.17.8 radon==6.0.1 xenon==0.9.3 pydoclint==0.12.1 interrogate==1.7.0`
  o el hook versionado: `pip install pre-commit && pre-commit install`.

## Verificar antes de abrir un PR

El CI es la compuerta; estos comandos son los mismos, para enterarse antes:

```bash
# Lint (lo que toca el PR) y formato (sólo archivos nuevos)
ruff check <archivos>
ruff format --check <archivos-nuevos>
python -m pydoclint --style=google --arg-type-hints-in-docstring=False <archivos>

# Pruebas: el detalle canónico por job está en .github/workflows/web_audit.yml
python -m unittest -v            # suites por módulo listadas en web_audit.yml
python -m pytest servidor/tests sdk/python/tests -q
node scripts/bench_busqueda.js 300
```

Si un cambio toca datos publicados, el contrato o el sitio, pasan además
las compuertas de `web_audit.yml` (manifiesto↔API↔descargas, Parquet,
DOM) y el informe Lighthouse de `.github/workflows/lighthouse.yml`.

## Calidad de código (trinquete)

La adopción es por **trinquete** (*ratchet*): lo nuevo cumple todo desde
el día uno; lo que un PR toca cumple el lint; el resto se reporta sin
bloquear. Nadie está obligado a limpiar el repositorio entero en su PR,
pero nadie puede dejar deuda nueva. La configuración vive en
`pyproject.toml` y la aplica `.github/workflows/calidad_codigo.yml`:

| Qué corre en CI | Alcance | Bloquea |
|---|---|---|
| `ruff check` (E4/E7/E9, F, I, B, UP, C4, SIM, RUF; largo 120) | archivos cambiados | sí |
| `ruff format --check` | archivos **nuevos** | sí |
| `pydoclint` (Google, sin repetir tipos, resúmenes cortos exentos) | archivos cambiados | sí |
| `ruff check --select D,D417` + `pydoclint` estricto (sin eximir cortos) | archivos nuevos de código | sí |
| `xenon --max-absolute C --max-modules C --max-average B` | archivos nuevos de código | sí |
| Radon, Ruff completo, `interrogate` | todo el repo | no (reporte de línea base) |

Criterios de código nuevo:

- Funciones cortas (apunta a ≤40 líneas), una responsabilidad, nombres
  que digan el qué; booleanos como preguntas (`es_…`, `tiene_…`).
- **Guard clauses** y `return` temprano en vez de `if` anidados; tablas
  de despacho en vez de cadenas `if/elif` largas; constantes con nombre
  en vez de números mágicos.
- Complejidad ciclomática de cada bloque nuevo ≤ **C** (radon/xenon);
  si un bloque necesita más caminos, que sean varios bloques chicos.
- DRY con la **regla de tres**: la segunda copia se tolera; a la tercera,
  cuando ya se ve qué tienen en común, se extrae la función. No abstraer
  por anticipado (YAGNI): la generalidad especulativa también es deuda.
- Refactorizar = cambiar la estructura **sin** cambiar el comportamiento
  observable, con las pruebas en verde antes y después, en commits
  separados de cualquier cambio de comportamiento. Al tocar código,
  déjalo un poco mejor (regla Boy Scout) sin reescribirlo entero.
- Imports ordenados y sin uso: `ruff check --fix <archivo>` los resuelve;
  revísalo en el diff antes de commitear (sobre todo en `servidor/` y el SDK).
- Al limpiar un módulo de la línea base, retira su entrada de
  `per-file-ignores` en `pyproject.toml` en el mismo PR.

### Línea base medida (2026-12-30, herramientas pinneadas arriba)

| Medida | Valor | Cómo se lee |
|---|---|---|
| Ruff (config de `pyproject.toml`), todo el repo | 652 errores (382 auto-corregibles) | Deuda de lint legada; el CI sólo exige sobre lo tocado |
| Ruff en `servidor/` + `sdk/` | **0 errores** | Zona limpia: se mantiene en 0 en cada PR que los toque |
| Líneas >120 caracteres (E501, no seleccionado aún) | 748 | Se adoptará por módulo; 6.575 líneas superan 88 |
| Docstrings (reglas D, convención Google) | 1.991 observaciones | Casi todo es «falta docstring» (D100–D103/D107) |
| Cobertura de docstrings (`interrogate`) | 29,0 % | Meta: que ningún módulo nuevo parta bajo 100 % |
| pydoclint estricto en `scripts/` | DOC101+DOC103: 284 | Argumentos sin describir cuando el docstring es de una línea |
| Complejidad (radon, 2.642 bloques) | promedio 5,5 · C:193 D:58 E:33 F:34 | Los peores están listados en la nota de aplicación |
| Búsqueda web (`bench_busqueda.js`, 300 iter.) | p50 8,9 ms · p95 10,9 ms · primera fría 163,9 ms | El índice pesa 296.686 B (47.876 B gzip); no es un hotspot |

## Documentación

- **Un estilo de docstring: Google, en español**, como el resto del repo.
  Debe servir para *llamar* a la función sin leer su código: resumen en
  modo imperativo y autónomo, qué hace (no cómo), `Args:`, `Returns:` y
  `Raises:` cuando apliquen, efectos laterales y casos límite. Los tipos
  de los argumentos van en las anotaciones (PEP 484) y no se repiten en
  `Args:`; en `Returns:` sí se antepone el tipo (`int: descripción`)
  para que pydoclint verifique que coincide con la anotación.

  ```python
  def dividir_en_periodos(
      montos: list[Decimal], periodos: int
  ) -> dict[str, Decimal]:
      """Reparte montos entre periodos conservando el total.

      Args:
          montos: Importes a repartir, en el orden publicado.
          periodos: Cantidad de periodos; debe ser mayor que cero.

      Returns:
          Importe asignado a cada periodo, indexado por su etiqueta.

      Raises:
          ValueError: Si periodos es cero o negativo.
      """
  ```
- Los **comentarios explican el porqué** (supuestos, decisiones, límites),
  nunca repiten el qué: si el código ya lo dice, el comentario sobra.
- Documenta en el **mismo PR** que el cambio: README si cambia el uso,
  `docs/NAMING.md` si cambia un nombre publicado, la nota en
  `archive/notas/` si es una decisión o una medición. Los ejemplos
  `>>>` y los de `scripts/probar_ejemplos.py` se ejecutan: si un ejemplo
  no se corre en CI, mejor escríbelo como bloque de código normal.
- En JavaScript nuevo de `docs/js/`, JSDoc breve en las funciones que
  otros archivos llaman; el chequeo fino lo dan las auditorías existentes
  (`scripts/audit_*.js`), que deben seguir en verde.
- **Dónde va cada cosa (cuatro tipos, una página cada uno).** El README es
  la puerta: qué es el sistema y enlaces, no el manual. Tutoriales y
  cómo: `docs/guias/` y las secciones de uso del README. Referencia:
  `docs/api/` y el contrato generado (números y esquemas salen de los
  artefactos, no de la prosa). Explicación y decisiones: `archive/notas/`.
  Si un texto mezcla tipos, se parte y se enlaza: es más barato que
  mantenerlo mezclado. Diagnóstico y evidencia:
  `archive/notas/investigacion_peso_documental_2026-12-30.md`.
- **El archivo de notas es evidencia congelada.** No se reescriben notas
  viejas: si una cifra quedó superada, la corrección es una nota nueva y
  breve que cita a la anterior. Las cifras con fecha viven en los
  artefactos generados (contrato, métricas, particiones), no en notas ni
  en READMEs de área: una foto fechada en prosa miente en silencio a los
  tres meses. Nota nueva de una página: decisión (qué, porqué,
  alternativa) o medición (método, número, comando para repetirla).
- **Docstring proporcional a la superficie.** API pública: Google
  completo, como el ejemplo de arriba. Helper interno: una línea con el
  qué y el porqué no obvio basta; el gate ya salta los docstrings cortos.
  Lo que no suma es el scaffolding a medias (`Args:` vacío o que repite
  las anotaciones): o completo porque es API, o corto porque es interno.

## Rendimiento web

El sitio es estático (GitHub Pages) con consultas DuckDB-Wasm en el
navegador. Presupuestos en `lighthouserc.json` (3 corridas por URL,
mediana), aplicados por `.github/workflows/lighthouse.yml`:

| Métrica | Umbral | Nivel hoy |
|---|---|---|
| LCP (carga del contenido principal) | ≤ 2.500 ms | **error** (bloquea el PR) |
| CLS (saltos de layout) | ≤ 0,1 | **error** (bloquea el PR) |
| FCP / TBT (proxy de INP en laboratorio) | ≤ 1.800 ms / ≤ 400 ms | aviso |
| Categorías performance / accesibilidad / buenas prácticas / SEO | ≥ 0,85 / 0,90 / 0,90 / 0,95 | aviso |

Por qué sólo LCP y CLS bloquean hoy: son los umbrales oficiales y la
línea base 2026-10-21 ya pasaba con margen (LCP 1,0 s; CLS 0,03) antes de
la segunda ronda de carga diferida. TBT y puntaje pasarán a **error** con
los valores medidos de la primera corrida con aserciones (artefacto
`lighthouse-*` del workflow); no se fijan umbrales a ciegas.

Prácticas que mantienen esos números (detalle y cifras en
`archive/notas/rendimiento_carga_2026-10-21.md`):

- Todo `<script src>` con `defer`; las librerías pesadas (xlsx, ZIP) se
  cargan bajo demanda con `cargarLibreria()` en `docs/js/download_utils.js`.
- Nada de `loading="lazy"` en lo que se ve al abrir; `width`/`height` en
  imágenes; animar sólo `transform`/`opacity`.
- Al agrupar trabajo del hilo principal: partir tareas largas, diferir
  con `requestAnimationFrame`/`setTimeout(0)` y leer el DOM en lote
  (leer `scrollHeight` en cada mensaje ya costó un reflujo de 72 ms).
- **Resguardos que no se tocan sin prueba reproducible**: `no-store` y el
  sufijo anti-caché de los Parquet (lecturas HTTP Range), el arranque
  perezoso de DuckDB-Wasm, la cola serial por conexión y los topes de
  tamaño publicado (ver `archive/notas/checklist_rediseno_sif_2026-10-24.md`).
- Para medir en local: `python scripts/build_pages_site.py` y luego
  `npx --yes @lhci/cli@0.16.1 autorun` (usa el mismo `lighthouserc.json`).

## Autoría: una sola cuenta en «Contributors»

El panel **Contributors** de GitHub debe mostrar sólo la cuenta dueña
(`joaquinignaciomondaca-code`). Reglas para no romperlo:

- Comitea con la identidad del dueño (`user.name`/`user.email` de la
  cuenta; la configuración versionada está en `.mailmap`).
- **Sin `Co-authored-by:` de terceros** en los commits: GitHub suma a
  cada coautor como contribuyente. Si una herramienta lo agrega, quítalo
  del mensaje antes de push (`git log --format=%B -n1` para revisar).
- Los workflows que commitean (actualizaciones automáticas) deben fijar
  `user.name`/`user.email` del dueño en el propio workflow, nunca
  `--author` de otra identidad.
- `.mailmap` unifica los alias históricos (nombre con/sin tilde, la
  cuenta de respaldo y los bots de automatización) hacia la cuenta
  dueña; GitHub lo respeta en el gráfico y el panel. Está verificado:
  ver `archive/notas/contributors_solo_perfil_verificacion_2026-12-30.md`.
  No reescribir el historial para esto: cambiaría los SHA, rompería
  clones y PRs abiertos, y hoy no hace falta.

## Commits y PRs

- Mensajes en español, cortos, en imperativo, como el historial reciente
  («Contrato derivado: esquemas, catálogo y resultados publicados»).
- Un cambio de comportamiento por PR; la limpieza va en commit/PR
  separado para que la revisión distinga qué líneas cambian resultados.
- Si el cambio corrige una cifra publicada, incluye la prueba que la
  reproduce (el repo ya lo hace así: regresión sintética primero).
- Actualiza la documentación afectada en el mismo PR (sección
  «Documentación» arriba) y marca la tarea en la checklist vigente sólo
  con evidencia verificable.
