# Calidad aplicada: compuertas, línea base y primeras correcciones — 2026-12-30

**Encargo:** aplicar al proyecto lo investigado en
`archive/notas/investigacion_herramientas_calidad_rendimiento_2026-12-30.md`
(código limpio, optimización de funciones, documentación, rendimiento web).
**Alcance de este cambio:** herramientas, compuertas CI, documentación de
contribución y la corrección completa de `servidor/` + `sdk/`. Sin tocar
datos, publicadores ni el sitio publicado.
**Método de adopción:** trinquete (*ratchet*) — lo nuevo cumple todo, lo
tocado cumple el lint, la deuda legada se reporta sin bloquear.

---

## 1. Qué se creó o cambió

| Archivo | Cambio |
|---|---|
| `pyproject.toml` | Config Ruff única: Python 3.11, largo 120, reglas E4/E7/E9/F/I/B/UP/C4/SIM/RUF; excepciones declaradas a la vista (B905, RUF001–003 por el español; E402 sólo en los lanzadores legados `fi/scripts`, `pensiones/scripts` y `pensiones/tests/test_carteras.py`) |
| `.github/workflows/calidad_codigo.yml` | Compuerta nueva (PR/push a `main`): calcula archivos cambiados/nuevos contra la base y aplica la matriz de la §3. Herramientas pinneadas a las versiones medidas |
| `.pre-commit-config.yaml` | Hook opt-in `ruff-check --fix` (v0.17.8). Sin hook de formato a propósito: ver §4 |
| `lighthouserc.json` | 3 corridas por URL (mediana) y bloque `assert`: **LCP ≤2.500 ms y CLS ≤0,1 en nivel error**; FCP/TBT y categorías en aviso (detalle en CONTRIBUTING) |
| `.github/workflows/lighthouse.yml` | Deja de forzar `--collect.numberOfRuns=1`: manda `lighthouserc.json` |
| `CONTRIBUTING.md` | Guía única: entorno, verificación, trinquete con línea base, docstrings Google en español, rendimiento web con presupuestos, autoría Contributors |
| `servidor/` + `sdk/` (10 archivos) | 22 observaciones Ruff → **0**: 17 auto-corregidas (imports, `noqa` inútiles, tipos) y 5 manuales (§2) |

## 2. Correcciones manuales en `servidor/` y `sdk/`

Con pruebas que las cubren (143 pruebas, ver §5). Sin cambios de comportamiento:

- `sdk/python/sif_chile/cliente.py`: la expresión suelta `self.catalogo`
  que forzaba la carga perezosa pasó a asignación descartada explícita
  (`_ = self.catalogo`, B018); los dos `try/except/pass` de INSTALL/LOAD
  de httpfs pasaron a `contextlib.suppress(Exception)` (SIM105), conservando
  el comentario del porqué (ya instalada o sin red: no es fatal).
- `servidor/guardia.py`: el `if` anidado de `SHOW_REF` se colapsó en la
  condición del `elif` (SIM102; es el arreglo que el propio Ruff propone,
  aplicado a mano tras verificar que no hay otro `elif` detrás y que el
  bucle de revisión de valores posterior se conserva).
- `sdk/python/tests/test_mcp_http.py`: `async with` anidados combinados
  en uno solo (SIM117), mismo orden de entrada/salida de contextos.

El diff de estas correcciones es chico a propósito (14 inserciones /
18 eliminaciones en la auto-corrección, más los 5 arreglos): nada de
re-formatear archivos enteros en este PR.

## 3. Matriz de compuertas y línea base (2026-12-30)

Versiones medidas: ruff 0.17.8, radon 6.0.1, xenon 0.9.3, pydoclint
0.12.1, interrogate 1.7.0.

| Compuerta | Alcance | Nivel |
|---|---|---|
| `ruff check` | archivos cambiados | bloqueante |
| `ruff format --check` | archivos nuevos | bloqueante |
| `pydoclint` Google (cortos exentos) | archivos cambiados | bloqueante |
| `ruff --select D,D417` + `pydoclint` estricto (cortos **no** exentos) | archivos nuevos de código | bloqueante |
| `xenon` (absoluto C, módulo C, promedio B) | archivos nuevos de código | bloqueante |
| Radon / Ruff completo / `interrogate` | todo | reporte, no bloquea |

Notas de calibración salidas de medir, no de suponer:

- **D417 no exige `Args:` por sí solo**: sólo revisa los argumentos si la
  sección existe (verificado con un ejemplo). Por eso la exigencia de
  documentar argumentos va en pydoclint estricto sobre archivos nuevos.
- **El modo estricto también exige el tipo en `Returns:`** (DOC203):
  `int: descripción`, no sólo la descripción. Verificado con un ejemplo
  bueno (5 de 5 compuertas de archivo nuevo en verde) y uno malo
  (docstring de una línea: DOC101/DOC103/DOC201, exit 1). La regla quedó
  escrita en CONTRIBUTING.md.
- **pydoclint permisivo ya pasa en todo lo medido** (`scripts/`,
  `servidor/`, `sdk/`): los docstrings existentes sí están sincronizados
  con las firmas; el problema es cobertura (29,0 % `interrogate`), no
  exactitud. Con el modo estricto, `scripts/` acumula DOC101+DOC103 = 284
  (argumentos sin describir en docstrings de una línea): por eso lo
  estricto rige sólo para archivos nuevos.
