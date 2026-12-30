# Investigación: detección y corrección de bugs — herramientas, conocimientos y habilidades

**Fecha:** 2026-12-30
**Encargo:** siguiente fase tras la mejora de calidad aplicada. Primero investigar cómo se detectan y corrigen bugs: herramientas, conocimientos, habilidades (*skills*) y más, antes de implementar.
**Estado:** investigación documental + medición del repositorio. **No se modificó código ni configuración** (sólo se ejecutaron las herramientas de medición en un entorno aislado).
**Método:** fuentes técnicas de 2026 numeradas al final, contrastadas con el estado real de SIF: 29 scripts `audit_*` y 27 `test_*` en `scripts/`, suites por módulo en `web_audit.yml`, cadena de contrato, `servidor/` y `sdk/`.

---

## 0. Resumen ejecutivo

Un bug se combate en cinco momentos distintos; cada herramienta sirve en uno y no en los demás:

| Momento | Pregunta | Técnica central | Herramientas |
|---|---|---|---|
| **Prevenir** | ¿Cómo evitar que nazca? | Tipos, lint de bugs, revisión, invariantes | Ruff B/BLE/TRY, mypy/Pyright, docstrings-contrato |
| **Detectar** | ¿Cómo enterarse sin que nadie lo note? | Tests, cobertura, mutación, propiedades, SAST, contrato de datos | pytest/unittest, coverage, mutmut, Hypothesis, CodeQL/Semgrep, Pandera |
| **Localizar** | ¿Dónde diverge lo esperado de lo real? | Reproducción mínima, bisección, hipótesis falsable | `git bisect`, delta debugging, pdb/debugpy, logs en la frontera |
| **Corregir** | ¿Cuál es la causa raíz, no el síntoma? | Fix mínimo + prueba de regresión en el mismo commit | TDD rojo-verde, excepción específica, fail-fast |
| **Verificar** | ¿Quedó cerrado y no vuelve? | Reproducir antes/después con el mismo caso, suite completa | La regresión nueva + CI (auditorías/contrato) |

**Hallazgo principal sobre SIF:** la detección ya es fuerte *a nivel sistema* —contrato derivado con cadena anti-carreras, reconciliación fuente→fila, frescura diaria que abre issue, auditorías XSS/SQL-guard/secretos, hashes en manifiestos— pero es débil *a nivel código*: no hay SAST (CodeQL/Semgrep/Bandit), ni cobertura medida en CI, ni pruebas de propiedades, ni mutación, ni fuzzing; y hay sospechosos concretos sin revisar (8 cierres con *late binding* B023, 90 `except` amplios BLE001, 1 `except:` desnudo, y el rango `pandas>=2.2,<4` conviviendo con *pins* 2.2.3 en workflows: pandas 3.0 vuelve la asignación encadenada un *no-op* silencioso).

---

## 1. Taxonomía: qué bugs tiene este repo (y cuáles no)

| Clase | Ejemplo típico en SIF | Señal que la delata | Ya cubierto hoy |
|---|---|---|---|
| Lógica / algoritmo | partición por período equivocada, redondeo de montos | prueba con el caso borde | parcial (suites por publicador) |
| **Datos silenciosos** (la más peligrosa) | el ETL «termina bien» pero publica filas duplicadas, columnas corridas o un subconjunto | cuadratura fuente→fila, volumen vs historia | fuerte (contrato, `auditar_fuente_a_fila.py`, frescura) |
| Parsers de entrada | CSV latin-1 de Windows, XML EEFF con contextos, ZIP anidados, PDF | excepción o, peor, parseo «exitoso» torcido | parcial (tests con fuentes sintéticas) |
| Concurrencia | dos publicadores escriben el contrato a la vez | intermitente, depende del orden | sí (`cadena_contrato.py` + pruebas de condición de carrera) |
| Excepciones tragadas | `except Exception: pass` que esconde un error de datos | silencio; el log no dice nada | **no** (90 BLE001, 114 `except Exception`) |
| Cierres tardíos / trampas del lenguaje | B023: lambda en bucle que ve la **última** variable | resultado raro sólo con >1 elemento | **no** (8 ubicaciones, §7) |
| Seguridad | SQL construido con texto, `innerHTML` con datos, secretos | SAST + auditorías propias | sí, a nivel auditoría (falta SAST continuo) |
| Web / DOM | reflujos, `scrollHeight` en cada mensaje, async sin await | Lighthouse + auditorías DOM | sí |
| Entorno / versiones | `requirements.txt` permite pandas 3.x pero CI pinnea 2.2.3 | «en mi máquina anda» | parcial (pins en workflows; rango laxo en requirements) |
| Intermitentes (*flaky*) | red de la fuente, orden de diccionarios, zona horaria | pasa solo, falla en CI | parcial (sin red en `web_audit` por diseño) |

La regla de oro de la clase «datos silenciosos»: **un pipeline verde no significa datos buenos**; sin una cuadratura independiente, el error se publica con confianza.

---

## 2. Metodología de corrección (el conocimiento central)

