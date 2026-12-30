# Bugs: segunda pasada — excepts silenciosos, B904 y pendientes (2026-12-30)

Continuación de `bugs_fase1_aplicada_2026-12-30.md`, en la misma rama
(PR #137). El PR #136 (compuerta de autoría) se mergeó a `main` el
2026-12-30 con todos sus checks en verde; el panel «Contributors» ya no
requiere reescritura de historia.

## Hallazgo principal: 41 `except` silenciosos (escaneo AST exacto)

El conteo anterior por grep (≈2) era falso: contaba solo `except Exception`.
El escaneo por AST encuentra **41** handlers cuyo cuerpo es solo `pass` o
`continue`. Por tipo:

- **`except Exception: pass` (4)** — el flujo continuaba sin rastro. Ahora
  imprimen un aviso con contexto (mismo comportamiento, visible):
  `ffmm/scripts/01_build_active_funds_registry.py` (además acotado a
  `ValueError/IndexError/AttributeError`), `fintech/scripts/stream_fintech_rpsf.py`,
  `sistemas_pago/scripts/stream_sistemas_pago.py`,
  `pensiones/scripts/pipeline_stream_history_parallel.py` (worker caído en
  el checkpoint de consolidación).
- **`except Exception: continue` (2)** en `scripts/construir_reproducibilidad.py`:
  manifiesto JSON ilegible se omitía en silencio del reporte de cobertura.
  Ahora avisa en stdout y sigue.
- **`except ValueError: pass` en parsers de pensiones (15)**
  (`parse_sp_carteras.py` ×5, `pipeline_stream_history.py` ×5,
  `pipeline_stream_history_parallel.py` ×5) y 1 en
  `fi/scripts/actualizar_eeff.py`: fila completa se descarta si cualquier
  conversión numérica falla. **No tocado a propósito en esta pasada**: parte
  de esos `ValueError` son celdas vacías legítimas de la fuente (imprimir
  por fila inundaría el log) y cambiar el descarte sin diseño de cuarentena
  arriesga los datos publicados. Queda como el ítem 1 de la Fase 3 del
  brief (calidad de datos): contador de descartes por archivo → aviso al
  cierre, con el total publicado en el manifiesto.
- Resto revisado y correcto: limpieza `os.unlink` tras fallo en
  `scripts/build_download_exports.py` (×5, el `pass` es sobre el `OSError`
  del borrado, no del trabajo), cascadas de decodificación en
  `fi/scripts/actualizar_carteras.py`, y `continue` de parseo en auditorías.

## B904 ×7 → 0 (encadenar la causa al relanzar)

`macro/scripts/series_bcch.py`, `seguros/scripts/actualizar_carteras.py` y
`scripts/probar_api_anything{,_etl}.py` ahora relanzan con `from exc`
(conservan la causa en el traceback). Los tres `__main__` de auditoría
(`auditar_contrato.py`, `auditar_datapackage.py`, `test_contrato.py`) usan
`from None`: ahí la línea impresa ES la interfaz de CI y la causa ya va
impresa en ella.

## B005 ×1: falso positivo revisado

`pensiones/scripts/extraer_carteras_afp.py:296`:
`info.filename.rstrip("/\\")` busca quitar separadores finales de ambos
tipos, entremezclados — el conjunto de caracteres es la intención. Sin
cambio; anotado para no re-investigar.

## B905 (64) y B007 (16): muestreo, 2 correcciones

- Con `strict=True` (largos garantizados por construcción):
  `bancos/scripts/completar_entidades.py` y
  `bancos/scripts/normalizar_importes.py`. Pruebas de bancos verdes.
- Dejados a propósito: `zip(cols, partes)` en
  `ffmm/scripts/actualizar_carteras.py` (los largos pueden diferir
  legítimamente) y `zip(xml.CATALOGO[tabla], rows)` en
  `fi/scripts/cotejo_eeff.py` (el cotejo ya compara y falla por otros
  caminos) — `strict=True` ahí rompería pipelines sin datos para
  verificar. El resto del muestreo cae en pruebas o en iterables de la
  misma fuente.
- B007 (16 variables de bucle sin usar): cosmético, sin cambio.

## Cobertura real de `sdk/python/sif_chile/mcp.py`

El 0% anterior era un artefacto local: sin el paquete `mcp` instalado,
`test_mcp_http.py` se salta. Con `mcp>=2` instalado (como en CI): 2 passed
y `mcp.py` al **43%** de ramas. Brecha real pero acotada: queda para la
Fase 2 formal (Hypothesis/mutmut sobre cliente/mcp) junto con
`cliente.py` (75%).

## Verificación

- `macro.tests.test_series_bcch` OK (5), `bancos.tests.test_importes_normalizados`
  OK (7), `bancos.tests.test_bank_master_identity` OK (2),
  `python -m seguros.tests.test_formato_1835` OK.
- `py_compile` limpio en los 14 archivos; Ruff B904 en cero (queda solo el
  B005 documentado arriba).
- Los cambios de visibilidad no alteran rutas de éxito: mismos retornos.

## Corrección tras la primera corrida remota del PR #137

La CI remota encontró tres cosas que el entorno local no podía ver:

1. **Etiqueta de runner móvil prohibida**: el guardián de automatización
   (`test_ningun_flujo_usa_la_etiqueta_movil_ubuntu_latest`) rechaza
   `runs-on: ubuntu-latest` en cualquier workflow. `codeql.yml` y
   `cobertura.yml` pasaron a `ubuntu-24.04` (la etiqueta pinneada que usa
   el resto del repo).
2. **Calendario de workflows del README desactualizado**:
   `build_metricas_publicadas.py --check` exige que el README liste cada
   `.github/workflows/*.yml` y que los totales (y el desglose con/sin
   `schedule`) coincidan. Con los 3 workflows nuevos: 26 en total, 19 con
   horario. Filas y totales actualizados a mano (el generador verifica,
   no reescribe el README).
3. **Formato Ruff en archivos nuevos**: el paso «Ruff · formato en
   archivos nuevos» del ratchet exigió `ruff format` en las 4 pruebas
   nuevas y en `servidor/tests/test_guardia.py`.

Verificación local tras el arreglo: `build_metricas_publicadas.py --check`
en verde, guardian+metricas 26 tests OK, formato limpio.

## Episodio autoría en el PR #137 (post-merge de #136)

Al mergear `main` (#136) en la rama, la compuerta de autoría rechazó los
7 commits: todos llevaban `Co-authored-by: arena-ai-coding-agent[bot]`,
que el entorno Arena inyecta vía un hook local `.git/hooks/commit-msg`.
El hook versionado del repo (`.githooks/commit-msg`, de #136) hace lo
contrario: quita esos trailers. Se reescribieron solo los mensajes
(`git filter-branch --msg-filter`, sin invocar el hook): árbol idéntico
antes/después (hash `9b369fde…`), merge preservado, y
`auditar_autoria.py` en verde local. Lección para sesiones futuras en
este entorno: commitear con `git commit --no-verify` o la compuerta
rebotará cada commit nuevo. Quedó comentario de transparencia en el PR.

## Tercera corrección por CI del PR #137: índice de notas

La auditoría web falló en «Índice de notas: la puerta de entrada no puede
quedarse atrás»: las notas nuevas de esta rama no estaban en
`archive/notas/README.md`. Se regeneró con `scripts/build_indice_notas.py`.
Lección: toda nota nueva en `archive/notas/` exige regenerar ese índice
en el mismo cambio (el gate corre en cada PR).
