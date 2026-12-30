# Investigación: herramientas y conocimientos para código limpio, optimización de funciones, documentación y rendimiento web

**Fecha:** 2026-12-30
**Encargo:** antes de iniciar trabajos sobre el repositorio, investigar herramientas y conocimientos para optimizar código y funciones, escribir código limpio, documentar correctamente y optimizar el rendimiento de páginas web.
**Estado:** investigación documental + lectura del repositorio. **No se modificó código ni configuración.**
**Método:** revisión de documentación oficial y comparativas técnicas de 2026 (fuentes numeradas al final) contrastadas con el estado real de SIF: `requirements.txt`, `lighthouserc.json`, `.github/workflows/lighthouse.yml`, `.github/workflows/web_audit.yml`, `docs/index.html`, `docs/js/`, `servidor/` y las notas de eficiencia ya existentes.

---

## 0. Resumen ejecutivo

Cinco áreas, cinco preguntas distintas; conviene no mezclarlas porque sus herramientas y sus criterios de éxito difieren:

| Área | Pregunta que responde | Herramienta central | Cómo se demuestra |
|---|---|---|---|
| Código limpio | ¿Es legible, simple y mantenible? | Ruff + complejidad (radon/xenon) + revisiones | Reglas en CI sin deuda nueva; complejidad no crece |
| Optimización de funciones | ¿Por qué tarda o consume memoria esta función? | cProfile → line_profiler / py-spy / Scalene | Perfil antes/después + benchmark reproducible |
| Documentación | ¿Puede otra persona usar el código sin leerlo? | PEP 257 + Google/reST + Ruff `D` + pydoclint | Docstrings verificados, ejemplos ejecutados |
| Rendimiento web | ¿Qué percibe la persona que abre la página? | Lighthouse CI + CrUX/web-vitals + DevTools | LCP/INP/CLS en p75 y presupuestos de bytes |
| Gobierno / compuertas | ¿Se mantiene con el tiempo? | pre-commit + CI con **trinquete** (*ratchet*) | Fallos en PR, nunca sorpresas en `main` |

**Hallazgo principal sobre SIF:** el proyecto ya tiene una cultura de medición poco común (auditorías deterministas, `scripts/bench_busqueda.js`, `scripts/audit_pages_capacity.py`, Lighthouse en PR, notas de eficiencia con cifras reproducibles). La brecha no es falta de medición, sino **falta de compuertas con umbrales** y de herramientas estándar de calidad de código: no hay `pyproject.toml`, `ruff.toml`, `.pre-commit-config.yaml`, `eslint.config.js` ni `assert` en `lighthouserc.json`. Además, los informes Lighthouse se publican como artefacto pero **no bloquean** un PR si empeoran.

---

## 1. Código limpio y refactorización

### 1.1 Conocimientos fundamentales