- **xenon sí muerde**: sobre `servidor/guardia.py` falla con
  `block "servidor/guardia.py:167 _revisar" has a rank of D` (exit 1).
  En archivos legados es reporte; en nuevos, compuerta.

Línea base del repositorio (resumen; detalle en CONTRIBUTING):

- Ruff con la config nueva: **652 errores** en todo el repo (382
  auto-corregibles); **0 en `servidor/` + `sdk/`**.
- Radon: 2.642 bloques, promedio 5,5; rangos A:1.983 B:341 C:193 D:58
  E:33 F:34. Peores bloques: `scripts/build_metricas_publicadas.py:352
  construir` (151), `scripts/test_contrato.py:121 ejecutar` (147),
  `scripts/audit_movil.py:147 comprobar` (123),
  `scripts/ficha_renderer.py:88 construir_ficha` (119),
  `scripts/auditar_contrato.py:65 main` (115). Cada uno es candidato a
  refactor propio con sus pruebas primero, en PR separado.
- Docstrings: 1.991 observaciones D (convención Google), cobertura 29,0 %.
- Búsqueda (`scripts/bench_busqueda.js`, 300 iteraciones, Node VM sin
  DOM): primera fría 163,9 ms; caliente p50 8,9 ms / p95 10,9 ms; índice
  296.686 B (47.876 B gzip). No hay hotspot ahí; no se tocó.

## 4. Decisiones deliberadas (qué NO se hizo y por qué)

- **Sin pasada masiva de formato.** `ruff format --check` marcaría 16 de
  19 archivos de `servidor/`+`sdk/` (diferencias de 52 a 173 líneas por
  archivo). Formatear todo ahora mezclaría ruido con correcciones; el
  formato se exige en archivos nuevos y se adoptará por módulo.
- **Sin limpieza masiva de docstrings.** Son 1.991 observaciones: se
  documenta por módulo al tocarlo (primero `servidor/app.py`: 25 % de
  cobertura, 40 objetos), con `pydoclint` estricto impidiendo regresar.
- **Sin refactorizar los monstruos de complejidad en este PR.** Los
  bloques F listados arriba tienen pruebas, pero partirlos merece PR
  propio por función, refactor separado del cambio de comportamiento.
- **Sin ESLint todavía.** Las auditorías JS propias
  (`scripts/audit_*.js`, en `web_audit.yml`) ya cubren DOM/XSS/SQL-guard;
  ESLint exige una pasada de línea base (globales entre archivos, 51
  scripts) que no se mezcla con esta entrega. Queda como siguiente paso.
- **Lighthouse: sólo LCP/CLS en error.** Son los umbrales oficiales y la
  línea base 2026-10-21 (LCP 1,0 s; CLS 0,03, antes de la carga diferida)
  ya pasa con margen. TBT y puntaje subirán a error tras la primera
  corrida con 3 pasadas, usando los valores de su artefacto en vez de
  números adivinados.

## 5. Verificaciones ejecutadas

- `ruff check servidor sdk` con la config de `pyproject.toml`: **0 errores**.
- `python -m compileall` sobre `servidor/` y `sdk/python/sif_chile`: OK.
- `pydoclint --style=google` sobre `servidor/` + `sdk/` y sobre
  `scripts/`: sin violaciones (modo con resúmenes cortos exentos).
- `pytest servidor/tests sdk/python/tests -q` en venv aislado con
  `servidor/requirements-dev.txt` + SDK editable: **143 passed, 2 skipped**
  (5 s). Único aviso: deprecación de telemetría de FastAPI, ajena al cambio.
- `node scripts/bench_busqueda.js 300`: cifras de la §3.
- Comandos de la compuerta probados a mano: `xenon` exit 1 en rango D
  (§3), tags de `ruff-pre-commit` (existe `v0.17.8`),
  `ruff --select D` con convención Google desde `pyproject.toml`.

**No verificado localmente:** la suite completa de `web_audit.yml` (queda
a CI en el PR) y Lighthouse en vivo (este entorno no tiene Chrome; los
artefactos de Actions tampoco se pueden descargar desde aquí). La primera
corrida del workflow con aserciones es la que fija los umbrales siguientes.

## 6. Siguientes pasos (orden sugerido)

1. Tras la primera corrida Lighthouse con aserciones: pasar TBT y
   `categories:performance` a error con valores medidos ± margen.
2. Docstrings de `servidor/app.py` y `servidor/guardia.py` (suben la
   cobertura del servidor del 25 % y sirven de plantilla vía OpenAPI).
3. ESLint (flat config) con línea base sobre `docs/js/` excluyendo
   `vendor/` y minificados; compuerta sobre archivos cambiados.
4. Refactor de los bloques F de la §3, uno por PR, pruebas primero.
5. Pasada de formato por módulo (empezando por `scripts/lib/`) y recién
   ahí sumar el hook `ruff-format` a `.pre-commit-config.yaml`.
6. Perfilado (`cProfile` → línea/Scalene) del próximo publicador que se
   optimice, con benchmark en el repo como regresión, como ya hace
   `bench_busqueda.js`.
