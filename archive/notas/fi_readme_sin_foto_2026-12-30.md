# FI: el README sin foto fechada (2026-12-30)

**Motivo:** aplica la decisión (b) de
[`investigacion_peso_documental_2026-12-30.md`](investigacion_peso_documental_2026-12-30.md):
las cifras con fecha viven en artefactos generados, no en la prosa de área.

## Qué cambió

`fi/README.md` conserva reglas, flujos y comandos; el estado vigente se lee
de los artefactos que cada corrida regenera:

- EEFF: `manifest.json` de `fi_balance/` y `fi_resultados/` (períodos, archivos,
  total, `updated_at`), `fi_eeff_control.json` (sondeados sin datos y parciales
  con piso) y `python -m fi.scripts.auditar_eeff`.
- Pactos: su `manifest.json` y `pactos/historico_control.json` (huellas por
  cierre; `periodos_sondeados`).

Salieron de la prosa los conteos «al 2026-12-20» (cierres publicados, filas,
RUN con/sin estados, parciales por período) y la cautela de pactos que nombraba
cierres concretos: ahora es móvil y por posición («los dos cierres
trimestrales más recientes»), así no requiere edición al publicarse un
trimestre. La revisión de cobertura 2026-10-01 quedó como puntero a su
evidencia congelada (esta carpeta y su JSON), conservando solo sus conclusiones
que son reglas: no hay enlace FIEF recuperable cambiando tipo/vigencia, el
extractor usa `vig=NV` según padrón, y fecha vacía o liquidación no prueban
exención de reportar.

No se tocó: datos, manifiestos, scripts ni la explicación de «Validación antes
de publicar», cuyos hitos fechados son el *porqué* de las reglas y envejecen
como decisiones, no como foto.

## Decisiones diferidas de la investigación, y por qué

- **(a) Poda anual del archivo:** requiere un dueño y una fecha futura; hasta
  que existan, el archivo congelado + índice generado basta y no se inventa un
  proceso sin responsable.
- **(c) Pydoclint sobre toda la API pública:** ampliar hoy el trinquete
  crearía deuda mecánica de docstrings sin tocar código; la regla proporcional
  recién adoptada (completo en API, una línea en helpers) se aplica al tocar
  cada archivo. Se revisa cuando un cambio toque esa superficie en bloque.