- **Principios:** KISS (la solución más simple que resuelve el problema real), YAGNI (no construir funcionalidad especulativa), DRY (cada pieza de conocimiento tiene una representación autoritativa), SRP (una unidad = una razón para cambiar), OCP (extensible sin modificar lo probado), DIP (depender de abstracciones) [23](https://smaple.tr/en/blog/clean-code-solid-prensipleri-en) [24](https://hamidmosalla.com/2024/02/10/programming-principles-dry-kiss-solid-yagni-and-more/) [25](https://handbook.eng.kempnerinstitute.harvard.edu/s2_swe_for_research/software_design_principles.html).
- **Regla de tres para DRY:** tolerar la segunda repetición y extraer abstracción al aparecer la tercera, cuando se ve qué tienen en común; abstraer antes suele costar más que duplicar [24](https://hamidmosalla.com/2024/02/10/programming-principles-dry-kiss-solid-yagni-and-more/).
- **Olores a vigilar:** método largo (>20–30 líneas), lista larga de parámetros (>3–4), clases grandes, código muerto, números mágicos, `feature envy`, `shotgun surgery`, generalidad especulativa [23](https://smaple.tr/en/blog/clean-code-solid-prensipleri-en).
- **Refactorización = cambiar estructura sin cambiar comportamiento observable** (Martin Fowler). Regla de oro: **tests en verde antes, durante y después**; pasos pequeños; commits de refactor separados de commits de cambio de comportamiento [25](https://handbook.eng.kempnerinstitute.harvard.edu/s2_swe_for_research/software_design_principles.html).
- **Patrones de bajo riesgo:** *guard clauses* (retorno temprano para aplanar anidamiento), *extract function*, *decompose conditional*, *introduce parameter object*, tablas de despacho en vez de cadenas `if/elif`, constantes con nombre [14](https://gen8x.com/tools/code-complexity-analyzer.html) [23](https://smaple.tr/en/blog/clean-code-solid-prensipleri-en).
- **Regla del Boy Scout:** dejar el código tocado un poco mejor; no reescribir el sistema entero dentro de un arreglo [24](https://hamidmosalla.com/2024/02/10/programming-principles-dry-kiss-solid-yagni-and-more/).
- **Métricas útiles y su límite:** complejidad ciclomática (número de caminos; A=1–5, B=6–10, C=11–20, D=21–30, E=31–40, F≥41 en radon), **complejidad cognitiva** (penaliza anidamiento; >15 difícil de leer, >25 casi inmantenible), profundidad de anidamiento (>4 señal de extraer función), índice de mantenibilidad. Una métrica no mide si los branches son necesarios: cada `case` puede ser un requisito real [13](https://dev.to/repowise/python-cyclomatic-complexity-in-five-minutes-radon-and-what-the-numbers-mean-on-real-repos-2k51) [14](https://gen8x.com/tools/code-complexity-analyzer.html).

### 1.2 Herramientas (Python 3.11, stack de SIF)

| Herramienta | Qué hace | Ventaja / límite | Uso recomendado en SIF |
|---|---|---|---|
| **Ruff** | Linter + formateador en Rust; >900 reglas, reimplementa Flake8, isort, pycodestyle, pyupgrade, pydocstyle, autoflake | 10–100× más rápido que Flake8/Pylint; es **sintáctico**, no infiere tipos ni cruza archivos; no reemplaza al checador de tipos | Base diaria: editor, pre-commit y CI; incluir `E,F,I,B,UP,C4,SIM,RUF` y `D` con trinquete |
| **Pylint** | Análisis semántico profundo: inferencia de tipos sin anotaciones, código inalcanzable, diseño, análisis entre archivos | Más lento (30–60 s en codebase grande) y más falsos positivos | CI nocturna o sobre módulos nuevos, no en guardado |
| **mypy / Pyright (Pylance)** | Chequeo estático de tipos (PEP 484) | detecta `Optional`, argumentos incorrectos, retornos; no revisa estilo ni seguridad. Pyright es 3–5× más rápido en editor; mypy es el estándar en CI | Empezar con configuración permisiva y estrechar módulo a módulo; Pyright en editor, mypy como referencia |
| **radon + xenon** | radon mide complejidad ciclomática, Halstead e índice de mantenibilidad; xenon falla CI al superar umbrales | radon **sólo parsea AST**, nunca importa código; xenon permite fijar umbrales `absolute`, `modules`, `average` | Trinquete: umbrales actuales + endurecer por módulo al tocarlo |
| **lizard** | Complejidad cognitiva y métricas en varios lenguajes | Útil para anidamiento y legibilidad | Complemento de radon en funciones críticas |
| **vulture** | Detecta código y variables muertas (>80 % de confianza) | Falsos positivos en código dinámico / reflexivo | Limpieza periódica, nunca borrado automático |
| **Bandit / Semgrep** | Bandit: patrones de seguridad en archivos; Semgrep: taint y flujo de datos entre funciones | Bandit es rápido pero superficial; Semgrep cubre flujos que Bandit no ve | Bandit en cada commit; Semgrep para flujos de SQL/entrada del servidor |
| **SonarQube / DeepSource / Qlty** | Plataformas con *Quality Gate*, bugs, *code smells*, duplicación y cobertura | SonarQube Community Build es gratuito; los gates bloquean PR | Opcional; el gate de SIF ya existe en `web_audit.yml`, puede complementarse |
| **pre-commit** | Ejecuta Ruff, formateo y chequeos sobre archivos staged | No sustituye a CI (`--no-verify` existe) | Primera línea de defensa local |

Fuentes: [9](https://docs.astral.sh/ruff/faq/) [10](https://www.code-quality.io/best-code-quality-tools/python/) [11](https://dev.to/rahulxsingh/best-python-code-quality-tools-compared-5dfi) [12](https://devtoollab.com/blog/best-static-code-analysis-tools) [13](https://dev.to/repowise/python-cyclomatic-complexity-in-five-minutes-radon-and-what-the-numbers-mean-on-real-repos-2k51) [15](https://github.com/l-mb/python-refactoring-skills/blob/main/skills/README.md).

### 1.3 JavaScript de `docs/js/`

El sitio usa **JS vanilla sin bundler** (51 archivos `.js`, entre ellos `xlsx.full.min.js` y `jszip.min.js` vendor). Aquí el riesgo no es compilación sino consistencia y seguridad en DOM:

- **ESLint (flat config, v9/v10)** con `eslint:recommended` + `eslint-plugin-security` / `no-unsanitized` para `innerHTML`, `eval`, propagación de objetos no confiables; **eslint-plugin-jsdoc** para documentación; **Prettier** para formato (con `eslint-config-prettier` al final para desactivar reglas de estilo solapadas) [26](https://sekin.in/javascript-code-quality-the-layered-setup-that-actually-holds-up/) [27](https://spin.atomicobject.com/jsdoc-eslint/) [29](https://dev.to/codacy/deciphering-javascript-checkers-know-why-and-when-you-might-use-them-4nnc).
- **Biome** (Rust, linter + formateador en un binario, ~97 % compatible con Prettier, >500 reglas) u **Oxlint** (>870 reglas) son alternativas más rápidas cuando se parte de cero o se quiere un único archivo de configuración [29](https://dev.to/codacy/deciphering-javascript-checkers-know-why-and-when-you-might-use-them-4nnc).
- Con `jsconfig.json` + `// @ts-check` y JSDoc se obtiene chequeo de tipos en VS Code **sin migrar a TypeScript**; con `strict` y `noUncheckedIndexedAccess` se elevan las garantías [28](https://sekin.in/typescript-code-quality/) [27](https://spin.atomicobject.com/jsdoc-eslint/).

---

## 2. Optimización de código y funciones

### 2.1 Metodología (el conocimiento más importante)

**Nunca optimizar sin medir, y nunca medir bajo el perfilador para confirmar la ganancia.** Orden recomendado [16](https://docodehere.com/editors-and-ai-coding/best-python-profilers/) [17](https://docs.bswen.com/blog/2026-11-06-python-profiling-cprofile-vs-py-spy-vs-scalene/):

1. **Línea base** sin perfilador: tiempo de pared y memoria, con entrada representativa y varias repeticiones (mediana, p95).
2. **¿Dónde está el tiempo?** `cProfile` (determinista, cuenta llamadas exactas): `-s cumtime` identifica el subárbol responsable, `-s tottime` la hoja que consume tiempo propio. Un `tottime` alto en `time.sleep` es espera, no cómputo [16](https://docodehere.com/editors-and-ai-coding/best-python-profilers/) [17](https://docs.bswen.com/blog/2026-11-06-python-profiling-cprofile-vs-py-spy-vs-scalene/).
3. **¿Qué línea exacta?** `line_profiler` sobre la función sospechosa (`@profile` + `kernprof -l -v`). Alternativa moderna: **Scalene** (muestreo, ~10–20 % de overhead, separa CPU Python vs nativa, memoria por línea, volumen de copias y tiene plugin `pytest --scalene`) [16](https://docodehere.com/editors-and-ai-coding/best-python-profilers/) [18](https://github.com/plasma-umass/scalene).
4. **¿Proceso ya corriendo o GIL?** `py-spy` (Rust, muestreo, baja sobrecarga, se adjunta por PID sin reiniciar; `py-spy top`, `record -o profile.svg`, `dump --pid`) [16](https://docodehere.com/editors-and-ai-coding/best-python-profilers/) [17](https://docs.bswen.com/blog/2026-11-06-python-profiling-cprofile-vs-py-spy-vs-scalene/).
5. **Memoria:** `memory_profiler`/`mprof`, **memray** (incluye extensiones C) o la columna de asignaciones de Scalene [17](https://docs.bswen.com/blog/2026-11-06-python-profiling-cprofile-vs-py-spy-vs-scalene/).
6. **Confirmación:** repetir sin perfilador, comparar mediana/p95 y **corrección** (mismos hashes/filas), y dejar el benchmark en el repositorio como regresión.

| Herramienta | Tipo | Granularidad | Overhead | Cuándo |
|---|---|---|---|---|
| `timeit` / `perf_counter` | Determinista | Expresión / llamada | Bajo | Microbenchmark aislado |
| `cProfile` + `pstats` / SnakeViz | Determinista | Función | Medio-alto en llamadas pequeñas | Primer barrido, conteo exacto |
| `line_profiler` | Determinista | Línea (funciones marcadas) | Alto en esas funciones | Zoom sobre una función |
| `py-spy` | Muestreo | Función/línea + flamegraph | Muy bajo | Proceso en vivo, flamegraph |
| Scalene | Muestreo + instrumentación | Línea, CPU Python/nativa, memoria, copias | ~10–20 % | Hotspots mixtos, puzzles de memoria |
| memray | Trazado de memoria | Línea, incluye C | Medio | Fugas y picos de RSS |
| `pytest-benchmark` | Regresión | Llamada / suite | Bajo | Evitar que una optimización se revierta |

### 2.2 Técnicas de optimización, de mayor a menor retorno

1. **Algoritmo y complejidad antes que micro-optimización:** cambiar O(n²) por O(n) o usar índices/tablas hash supera cualquier ajuste de sintaxis.
2. **Evitar trabajo:** *lazy loading* y evaluación perezosa; no leer columnas ni archivos que no se usarán; caché explícita con `functools.lru_cache` / `cache` para funciones puras y costosas.
3. **Datos en SIF específicamente:** el proyecto ya demostró que la poda de Parquet por estadísticas de pie ahorra **94–97 %** de bytes leídos en series grandes sin perder cobertura (`archive/notas/auditoria_eficiencia_2026-09-29.md` §2): 261,8 MB publicados, pies de 5,30 MB (2,0 %), row groups pequeños. La palanca es **seleccionar columnas y predicar por `periodo`**, no re-particionar. En ETLs con pandas/NumPy: vectorizar en vez de iterar fila a fila, `pyarrow` para lectura/escritura, y procesar por *chunks* si el pico de memoria importa.
4. **I/O y concurrencia:** `ThreadPoolExecutor` o `asyncio` + `aiohttp`/`httpx` para descargas independientes (el propio SIF pasó de `fetch` encadenados a lotes `Promise.all` en el navegador); reintentos con *backoff* y límites de concurrencia para no agotar fuentes.
5. **Python 3.11+:** el intérprete ya trae mejoras de velocidad; `dataclasses(slots=True)`, `str` y diccionarios optimizados, y `tomllib` en stdlib. Evitar soluciones "clever" que oscurecen el código sin perfil que las justifique.
6. **Regla de presupuesto:** toda optimización debe acompañarse de un criterio de aceptación medible (tiempo, bytes, p95) y de una prueba de equivalencia de resultados.

---

## 3. Documentación correcta

### 3.1 La pirámide documental

| Nivel | Qué documenta | Formato / herramienta |
|---|---|---|
| README | Qué es, cómo instalar, ejemplo mínimo, dónde seguir; diagrama de arquitectura | Markdown, ejecutable en máquina limpia |
| Contrato de API | Endpoints, parámetros, errores, ejemplos | OpenAPI / Swagger UI / Redoc; en SIF ya existe `docs/api/` y `build_api_anything.py --check` |
| Docstrings | Contrato de cada módulo, clase y función: qué hace, args, retorno, excepciones, efectos lateralmente | PEP 257 + estilo único (Google o NumPy o reST) |
| Tipos | Interfaz verificable por máquina | PEP 484 (`type hints`) + mypy/Pyright |
| Comentarios in-line | **El porqué**, supuestos y decisiones no obvias; nunca repetir el qué | Comentarios breves, con fecha/contexto si aplica |
| Decisiones y guías | Por qué se eligió un diseño, convivencia de nombres, límites | ADR / `docs/NAMING.md` / notas con «última revisión» |
| Ejemplos | Uso real | `doctest` o `scripts/probar_ejemplos.py` ejecutado en CI |

Fuentes: [19](https://handbook.eng.kempnerinstitute.harvard.edu/s2_swe_for_research/documentation_and_readibility.html) [21](https://capstone.alexulbrich.com/guides/documentation/).

### 3.2 Docstrings: estándar y verificación

- **PEP 257** define la posición y la convención básica; **no** fija el formato de secciones. Elegir **uno** y registrarlo en `CONTRIBUTING.md` o en la config del linter:
  - **Google** (`Args:`, `Returns:`, `Raises:`): legible en código fuente, soportado por Sphinx+Napoleon y MkDocs+mkdocstrings. Recomendado para proyectos generales.
  - **NumPy** (`Parameters`, `Returns`): más verboso, estándar científico.
  - **Sphinx/reST** (`:param x:`, `:returns:`): nativo de Sphinx, común en proyectos heredados.
- **Contraste útil:** la Google Python Style Guide lo resume así: *«un docstring debe dar información suficiente para escribir una llamada a la función sin leer su código»*; los detalles de implementación que no afectan a quien llama van como comentarios junto al código [19](https://handbook.eng.kempnerinstitute.harvard.edu/s2_swe_for_research/documentation_and_readibility.html) [20](https://www.joshfinnie.com/blog/2026-03-06-writing-python-docstrings-effectively/).
- **Reglas de contenido:** resumen en **modo imperativo** y autónomo («Devuelve…», no «Esta función devuelve…»), describir qué hace no cómo, documentar parámetros/retorno/excepciones/efectos de lado y casos límite (`None`, entrada vacía), sin repetir tipos ya presentes en las anotaciones [19](https://handbook.eng.kempnerinstitute.harvard.edu/s2_swe_for_research/documentation_and_readibility.html) [20](https://www.joshfinnie.com/blog/2026-03-06-writing-python-docstrings-effectively/).
- **Verificación automática:**
  - Ruff con `select = ["D"]` y `[tool.ruff.lint.pydocstyle] convention = "google"`. **Ojo:** `D103`/`D102` omiten privados (`_`), y `D417` sólo revisa argumentos **si ya existe** una sección `Args:`; un docstring sin `Args:` pasa [9](https://docs.astral.sh/ruff/faq/).
  - **pydoclint** (`DOC101/DOC103`): exige que cada argumento de la firma aparezca en el docstring; **interrogate**: mide cobertura de docstrings con `fail-under` [20](https://www.joshfinnie.com/blog/2026-03-06-writing-python-docstrings-effectively/).
  - **doctest** / `pytest --doctest-modules`: ejecuta los ejemplos `>>>` para que no se desactualicen [19](https://handbook.eng.kempnerinstitute.harvard.edu/s2_swe_for_research/documentation_and_readibility.html).
- **Generadores:** **Sphinx** (autodoc + Napoleon; potencia la docs oficial de Python, NumPy, Django; Read the Docs) o **MkDocs + mkdocstrings[python] + Material** si el equipo ya escribe Markdown. Para JS: **JSDoc** o **TypeDoc** (TS) [19](https://handbook.eng.kempnerinstitute.harvard.edu/s2_swe_for_research/documentation_and_readibility.html) [21](https://capstone.alexulbrich.com/guides/documentation/).
- **Documentación como código:** misma PR que el cambio, misma ubicación en el repo, revisada en code review; documentos con dueño y fecha de «última revisión»; ejecutar los pasos del README en entorno limpio antes de cada release [21](https://capstone.alexulbrich.com/guides/documentation/).

---

## 4. Rendimiento de páginas web

### 4.1 Métricas que mandan en 2026 (Core Web Vitals)

Umbrales oficiales de Google, evaluados al **percentil 75** de visitas reales, segmentado por móvil/escritorio [1](https://web.dev/articles/vitals):

| Métrica | Mide | Bueno (p75) | Mejora | Malo |
|---|---|---|---|---|
| **LCP** (Largest Contentful Paint) | Carga: cuándo aparece el contenido principal | ≤ 2,5 s | 2,5–4,0 s | > 4,0 s |
| **INP** (Interaction to Next Paint) | Responsividad: retardo desde clic/tecla hasta el siguiente frame | ≤ 200 ms | 200–500 ms | > 500 ms |
| **CLS** (Cumulative Layout Shift) | Estabilidad visual: movimientos inesperados | ≤ 0,1 | 0,1–0,25 | > 0,25 |

**Lab vs campo:** Lighthouse/DevTools/WebPageTest son **lab** (reproducibles, sirven para diagnosticar *por qué*); CrUX (PageSpeed Insights, Search Console, ventana móvil de 28 días que se actualiza a diario) es **campo** (lo que Google evalúa) [2](https://usetoolsuite.com/blog/core-web-vitals-2026-guide/) [4](https://seos.co/learn-seo/core-web-vitals-best-practices/). **Lighthouse no puede medir INP** (requiere interacciones reales): usa **TBT (Total Blocking Time)** como proxy de laboratorio para la responsividad [3](https://qaskills.sh/blog/core-web-vitals-testing-guide-2026) [2](https://usetoolsuite.com/blog/core-web-vitals-2026-guide/). Para campo propio: librería **`web-vitals`** (envuelve `PerformanceObserver` y respeta `hadRecentInput` en CLS) [3](https://qaskills.sh/blog/core-web-vitals-testing-guide-2026).

### 4.2 Técnicas de mayor impacto

**LCP / carga**
- Reducir TTFB: caché de página/CDN, HTML estático pre-renderizado, sin renderizado client-side del contenido principal [4](https://seos.co/learn-seo/core-web-vitals-best-practices/).
- Imagen LCP: tamaño real × DPR, WebP/AVIF (`<picture>` con fallback), `srcset`/`sizes`, `fetchpriority="high"`, `loading="eager"` (o ausente), **jamás `loading="lazy"` en above-the-fold**, `<link rel="preload">` sólo si el recurso no es descubrible en el HTML inicial [2](https://usetoolsuite.com/blog/core-web-vitals-2026-guide/) [4](https://seos.co/learn-seo/core-web-vitals-best-practices/) [5](https://yusmpgroup.com/blog/web-app-performance-core-web-vitals-2026).
- Ruta crítica: `<script defer>`/`async`, CSS crítico en línea (inlined), diferir lo no crítico, `font-display: swap`/`optional` + preload de la fuente principal + *fallback* con `size-adjust` [2](https://usetoolsuite.com/blog/core-web-vitals-2026-guide/) [5](https://yusmpgroup.com/blog/web-app-performance-core-web-vitals-2026).

**INP / responsividad** (tres fases: retardo de entrada, procesamiento, presentación) [5](https://yusmpgroup.com/blog/web-app-performance-core-web-vitals-2026)
- Partir tareas largas (>50 ms) con `setTimeout`, `requestIdleCallback` o `scheduler.yield()`; `startTransition`/`useDeferredValue` en React para filtros y tablas [2](https://usetoolsuite.com/blog/core-web-vitals-2026-guide/) [5](https://yusmpgroup.com/blog/web-app-performance-core-web-vitals-2026).
- Cargar bajo demanda librerías y scripts de terceros (analytics, chat, tags); mover trabajo pesado a Web Worker [2](https://usetoolsuite.com/blog/core-web-vitals-2026-guide/).
- Evitar *layout thrashing*: agrupar lecturas (`getBoundingClientRect`, `scrollHeight`, `offsetWidth`) antes de escrituras, o usar `ResizeObserver`/`IntersectionObserver`; animar `transform` y `opacity`, no propiedades que disparan layout [5](https://yusmpgroup.com/blog/web-app-performance-core-web-vitals-2026).
- Dar retroalimentación visual inmediata mientras se calcula el resultado [4](https://seos.co/learn-seo/core-web-vitals-best-practices/).

**CLS / estabilidad**
- Dar `width`/`height` o `aspect-ratio` a cada `<img>`, `<video>`, `<iframe>`; reservar `min-height` para anuncios, embeds y banners; no insertar contenido arriba del existente (usar overlays) [2](https://usetoolsuite.com/blog/core-web-vitals-2026-guide/) [4](https://seos.co/learn-seo/core-web-vitals-best-practices/).

**Entrega y presupuestos**
- CDN con HTTP/2–3, Brotli/Gzip, `Cache-Control: public, max-age=31536000, immutable` para assets con hash y HTML revalidable; no cachear respuestas `no-store` deliberadas [6](https://www.workflowaiadvisors.com/blog/high-performance-static-website-speed-seo-security).
- Auditar dependencias nuevas con Bundlephobia; *code splitting* y *tree shaking*; revisar peso total y cantidad de peticiones de terceros [6](https://www.workflowaiadvisors.com/blog/high-performance-static-website-speed-seo-security).
- **Lighthouse CI (`@lhci/cli`)** con `assert` y `budget.json`: ejecuta N veces por URL, toma la mediana y **falla el PR** si baja performance o sube LCP/CLS/peso [3](https://qaskills.sh/blog/core-web-vitals-testing-guide-2026) [7](https://www.bomberbot.com/github-actions/automating-lighthouse-tests-with-github-actions/).

### 4.3 Herramientas

| Herramienta | Uso | Ideal para |
|---|---|---|
| Lighthouse / DevTools Performance | Lab, diagnóstico de cadena crítica, tareas largas, reflows | Depurar causa raíz |
| PageSpeed Insights + Search Console (CrUX) | Campo p75 real, 28 días | Verificar experiencia real |
| `@lhci/cli` + `budget.json` | CI con aserciones y presupuestos | Bloquear regresiones en PR |
| `web-vitals` (npm) | RUM: LCP/INP/CLS por interacción y componente | SPA, flujos autenticados, laguna de CrUX |
| WebPageTest | Lab avanzado: waterfall, filmstrip, throttling, múltiples regiones | Comparar redes y cadenas de carga |
| Bundlephobia / source-map-explorer | Peso de dependencias y composición del bundle | Decidir librerías |
| `squoosh` / `sharp` / `cwebp` / `avifenc` | Redimensionar y convertir imágenes en build | Reducir LCP |
| Mozilla Observatory / securityheaders.com | Cabeceras HTTP y CSP | Seguridad + buenas prácticas |

---

## 5. Aplicación concreta a SIF (diagnóstico sin cambios)

### 5.1 Inventario verificado

- **286 archivos `.py`, 51 `.js`, 18 `.html`**; Python 3.11 con `pandas`, `numpy`, `pyarrow==21.0.0`, `openpyxl`, `requests`, `beautifulsoup4`, `PyMuPDF`, `pdfplumber`, `playwright`; servidor FastAPI opcional en `servidor/` (`requirements-dev.txt`, 101 pruebas según `web_audit.yml`).
- Sitio **estático** en GitHub Pages (+ `vercel.json`), 671,5 MiB publicados tras el recorte de CSV a 10 MB (`archive/notas/pages_peso_y_aviso_privacidad_2026-11-09.md`), consultas SQL en navegador con **DuckDB-Wasm** y Parquet por HTTP Range.
- `docs/index.html`: 24 `<script src>`, **los 24 con `defer`**; librerías pesadas `xlsx.full.min.js` (864 KB) y `jszip.min.js` (96 KB) ya se cargan bajo demanda (`download_utils.js`).
- No existen en la raíz: `pyproject.toml`, `ruff.toml`, `.pre-commit-config.yaml`, `package.json`, `eslint.config.*`, `mkdocs.yml`, `CONTRIBUTING.md`.

### 5.2 Lo que ya funciona (no duplicar)

| Activo existente | Qué aporta |
|---|---|
| `archive/notas/auditoria_eficiencia_2026-09-29.md` | Perfil del arranque en frío (23 s → paralelización), poda Parquet 94–97 %, forma física de 52 vistas |
| `archive/notas/rendimiento_carga_2026-10-21.md` | Antes/después de Lighthouse: TBT 680 ms, 19 scripts sin `defer`, reflujos en `chat_terminal.js` y `erd_graph.js`, carga diferida de DuckDB y librerías |
| `lighthouserc.json` + `.github/workflows/lighthouse.yml` | Genera 4 URLs sobre artefacto Pages idéntico y sube informes en cada PR |
| `scripts/bench_busqueda.js`, `scripts/audit_pages_capacity.py`, `scripts/test_*` | Benchmarks y compuertas deterministas con cifras verificables |
| `.github/workflows/web_audit.yml` | `audit` (30 min), `pruebas` (unittest), `servidor` (pytest), `api_anything`, `frescura` y detector de anti-patrones de interfaz |
| `docs/NAMING.md` | Estándar de nombres y convenciones de presentación |

### 5.3 Brechas priorizadas (propuestas para la siguiente fase)

| Prioridad | Brecha | Acción propuesta | Criterio de aceptación |
|---|---|---|---|
| **P0** | Lighthouse informa pero **no bloquea**: `lighthouserc.json` no tiene `assert` ni `budget.json` | Añadir `ci.assert` (performance ≥ umbral medido, `largest-contentful-paint ≤ 2500`, `cumulative-layout-shift ≤ 0,1`, `total-blocking-time` objetivo) y `numberOfRuns: 3` con mediana | Un PR que empeore el presupuesto falla el job `lighthouse` |
| **P0** | Sin medición de campo ni INP real | Instrumentar `web-vitals` (o RUM controlado y opcional) + comparar con PageSpeed Insights/CrUX y repetir la medición de arranque frío de DuckDB-Wasm pendiente desde 2026-09-29 §1.3 | Cifra p75 documentada con fecha y dispositivo; INP/arranque frío con objetivo explícito |
| **P1** | Sin linter ni formateador Python | `pyproject.toml` con Ruff (`E,F,I,B,UP,C4,SIM,RUF`, `target-version = "py311"`), `pre-commit`, CI job que corra `ruff check .` y `ruff format --check .` | 0 hallazgos en archivos nuevos; deuda vieja con `per-file-ignores` y trinquete |
| **P1** | Sin control de complejidad | `radon cc`/`xenon` sobre `scripts/`, `pipelines/`, `servidor/`; fijar umbrales al estado actual y endurecer al tocar módulos | Sin función nueva de rango ≥ C sin justificación |
| **P1** | Sin estándar de docstrings verificable | Definir estilo Google en `CONTRIBUTING.md` o `docs/NAMING.md`, activar Ruff `D` + `pydoclint` por módulos con trinquete; `doctest`/`probar_ejemplos.py` ya existente | Docstrings de funciones públicas nuevas completas y chequeadas en CI |
| **P2** | JS sin linter ni verificación de JSDoc | `eslint.config.mjs` (flat config) + `eslint-plugin-jsdoc` + `eslint-plugin-security` sobre `docs/js/*.js` **excluyendo `vendor`/minificados**; o Biome | 0 errores en código propio; `innerHTML`/eval bajo control |
| **P2** | Perfilado de ETLs y del servidor | Aplicar `cProfile` → `line_profiler`/Scalene a los publicadores más pesados y a `servidor/app.py`, dejando `pytest-benchmark` o `bench_*.py` como regresión | Antes/después con misma entrada, ahorro medido y equivalencia de hashes/filas |
| **P2** | Peso de página y caché | Revisar cabeceras `Cache-Control` por tipo de asset (respetando `no-store` de Parquet por HTTP Range, resguardo documentado en checklist) y comprobar que los JSON precargados siguen siendo necesarios | Sin regresión de bytes transferidos en el primer pintado |

**Resguardos que no se deben tocar sin prueba reproducible** (según `archive/notas/checklist_rediseno_sif_2026-10-24.md`): `no-store` y el sufijo anti-caché de Parquet (lecturas HTTP Range), inicialización perezosa de DuckDB, cola serial por conexión, deduplicación de solicitudes y topes de tamaño publicado.

---

## 6. Plan de adopción en cuatro pasadas (sin reescritura)

1. **Pasada 1 · Medir y cerrar la válvula (P0):** umbrales en `lighthouserc.json` + `budget.json`, baseline de 3 corridas por URL, registro de LCP/TBT/CLS/peso antes de tocar nada.
2. **Pasada 2 · Calidad base (P1):** `pyproject.toml` + Ruff + pre-commit + job en `web_audit.yml`; aplicar `--fix` **en commit separado** del cambio de comportamiento; activar `D` y `xenon` con trinquete.
3. **Pasada 3 · Rendimiento de código (P2):** perfilar los 3–5 hotspots reales (no los supuestos), optimizar, verificar hashes/filas y dejar benchmarks.
4. **Pasada 4 · JS y documentación (P2):** ESLint/Biome sobre código propio, estándar de docstrings/JSDoc, generación de referencia (MkDocs o Sphinx) y verificación de ejemplos en CI.

**Principio de trinquete (*ratchet*):** fijar la compuerta en el estado actual para que **sólo impida empeorar**; endurecer umbral por umbral cuando se limpia cada módulo. Es la forma de adoptar calidad en un repositorio grande sin bloquear el trabajo en curso [13](https://dev.to/repowise/python-cyclomatic-complexity-in-five-minutes-radon-and-what-the-numbers-mean-on-real-repos-2k51).

---

## 7. Fuentes

1. [Web Vitals — web.dev](https://web.dev/articles/vitals) · umbrales y p75 de LCP, INP, CLS.
2. [Core Web Vitals in 2026: The Complete INP, LCP, and CLS Optimization Playbook — UseToolSuite](https://usetoolsuite.com/blog/core-web-vitals-2026-guide/) · lab vs campo, TBT, imagen LCP, tareas largas, CLS.
3. [Core Web Vitals Testing: LCP, INP & CLS Automation (2026) — QASkills.sh](https://qaskills.sh/blog/core-web-vitals-testing-guide-2026) · `web-vitals`, LHCI, Lighthouse no mide INP, `hadRecentInput`.
4. [Core Web Vitals Best Practices for 2026 — seos.co](https://seos.co/learn-seo/core-web-vitals-best-practices/) · CrUX 28 días, matriz impacto/esfuerzo, prioridades.
5. [Web App Performance & Core Web Vitals 2026 — YuSMP](https://yusmpgroup.com/blog/web-app-performance-core-web-vitals-2026) · `fetchpriority`, fases de INP, *layout thrashing*, `startTransition`, presupuestos.
6. [High-Performance Static Website: Speed, SEO & Security — Workflow AI Advisors](https://www.workflowaiadvisors.com/blog/high-performance-static-website-speed-seo-security) · CDN, imágenes, caché, cabeceras, pipeline de build.
7. [Automating Lighthouse Tests with GitHub Actions — Bomberbot](https://www.bomberbot.com/github-actions/automating-lighthouse-tests-with-github-actions/) · `budget.json` y aserciones en CI.
8. [Ruff Rules — Astral Docs](https://docs.astral.sh/ruff/rules/) · >900 reglas, conjuntos por defecto.
9. [Ruff FAQ — Astral Docs](https://docs.astral.sh/ruff/faq/) · reglas `D`, convenciones y límites de `D417`.
10. [Best Code Quality Tools for Python — code-quality.io](https://www.code-quality.io/best-code-quality-tools/python/) · Ruff, mypy, Pylint, SonarQube, integración editor/PR/CI.
11. [Best Python Code Quality Tools Compared — DEV Community](https://dev.to/rahulxsingh/best-python-code-quality-tools-compared-5dfi) · análisis sintáctico vs semántico, Pyright.
12. [Best Static Code Analysis Tools in 2026 — DevToolLab](https://devtoollab.com/blog/best-static-code-analysis-tools) · Ruff, `ty`, Bandit, SonarQube, Qlty.
13. [Python cyclomatic complexity in five minutes: radon — DEV Community](https://dev.to/repowise/python-cyclomatic-complexity-in-five-minutes-radon-and-what-the-numbers-mean-on-real-repos-2k51) · grados A–F, xenon y adopción por trinquete.
14. [Code Complexity Analyzer — Gen8x](https://gen8x.com/tools/code-complexity-analyzer.html) · complejidad cognitiva, anidamiento, *guard clauses*.
15. [python-refactoring-skills — GitHub](https://github.com/l-mb/python-refactoring-skills/blob/main/skills/README.md) · mapa de herramientas de refactorización y cobertura/mutación.
16. [Best Python Profilers for Real Workloads in 2026 — DocodeHere](https://docodehere.com/editors-and-ai-coding/best-python-profilers/) · cProfile, line_profiler, py-spy, memory_profiler.
17. [cProfile vs py-spy vs Scalene — BSWEN](https://docs.bswen.com/blog/2026-11-06-python-profiling-cprofile-vs-py-spy-vs-scalene/) · lectura de `tottime`/`cumtime`, muestreo, memray.
18. [Scalene — GitHub](https://github.com/plasma-umass/scalene) · CPU Python/nativa, memoria, copias, `pytest --scalene`.
19. [Documentation and Readability — Kempner Institute Computing Handbook](https://handbook.eng.kempnerinstitute.harvard.edu/s2_swe_for_research/documentation_and_readibility.html) · PEP 257, tipos, comentarios del porqué, Sphinx/MkDocs, doctest.
20. [Writing Python Docstrings Effectively — Josh Finnie](https://www.joshfinnie.com/blog/2026-03-06-writing-python-docstrings-effectively/) · Google/NumPy/reST, interrogate, pydoclint, modo imperativo.
21. [Documentation — CS Capstone Handbook](https://capstone.alexulbrich.com/guides/documentation/) · README, docstrings, JSDoc/TypeDoc/OpenAPI, documentación en la misma PR, «última revisión».
22. [Clean Code SOLID Principles — Smaple](https://smaple.tr/en/blog/clean-code-solid-prensipleri-en) · SOLID, KISS, YAGNI, olores y patrones de refactor.
23. [Programming Principles: DRY, KISS, SOLID, YAGNI — Hamid Mosalla](https://hamidmosalla.com/2024/02/10/programming-principles-dry-kiss-solid-yagni-and-more/) · regla de tres, Boy Scout Rule, refactor en verde.
24. [Software Design Principles — Kempner Institute Computing Handbook](https://handbook.eng.kempnerinstitute.harvard.edu/s2_swe_for_research/software_design_principles.html) · Fowler, tests como red de seguridad, DIP.
25. [JavaScript Code Quality Best Practices — Sekin](https://sekin.in/javascript-code-quality-the-layered-setup-that-actually-holds-up/) · ESLint/Prettier/Biome, separación de responsabilidades, CI.
26. [More on How JSDoc Saved the Day: ESLint Enters the Chat — Atomic Object](https://spin.atomicobject.com/jsdoc-eslint/) · `eslint-plugin-jsdoc`, `jsconfig.json`, `@ts-check`.
27. [TypeScript Code Quality 2026 — Sekin](https://sekin.in/typescript-code-quality/) · `strict`, `noUncheckedIndexedAccess`, reglas type-aware.
28. [Deciphering JavaScript Checkers — Codacy / DEV Community](https://dev.to/codacy/deciphering-javascript-checkers-know-why-and-when-you-might-use-them-4nnc) · ESLint v10 flat config, Biome, Oxlint, reglas de seguridad.

---

## 8. Límites de esta investigación

Revisión documental dirigida, no evaluación comparativa ejecutada en este repositorio: **no se instalaron herramientas ni se corrieron perfiles o Lighthouse aquí**. Las cifras de SIF citadas proceden de archivos del repositorio y de notas previas con medición propia; los umbrales y prestaciones de herramientas externas provienen de sus fuentes y no se verificaron en el entorno de SIF. Antes de fijar presupuestos en CI conviene una corrida base de 3 mediciones sobre el artefacto real para no poner umbrales irreales.
