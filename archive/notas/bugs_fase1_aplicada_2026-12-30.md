# Bugs Fase 1 aplicada: forzado, mutación y correcciones (2026-12-30)

Evidencia de la ejecución de la §9 Fase 1 de
`investigacion_deteccion_correccion_bugs_2026-12-30.md` (misma rama que la
fase de calidad; sin push ni merge hasta decisión del usuario).

## Forzado adversarial de `servidor/guardia.py`

- Hypothesis (instalado solo en el entorno de herramientas local): 250
  ejemplos `st.text(max_size=160)` + 16 casos hostiles fijos (surrogados,
  NUL, comillas/paréntesis sin cerrar, SELECT repetido gigante). Cero
  excepciones; `validar` siempre devolvió `(bool, str)`.
- Mutación manual en el repo (archivo restaurado byte a byte tras cada
  mutante; base 63 pruebas verdes): murieron desactivar `TABLE_FUNCTION`,
  aceptar relaciones desconocidas, `or→and` en catálogo/esquema, invertir
  `SHOW_PERMITIDOS` y quitar el chequeo `at_clause`. **Sobrevivió** cambiar
  el `or` de prohibidas/lista blanca a `and`.
- La regresión nueva `test_funcion_real_fuera_de_la_lista_blanca_inyectada`
  (usa una `GuardiaAST` con lista blanca acotada `{"abs", "count"}` y pide
  `sqrt(4)`) mata ese mutante: con el mutante aplicado falla solo ella
  (63 verdes, 1 roja); sin mutante, 64/64 verdes.

## Correcciones (con regresión el mismo cambio)

| Archivo | Corrección | Regresión |
|---|---|---|
| `scripts/audit_automatizacion.py` | `def` en vez de lambda `canon_de` (×2); `find_spec` en vez de import-atado-a-variable; `linea` en vez de `l` | suite existente `scripts.test_audit_automatizacion` verde |
| `scripts/build_estado_claves.py` | `_es_medida` extraída del cierre en `construir()` a función de módulo con ligadura explícita | `scripts/test_build_estado_claves.py` (nuevo) |
| `scripts/normalizar_vocabulario.py` | ligadura explícita `etiqueta=`/`nuevo=` en lambdas de bucles; retirado de la rama muerta B023 `nodo_sector`/`patron` | `scripts/test_normalizar_vocabulario.py` (nuevo) |
| `seguros/scripts/diccionario_1835.py` | ligadura `nuevo=nuevo` en `_actualiza_diccionario_web`; `%` → f-strings en `_columna_js` y patrón de columnas | `scripts/test_diccionario_1835_web.py` (nuevo) |
| `pipelines/manual/ingest_manual_notes.py` | `except:` desnudo → `except Exception:` | `scripts/test_ingest_manual.py` (nuevo) |
| `scripts/enmascarar_identificadores.py` | B008: `tipo=None` y `pa.string()` interno como default | humo local + `--check` de los generadores vecinos |

Las cuatro pruebas nuevas quedaron registradas en el job de pruebas de
`web_audit.yml` y en su lista de paths de push.

## Verificación (todo local, 2026-12-30)

- servidor + sdk: **144 passed, 2 skipped** (antes 143: entra la regresión
  del mutante M2).
- Pruebas nuevas: 10/10 verdes. `scripts.test_audit_automatizacion` verde.
- Modos `--check` de solo lectura verdes: `audit_automatizacion.py` (91
  tablas, 0 problemas), `build_estado_claves.py --check`,
  `diccionario_1835.py --check` («Diccionarios al día», 14 vistas).
- Ruff limpio en los 6 archivos corregidos y los 5 de prueba tocados;
  pydoclint (short-exempt) limpio; YAML de los 3 workflows válido;
  `git diff --check` limpio.

## CI nueva de la Fase 1

- `.github/workflows/codeql.yml`: CodeQL v4, suite por defecto, Python +
  JavaScript/TypeScript, push/PR a main + semanal. **Modo aviso**: sin
  protección de rama; triaje humano en la pestaña Security.
- `.github/workflows/cobertura.yml`: cobertura de ramas de servidor + SDK
  (solo producción), informe en el resumen de la corrida y XML como
  artefacto, sin umbral. Línea base producción: guardia 95%, agente 92%,
  app 82%, sdk/guardia 82%, cliente 75% (TOTAL 77%).

## Decisión pandas

`requirements.txt`: `pandas>=2.2,<4` → **`pandas>=2.2,<3`**, con el motivo
escrito junto a la línea (pandas 3.0 vuelve la asignación encadenada un
no-op silencioso). Los flujos ya fijan `pandas==2.2.3`; subir el tope exige
probar antes la actualización.

## No hecho a propósito

- Sin push de la rama y sin merge del PR #136: decisiones pendientes del
  usuario (ver `contributors_solo_perfil_verificacion_2026-12-30.md`).
- BLE001 (90 `except Exception` ciegos) queda informativo, no activado.
- Sin umbral de cobertura ni bloqueo de CodeQL todavía: primero observar
  la señal (Fase 2 del brief: Hypothesis/mutmut formales, calidad de datos).