Consenso en las fuentes, en seis pasos [6](https://computersciencehomeworkhelp.com/resources/debugging-guide/) [7](https://maxtdesign.com/learn/developer-tools/systematic-debugging-method) [8](https://schemer.in/nex/docs/beyond-code/part_VII_30.html) [9](https://skillthis.ai/s/7870AAypvZ) [10](https://lobehub.com/skills/third774-dotfiles-systematic-debugging):

1. **Definir antes de tocar nada:** esperado (preciso), observado (texto exacto del error o el valor exacto equivocado), alcance (¿un usuario, un sector, un período?), evidencia disponible (logs, diff reciente, entradas).
2. **Reproducir de forma determinista y mínima.** Si no se puede gatillar a voluntad, ése es el problema a resolver primero, no el arreglo. Reducir la entrada a la mitad hasta que reducir más haga desaparecer el fallo es *delta debugging* (Zeller); en commits se llama `git bisect`. Registrar versión de Python/librerías y, si hay azar, la **semilla** (`random.seed`, `PYTHONHASHSEED`).
3. **Localizar la frontera de divergencia**, no dondeduele: el traceback suele estar *aguas abajo* de la causa. Con contratos explícitos la frontera se anuncia sola: precondición violada → culpa del llamador; postcondición → culpa de la rutina; invariante → quien dejó el objeto inconsistente [8](https://schemer.in/nex/docs/beyond-code/part_VII_30.html). En SIF: comparar entrada/salida en cada frontera (fuente cruda → tabla intermedia → Parquet → contrato → web).
4. **Hipótesis falsable + predicción escrita antes de probar:** «creo que X porque Y; si es X, veré A; si no, veré B». Primero la hipótesis **más barata de probar**, no la más probable: un chequeo de 30 segundos colapsa el espacio mejor que razonar una hora [7](https://maxtdesign.com/learn/developer-tools/systematic-debugging-method).
5. **Una variable por vez.** Dos arreglos a la vez que «resuelven» el síntoma dejan sin saber cuál funcionó — o si era casualidad. Nada de reintentos arbitrarios, `sleep` mágico ni `try/except` en blanco para tapar el síntoma [9](https://skillthis.ai/s/7870AAypvZ).
6. **Fix mínimo + regresión en el mismo commit.** El cambio más chico que ataca la causa confirmada (sin refactorizar el vecindario: va en commit aparte), y una prueba que **falla sin el fix y pasa con él**. Sin esa prueba, el bug vuelve a los seis meses escrito por otra persona [8](https://schemer.in/nex/docs/beyond-code/part_VII_30.html) [6](https://computersciencehomeworkhelp.com/resources/debugging-guide/).

Corolarios prácticos:

- **Intermitentes:** capturar entradas/estado/semilla del caso que falló; simplificar el contexto (quitar concurrencia, reemplazar estado acumulado por estado mínimo construido) hasta que el factor que importa se revele [8](https://schemer.in/nex/docs/beyond-code/part_VII_30.html).
- **Tres arreglos fallidos seguidos = parar** y cuestionar la arquitectura/supuesto, no intentar el cuarto a ciegas [10](https://lobehub.com/skills/third774-dotfiles-systematic-debugging).
- **En datos, revertir es mejor que corregir hacia adelante:** ante una cuadratura mala se deja de publicar y queda la versión anterior buena en línea; la corrección se publica cuando la reconciliación cuadra [13](https://github.com/nimadorostkar/Claude-Skills-collection/blob/main/skills/data/data-quality/SKILL.md).
- **Postmortem corto y sin culpa** en la nota del cambio: qué pasó, evidencia, causa raíz, fix, regresión, y qué detección faltó (¿qué compuerta lo habría pillado antes?). En SIF ese formato ya es la cultura de `archive/notas/`.

---

## 3. Detección estática (sin ejecutar el código)

### 3.1 Lo que ya corre (Ruff con reglas B/BLE/TRY)

La config aplicada el 2026-12-30 ya exige B/UP/SIM/RUF sobre archivos cambiados. Línea base medida hoy con esas familias:

- B023 (*function-uses-loop-variable*, cierre tardío): **8** — sospechosos concretos en §7.
- B904 (*raise-without-from* en `except`): 7 — pierden la cadena de causa al re-lanzar.
- B007 (*unused-loop-control-variable*): 16; B008 (llamada en default): 1; B005 (`strip` con caracteres duplicados): 1.
- BLE001 (*blind-except*): **90** fuera de la selección (no bloqueante aún).
- E722 (`except:` desnudo): **1** — `pipelines/manual/ingest_manual_notes.py:33`.

### 3.2 SAST: CodeQL y Semgrep (ninguno corre hoy en SIF)

| | CodeQL | Semgrep CE |
|---|---|---|
| Análisis | Semántico, flujo de datos entre archivos/funciones (base de datos de código consultable en QL) | Patrones AST + taint **dentro de un archivo/función** (CE); cross-file sólo en planes pagos |
| Costo en este repo | **Gratis**: repositorio público en GitHub | Gratis (CE); reglas del registro bajo licencia propia desde dic-2024 (ojo al reutilizar); existe el fork Opengrep |
| Precisión | Suite por defecto considerada de alta precisión y pocos falsos positivos; aun así, estudios reportan ~34 % de falsos positivos en uso real [21](https://www.ajayk.sh/blog/sast-vs-dast-vs-sca-explained-2026/) | Más rápido y con reglas escribibles en una tarde; más ruido sin taint bien modelado (fuentes→sumideros→sanitizadores) [22](https://web.cecs.pdx.edu/~dmcgrath/courses/Su26/secdevops/sast.html) |
| Integración | Alertas nativas de *code scanning*, análisis informado por el diff en PRs (sólo líneas nuevas), Copilot Autofix | CLI local, `--baseline-commit` para comparar contra la base, salida SARIF |
| Velocidad | Minutos por scan | Segundos |

Estudios comparados muestran que la mayoría de los falsos *negativos* vienen de reglas ausentes, no de límites del motor: reglas propias bien hechas rinden más que subir de herramienta [20](https://konvu.com/compare/semgrep-vs-codeql). Recomendación para SIF: **CodeQL con la suite por defecto** (gratis por ser público, profundo en Python/JS/Actions, y el diff-informed evita heredar 300 alertas legadas el primer día), más **reglas propias puntuales** estilo Semgrep sólo para los patrones que el equipo ya audita a mano (construcción de SQL con texto en `servidor/`, `subprocess` con shell, `pickle.load`, escrituras `innerHTML` en `docs/js/`).

**Disciplina de triage (el conocimiento que importa más que la herramienta):** cada hallazgo recibe una disposición escrita —verdadero positivo (se arregla), falso positivo (se suprime *con la razón*: «el host se valida contra ALLOWED_HOSTS en la línea 22»), o riesgo aceptado (con responsable y fecha de caducidad); jamás suprimir en silencio [22](https://web.cecs.pdx.edu/~dmcgrath/courses/Su26/secdevops/sast.html). Y **modo comentario antes que bloqueante**: una regla sólo pasa a bloquear el PR cuando demuestra ~0 falsos positivos *en este codebase* [21](https://www.ajayk.sh/blog/sast-vs-dast-vs-sca-explained-2026/) [22](https://web.cecs.pdx.edu/~dmcgrath/courses/Su26/secdevops/sast.html). Ruff ya reemplaza a Bandit en la mayoría de setups modernos (reglas S); Bandit queda para chequeos AST de seguridad muy puntuales [1](https://github.com/btclib-org/.github/issues/1462).

---

## 4. Detección dinámica (ejecutando el código)

### 4.1 Cobertura: útil como mapa, inútil como nota

Medida hoy en `servidor/`+`sdk/` (coverage.py, ramificación; las pruebas suman 143):

| Archivo | Cobertura de rama |
|---|---:|
| `servidor/guardia.py` | 95 % |
| `sdk/python/sif_chile/agente.py` | 92 % |
| `sdk/python/sif_chile/guardia.py` | 82 % |
| `servidor/app.py` | 82 % |
| `sdk/python/sif_chile/cliente.py` | **77 %** (la más baja: rutas remotas/httpfs) |

Ojo con la lectura: una suite **sin una sola aserción** puede llegar al 100 % ejecutando todo [15](https://www.pandastack.ai/blog/mutation-testing-at-scale-ephemeral-microvms/). La cobertura dice *dónde mirar*; no dice si algo está defendido. Medirla en CI como reporte (no como nota de aprobación) y mirar el archivo más bajo antes que el promedio.

### 4.2 Mutación: probar las pruebas

La herramienta rompe el código a propósito (`>`→`>=`, niega un `if`, borra un `return`) y corre las pruebas que cubren esa línea: si alguna falla, el mutante muere; si todas pasan, el mutante **sobrevive** y eso es evidencia directa de una aserción faltante o un borde sin probar [15](https://www.pandastack.ai/blog/mutation-testing-at-scale-ephemeral-microvms/) [18](https://blog.teliaz.com/2026/10/16/mutation-testing-in-2026-stop-trusting-coverage-start-killing-mutants/).

- **Python:** `mutmut` (escribe mutantes a disco con nombres de función; **sale con 0 siempre**: el puntaje hay que calcularlo parseando `mutants/mutmut-cicd-stats.json` y escribir la compuerta a mano [17](https://particula.tech/blog/mutation-testing-ai-generated-tests)) o `cosmic-ray` (medido y preferido en proyectos que compararon ambos [1](https://github.com/btclib-org/.github/issues/1462)).
- **JS:** StrykerJS (`thresholds.break` sí falla el build; `coverageAnalysis: "perTest"` corre sólo las pruebas que cubren cada mutante [15](https://www.pandastack.ai/blog/mutation-testing-at-scale-ephemeral-microvms/)).
- **Uso correcto:** mutar **sólo lo tocado** en el PR (patrones por módulo/función) y correr la suite completa de noche; aplicar **trinquete** (fallar si el puntaje *baja* de la línea base), nunca exigir 100 % (los mutantes equivalentes son indetectables por construcción y hay que presupuestar su triage con `# pragma: no mutate` justificado) [18](https://blog.teliaz.com/2026/10/16/mutation-testing-in-2026-stop-trusting-coverage-start-killing-mutants/) [17](https://particula.tech/blog/mutation-testing-ai-generated-tests).
- **Precondición:** suite no-*flaky*; una prueba intermitente fabrica mutantes «muertos» y «vivos» fantasma y degrada toda la señal [18](https://blog.teliaz.com/2026/10/16/mutation-testing-in-2026-stop-trusting-coverage-start-killing-mutants/).
- Dónde rinde en SIF: lógica densa y barata de asertar —`servidor/guardia.py` (seguridad), `sdk/.../cliente.py` (77 % cobertura), normalizaciones de RUT/montos—. Rinde poco en pegamento fino o configuración [18](https://blog.teliaz.com/2026/10/16/mutation-testing-in-2026-stop-trusting-coverage-start-killing-mutants/). Y cada sobreviviente es, en la práctica, el enunciado de la propiedad que falta escribir (§4.3).

Las definiciones de puntaje **difieren entre herramientas** (qué cuenta como timeout, como «sin cobertura», denominador válido): no comparar números entre ecosistemas ni entre versiones sin leer la definición [19](https://stryker-mutator.io/docs/mutation-testing-elements/mutant-states-and-metrics/).

### 4.3 Propiedades (property-based): el oráculo que encuentra bordes

En vez de ejemplos a mano, se declaran **invariantes** («todo SQL que el guardia acepta es SELECT de lectura», «normalizar un RUT dos veces da lo mismo», «sumar por sector = total publicado») y una librería genera cientos de casos, **reduciendo el fallo al contraejemplo mínimo** (equivalente automatizado del delta debugging) y guardando la semilla para reproducirlo siempre [2](https://python-testing-debugging.com/property-based-fuzz-testing-strategies/) [5](https://www.astaqc.com/software-testing-blog/fuzz-testing-2026-security-vulnerabilities-input-handling-bugs).

- **Hypothesis** (Python): generación por *estrategias* tipadas (`st.text()`, `st.decimals()`, `st.binary()`), sesgo hacia bordes (vacíos, máximos, claves extrañas), base de ejemplos persistida, `@example()` para fijar el caso nasty ya conocido como regresión [2](https://python-testing-debugging.com/property-based-fuzz-testing-strategies/).
- **Cuándo Hypothesis y cuándo Atheris:** Hypothesis opera en la capa lógica con entradas estructuradas y válidas (invariantes rotos); Atheris/libFuzzer muta bytes crudos guiado por cobertura para cazar crashes en parsers y extensiones nativas (sólo Linux/macOS, Python 3.11+; reporta excepción no atrapada como fallo) [2](https://python-testing-debugging.com/property-based-fuzz-testing-strategies/) [4](https://github.com/google/atheris). Para un parser Python, `st.binary()` de Hypothesis suele ser el primer paso sensato; Atheris se reserva para sesiones largas acotadas (presupuesto de tiempo fijo, corpus persistido, crashes como artefacto) [3](https://github.com/TeaShaman-cyber/marcopolo-cookbook/issues/72).
- **JS:** el equivalente es **fast-check** (mismo modelo: propiedades + *shrinking*), aplicable a `sql_guard.js` y la búsqueda.
- Regla de promoción: todo contraejemplo que encuentra un bug se convierte en **regresión fija** (test determinista) antes de subir cualquier compuerta; la suite generativa no reemplaza al caso concreto, lo descubre [3](https://github.com/TeaShaman-cyber/marcopolo-cookbook/issues/72).

### 4.4 Fuzzing y pruebas de regresión de chaos/corpus

Fuzzing = entradas hostiles (malformadas, truncadas, desbordadas: nulos, alta profundidad anidada, codificaciones raras) buscando crashes, cuelgues o salidas inesperadas [5](https://www.astaqc.com/software-testing-blog/fuzz-testing-2026-security-vulnerabilities-input-handling-bugs). En SIF los objetivos acotados naturales son los *parsers*: XML de EEFF, ZIP de carteras (`parse_zip_stream`), el parser SQL del guardia, lectores CSV/PDF con codificaciones legadas. Esquema sano: corpus semilla versionado, corrida corta (30–60 s por objetivo) en CI sólo para verificar que nada viejo reaparece, y sesiones largas fuera del camino crítico [5](https://www.astaqc.com/software-testing-blog/fuzz-testing-2026-security-vulnerabilities-input-handling-bugs).

---

## 5. Detección en datos (la capa que SIF ya construyó; cómo reforzarla)

El patrón consolidado en la literatura de ingeniería de datos [11](https://stackpractices.com/guides/complete-guide-data-quality/) [12](https://it-journey.dev/quests/1100/data-quality/) [13](https://github.com/nimadorostkar/Claude-Skills-collection/blob/main/skills/data/data-quality/SKILL.md):

1. **Perfilar antes de confiar:** conteo de filas, tasa de nulos, cardinalidad, min/max por columna. El esquema documentado y el dato real discrepan más seguido de lo que se cree.
2. **Validar en la frontera** (ingesta): columnas requeridas y tipos (`strict=True` rechaza columnas nuevas = deriva de esquema), unicidad de claves, rangos, formatos (RUT, período), integridad referencial.
3. **Reglas de negocio como aserciones:** totales que cuadran contra la fuente (dimensión *consistencia*: el almacén derivó de la fuente aunque cada fila sea «válida» [12](https://it-journey.dev/quests/1100/data-quality/)), nunca confiar en validez fila a fila.
4. **Volumen y frescura:** «1.000.000 filas ayer, 4.000 hoy» con cada fila individualmente válida es el fallo más valioso de detectar; comparar contra la mediana de 28 días (alerta) o z-score >3 [12](https://it-journey.dev/quests/1100/data-quality/) [13](https://github.com/nimadorostkar/Claude-Skills-collection/blob/main/skills/data/data-quality/SKILL.md). SIF ya lo hace en parte con el monitor de frescura diario.
5. **Cuarentena, no descarte:** las filas malas van a un lado con su razón; descartar en silencio destruye la evidencia y crea huecos imposibles de auditar [13](https://github.com/nimadorostkar/Claude-Skills-collection/blob/main/skills/data/data-quality/SKILL.md) [11](https://stackpractices.com/guides/complete-guide-data-quality/).
6. **Fallar fuerte y parar en lo estructural** (claves nulas/duplicadas, cero filas, esquema roto: no publicar, queda la versión anterior); **advertir en lo sospechoso** (nulos que suben, distribución que se corre) sin detener todo [11](https://stackpractices.com/guides/complete-guide-data-quality/).
7. Umbrales desde lo **medido** (cuantiles históricos + margen), no adivinados: un tope duro de filas «quema» con el crecimiento natural [11](https://stackpractices.com/guides/complete-guide-data-quality/).

Herramientas: **Pandera** (validación *inline* de DataFrames en Python, esquemas declarativos `strict/coerce`, `lazy=True` junta **todos** los errores en una pasada — ideal para reportes de cuarentena) [11](https://stackpractices.com/guides/complete-guide-data-quality/) [14](https://medium.com/@Modexa/belts-suspenders-10-ways-pandera-ge-click-9d02d4c5948e); **Great Expectations** (suites + checkpoints + reportes con historia, pensado para almacenes grandes y equipos: pesado para este repo, donde ya existen manifiestos, contrato derivado y datapackage Frictionless cumpliendo ese rol) [11](https://stackpractices.com/guides/complete-guide-data-quality/). Recomendación: Pandera sólo en 1–2 bordes de ingesta donde hoy no hay chequeo equivalente, o réplica liviana con las utilidades propias antes que sumar dependencia. La lección de fondo no es la librería sino **validar en cada frontera y detener la publicación ante la falla** — que es exactamente el diseño que SIF ya aplica (`build_metricas_publicadas.py --check`, `auditar_fuente_a_fila.py`, `audit_automatizacion.py --frescura`); falta extenderlo a los publicadores que hoy no cuadran contra su fuente.

---

## 6. Debugging interactivo y observabilidad (*skills* de oficio)

Las técnicas son viejas y siguen siendo las más rápidas para bugs no reproducibles por tests [24](https://www.py4u.org/python-testing-tdd/how-to-debug-your-python-tests-tools-and-methods/) [26](https://docs.python.org/3/library/pdb.html):

- **pdb / `breakpoint()`**: puntos de interrupción (condicionales: `b archivo:línea, condición`), paso a paso (`n/s/r/c`), inspección de *frames* (`where`, `up/down`, `p expr`), y **post-mortem** (`pdb.post_mortem()`, `python -m pdb -c continue script.py` entra solo al frame de la excepción) [26](https://docs.python.org/3/library/pdb.html) [27](https://hermesagent.com/docs/user-guide/skills/optional/software-development/software-development-python-debugpy). En pytest: `--pdb` (al fallar), `--trace` (desde el inicio), `--showlocals --tb=long` sin depurador [24](https://www.py4u.org/python-testing-tdd/how-to-debug-your-python-tests-tools-and-methods/).
- **debugpy** (DAP, el de VS Code): depurar proceso remoto/en contenedor o ya corriendo; `breakpoint()` con cliente adjunto pausa, sin cliente no hace nada; `trigger_exception_handler(e)` abre post-mortem de una excepción atrapada [25](https://github.com/microsoft/debugpy). Reglas de seguridad: puerto de debug **nunca** expuesto fuera de local, `breakpoint()` **jamás commiteado** (en CI sin TTY cuelga el proceso: conviene un grep en CI como red) [27](https://hermesagent.com/docs/user-guide/skills/optional/software-development/software-development-python-debugpy).
- **Muestreo antes que instrumento:** la primera divergencia se encuentra con ~5 *prints* en fronteras (entrada, salida y 2–3 decisiones), no con 50 [6](https://computersciencehomeworkhelp.com/resources/debugging-guide/); y las mutaciones exploratorias en un prompt pdb se descartan antes del fix (el prompt puede alterar estado) [28](https://www.cloudspress.com/how-to-use-pythons-debugger-pdb-and-beyond/).
- **Logs vs `print`:** en `scripts/` hay ~560 `print(` — son herramientas CLI cuyas salidas se publican como anotaciones/log, así que el volumen no es en sí deuda; el hueco está en **contexto**: un log útil lleva fuente, período, fila/clave y corrida. El `servidor/` ya tiene `logging` básico; el paso natural (fase posterior) es errores 5xx con contexto sin datos personales y, si se autoalojan terceros, captura de excepciones (Sentry o equivalente) con *scopes* acotados.

En JS: DevTools → Sources (breakpoints condicionales, *async stacks*, pausar en excepciones), Network para las lecturas Range de Parquet, y el arnés Node que ya existe (`scripts/audit_*_dom.js`) para reproducir sin navegador.

---

## 7. Sospechosos concretos medidos en SIF (para la fase de implementación)

No son bugs confirmados: son los lugares donde las fuentes dicen que los bugs silenciosos se esconden. Cada uno se confirma o se descarta con una prueba en la fase siguiente.

### 7.1 Cierres con *late binding* (B023) — el bug silencioso clásico

Una lambda/función definida en un bucle **no captura el valor** de la variable del bucle: captura la variable, y al llamarla ve el valor *final* [29](https://www.360digitaltransformation.com/blogs/guides/common-python-errors-in-2026-12-mistakes-beginners-make-and-the-fix-for-each). Ubicaciones: `scripts/audit_automatizacion.py:413`, `scripts/build_estado_claves.py:191,194`, `scripts/normalizar_vocabulario.py:180,240,245,379`, `seguros/scripts/diccionario_1835.py:310`. Arreglo típico: default-trampa `def f(x, _v=valor)` o `functools.partial`; se prueba con un caso de ≥3 iteraciones cuyos valores difieren.

### 7.2 Excepciones amplias tragadas

114 `except Exception` en el código (90 BLE001 según Ruff) y sólo ~2 con `pass` inmediato por grep simple. El patrón legítimo en SIF («una fuente caída no tumba el resto») exige que el error quede **registrado con contexto** (fuente, período, excepción) y cuente en el resultado; el ilegítimo es el que arma el total con datos incompletos sin decirlo. Y B904 (7): re-lanzar sin `from exc` borra la causa original.

### 7.3 El riesgo pandas 3 (versionado)

`requirements.txt` declara `pandas>=2.2,<4` mientras **todos** los workflows pinnean `pandas==2.2.3`. pandas 3.0 (ene-2026) hace Copy-on-Write el único modo: la asignación encadenada `df[mask]["col"] = v` deja de funcionar **en silencio** (sin `SettingWithCopyWarning` que avise) [31](https://pandas.pydata.org/docs/whatsnew/v3.0.0.html) [29](https://www.360digitaltransformation.com/blogs/guides/common-python-errors-in-2026-12-mistakes-beginners-make-and-the-fix-for-each); además cambia el *dtype* por defecto de columnas de texto (str vs object) y la resolución de fechas [31](https://pandas.pydata.org/docs/whatsnew/v3.0.0.html). Búsqueda local de patrones `df[...] =` encadenados: no aparecieron casos de DataFrame en la muestra (sí asignaciones dict-of-dict, seguras) y hay 46 usos de `.loc[`; aun así, el rango `<4` es una deriva latente: o se acota a `<3` alineado con los pins, o se prueba la subida 2.3→3.0 con la suite y *warnings* como errores (hoy no hay `filterwarnings=error` en ningún lado). La guía oficial es subir primero a 2.3 limpiando advertencias [31](https://pandas.pydata.org/docs/whatsnew/v3.0.0.html).

### 7.4 Trampas de dominio a revisar al tocar cada publicador

- **Dinero en `float`:** `0.1+0.2 != 0.3`; para montos, `Decimal` desde cadena (el servidor ya lo usa; verificar ETLs y no redondear con `round()` dentro de bucles esperando que el total cuadre) [29](https://www.360digitaltransformation.com/blogs/guides/common-python-errors-in-2026-12-mistakes-beginners-make-and-the-fix-for-each).
- **Alineación por índice en pandas:** asignar una Serie filtrada a otra tabla alinea por etiqueta y rellena `NaN` donde no hay match — silencioso [32](https://collegeassignmenthelp.com/blog/pandas-common-errors).
- **`to_numeric(errors="coerce")` sin contar lo perdido:** convierte basura en NaN; hay que contar y mostrar las filas perdidas [32](https://collegeassignmenthelp.com/blog/pandas-common-errors).
- **Codificación:** fuentes Windows en latin-1 explotan como `UnicodeDecodeError` si se leen como UTF-8 [32](https://collegeassignmenthelp.com/blog/pandas-common-errors).
- **`zip` sin `strict` (B905, 64):** largos distintos se truncan en silencio; **`subprocess` sin `check`:** el código de salida se ignora.
- **Defaults mutables (B006) y `except:` desnudo (1):** clásicos que Ruff ya marca; cero cabos sueltos es la meta al tocar esos archivos.
- **JS:** `==` vs `===`, promesas sin `await`, `innerHTML` con datos (ya auditado), assumes de orden en diccionarios/JSON.

### 7.5 Lo que NO apareció (buenas noticias verificadas)

Marcadores de deuda `TODO/FIXME/HACK` reales: **~0** (los 9 hits del grep son la palabra «TODOS» en español). El registro de deuda vive en `archive/notas/` y la checklist, no en comentarios perdidos. Y `print()` masivo en `scripts/` es la interfaz CLI de auditorías que publican anotaciones: no es el problema; el problema sería que esos `print` no llevaran contexto.

---

## 8. Habilidades a entrenar (las *skills* de la fase)

| Habilidad | Se practica en SIF con… |
|---|---|
| Leer un traceback completo (no sólo la última línea) y subir *frames* hasta la primera divergencia | pdb post-mortem sobre un test de contrato que falla a propósito |
| Formular hipótesis falsables con predicción escrita | plantilla de postmortem en cada nota de corrección |
| Experimento discriminante más barato (log vs breakpoint vs bisect vs test) | `git bisect` con un test determinista sobre la cadena de contrato |
| Reducción mínima (delta debugging manual y automático) | contraejemplos de Hypothesis en guardia/normalizadores |
| Escribir la regresión que falla **antes** del fix | regla de repo ya vigente; hacerla compuerta de revisión |
| Triage SAST (TP/FP/AR con razón escrita) | primeras alertas CodeQL en el PR de activación |
| Diseñar propiedades/invariantes de dominio | RUT idempotente, decimales que suman el total, SQL aceptado ⇒ sólo lectura |
| Leer cobertura/mutación sin jugar con el número | sobrevivientes de mutmut como lista de tareas, no como nota |
| Detallar contexto en logs de ETL (fuente, período, clave, corrida) | publicador piloto al implementar la fase 2 |

---

## 9. Plan de adopción sugerido (fases siguientes, sin implementar aún)

1. **Fase 1 — barato y de alto retorno:** activar **CodeQL** (suite por defecto, repo público) en modo aviso con diff-informed; revisar una por una las 8 ubicaciones B023 y el `except:` desnudo con su regresión; decidir el rango de pandas (`<3` alineado a los pins **o** proyecto de subida probada) y encender *warnings*-como-errores en las pruebas; medir cobertura en CI sólo como reporte (servidor/sdk/publicadores con suite propia).
2. **Fase 2 — propiedades donde hay invariantes:** Hypothesis en `servidor/guardia.py` (sólo lectura) y normalizadores (RUT, montos, períodos); mutmut acotado a `guardia.py`+`cliente.py` con trinquete; contexto en logs del publicador piloto.
3. **Fase 3 — datos y parsers:** chequeos de volumen/frescera/anomalía tipo §5 en publicadores sin cuadratura hoy (Pandera inline o utilidades propias); fuzz acotado con corpus a los parsers ZIP/XML/SQL del guardia.
4. **Fase 4 — JS y operación:** fast-check para `sql_guard.js`/búsqueda y Stryker si se suma `package.json`; captura de excepciones del servidor si se autoalojan instancias de terceros.

---

## 10. Fuentes

1. [Quality and security tools beyond the Best Practices questionnaire — btclib-org/.github #1462](https://github.com/btclib-org/.github/issues/1462) · Ruff S reemplaza Bandit, Hypothesis, cosmic-ray vs mutmut, Atheris/ClusterFuzzLite, CodeQL default.
2. [Property-Based & Fuzz Testing Strategies — PTD](https://python-testing-debugging.com/property-based-fuzz-testing-strategies/) · Hypothesis (shrinking, semillas) vs Atheris por capa.
3. [CI architecture: multi-runner open-source witness farm — marcopolo-cookbook #72](https://github.com/TeaShaman-cyber/marcopolo-cookbook/issues/72) · líneas base antes de bloquear, mutmut por *slice*, fuzz con presupuesto.
4. [Atheris — google/atheris](https://github.com/google/atheris) · libFuzzer, hooks de cobertura, `-atheris_runs`.
5. [Fuzz Testing in 2026: Find Bugs Unit Tests Miss — ASTAQC](https://www.astaqc.com/software-testing-blog/fuzz-testing-2026-security-vulnerabilities-input-handling-bugs) · corpus en CI 30–60 s, cobertura ≠ fuzzing.
6. [Debugging Guide: 5-Step Reproducible Workflow](https://computersciencehomeworkhelp.com/resources/debugging-guide/) · delta debugging, `git bisect`, regresión obligatoria.
7. [A Debugging Method That Beats Vibes — MaxtDesign](https://maxtdesign.com/learn/developer-tools/systematic-debugging-method) · esperado/observado/reproducción, hipótesis por probabilidad × facilidad, predicción previa.
8. [Debugging Like an Engineer — Beyond Code](https://schemer.in/nex/docs/beyond-code/part_VII_30.html) · frontera de divergencia con contratos, fix mínimo + regresión en el mismo commit.
9. [Debugging — Grade A (skill)](https://skillthis.ai/s/7870AAypvZ) · chequeo discriminante más barato, una variable por vez, sin tapar síntomas.
10. [systematic-debugging (skill) — LobeHub](https://lobehub.com/skills/third774-dotfiles-systematic-debugging) · 4 fases de causa raíz; ≥3 fixes ⇒ cuestionar arquitectura.
11. [Data Quality Guide — StackPractices](https://stackpractices.com/guides/complete-guide-data-quality/) · Pandera en ingesta, GE pesado, cuarentena vs fallar, umbrales desde lo medido.
12. [Data Quality Engineering — IT-Journey](https://it-journey.dev/quests/1100/data-quality/) · dimensiones (completitud/unicidad/validez/consistencia), anomalía de volumen, contrato de datos.
13. [data-quality (skill) — Claude-Skills-collection](https://github.com/nimadorostkar/Claude-Skills-collection/blob/main/skills/data/data-quality/SKILL.md) · perfilar→validar→cuarentena→fallar fuerte; volumen es el chequeo más valioso.
14. [Belts & Suspenders: Pandera + GE — Modexa](https://medium.com/@Modexa/belts-suspenders-10-ways-pandera-ge-click-9d02d4c5948e) · Pandera donde desarrollas, GE donde integras; validar tras *merge/groupby*.
15. [Mutation Testing at Scale — PandaStack](https://www.pandastack.ai/blog/mutation-testing-at-scale-ephemeral-microvms/) · cobertura vs mutación, `perTest` de Stryker, no-coverage ≠ sobreviviente.
16. [Mutation Testing for AI-Generated Code — LearnInternetGrow](https://www.learninternetgrow.com/mutation-testing-ai-code/) · test sin aserciones, mutmut/cosmic-ray/Stryker, sobrevivientes como señal.
17. [Mutation Testing: The CI Gate — Particula](https://particula.tech/blog/mutation-testing-ai-generated-tests) · mutmut 3.7 sale 0 siempre (hay que parsear stats), pragma no-mutate, StrykerJS `thresholds.break`.
18. [Mutation Testing in 2026 — WorthPosting](https://blog.teliaz.com/2026/10/16/mutation-testing-in-2026-stop-trusting-coverage-start-killing-mutants/) · trinquete sí, 100 % no; equivalentes; suite no-flaky como precondición.
19. [Mutant states and metrics — Stryker Docs](https://stryker-mutator.io/docs/mutation-testing-elements/mutant-states-and-metrics/) · definiciones de puntaje según herramienta.
20. [Semgrep vs CodeQL (2026) — Konvu](https://konvu.com/compare/semgrep-vs-codeql) · CE intra-función vs CodeQL cross-file; falsos negativos = reglas ausentes; CodeQL gratis en públicos.
21. [SAST vs DAST vs SCA vs IAST in 2026 — Ajay Kumar](https://www.ajayk.sh/blog/sast-vs-dast-vs-sca-explained-2026/) · CodeQL 34 % FP (ISSTA 2025), diff-informed en PRs, bloquear sólo lo nuevo.
22. [SAST and Secrets Detection — PSU course](https://web.cecs.pdx.edu/~dmcgrath/courses/Su26/secdevops/sast.html) · triage TP/FP/AR con razón, modo comentario antes que bloqueante, taint sources/sinks/sanitizers.
23. [10 Best SAST Tools in 2026 — Trent AI](https://trent.ai/blog/best-sast-tools/) · licencias (reglas Semgrep propias; CodeQL gratis en OSS en GitHub), SARIF como formato común.
24. [How to Debug Your Python Tests — py4u](https://www.py4u.org/python-testing-tdd/how-to-debug-your-python-tests-tools-and-methods/) · pytest `--pdb/--trace`, breakpoints condicionales, flaky por aislamiento.
25. [debugpy — microsoft/debugpy](https://github.com/microsoft/debugpy) · `breakpoint()` adjunto/no-op, `trigger_exception_handler` post-mortem.
26. [pdb — Python Debugger (docs oficiales)](https://docs.python.org/3/library/pdb.html) · breakpoints condicionales, frames, post-mortem.
27. [Python Debugpy (skill) — Hermes Agent](https://hermesagent.com/docs/user-guide/skills/optional/software-development/software-development-python-debugpy) · pdb vs debugpy cuándo; `breakpoint()` en CI cuelga: grep como red.
28. [Python pdb Debugger — CloudsPress](https://www.cloudspress.com/how-to-use-pythons-debugger-pdb-and-beyond/) · `where/up/down`, mutar estado en el prompt al diagnosticar.
29. [Common Python Errors in 2026 — 360 Digital Transformation](https://www.360digitaltransformation.com/blogs/guides/common-python-errors-in-2026-12-mistakes-beginners-make-and-the-fix-for-each) · B006/B023, asignación encadenada pandas 3 silenciosa, Decimal para dinero.
30. [Most Common Python Mistakes Junior Data Engineers Make — Data Engineer Academy](https://dataengineeracademy.com/blog/most-common-python-mistakes-junior-data-engineers-make-and-how-to-fix-them/) · `df[mask]["col"]=v` no actualiza nada; `.loc`.
31. [What's new in pandas 3.0.0 (docs oficiales)](https://pandas.pydata.org/docs/whatsnew/v3.0.0.html) · Copy-on-Write único modo, encadenada deja de funcionar, *dtype* str, subir 2.3 primero.
32. [Common pandas Errors and How to Fix Them — College Assignment Help](https://collegeassignmenthelp.com/blog/pandas-common-errors) · alineación por índice con NaN, `to_numeric(coerce)` contando pérdidas, encoding latin-1.

---

## 11. Límites de esta investigación

Revisión documental dirigida + medición acotada del repo (Ruff, cobertura de `servidor/`+`sdk/`, búsquedas por patrones). **No se activó CodeQL/Semgrep, no se corrió mutación/property/fuzzing, y ningún sospechoso de la §7 está confirmado como bug** — confirmarlos exige su prueba de regresión en la fase de implementación. Las tasas de falsos positivos citadas provienen de estudios sobre otros *codebases* y sólo orientan la calibración; el número válido para SIF se obtiene en su primera corrida. El clon local es somero (1 commit): el análisis de historial (`git bisect` sobre bugs viejos) requerirá el historial completo en la máquina de trabajo.
