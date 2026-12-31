# Cotejo de agregados: de una diferencia de 11 % a una moneda que faltaba convertir

**Motivo:** tenemos filas desagregadas (instrumento por instrumento, cuenta por cuenta) y la CMF publica de vez en cuando el mismo fenómeno ya sumado. Ese total es un ancla externa gratis: sirve para saber si nuestra suma calza y, cuando no calza, para saber cuánto y dónde.

**Qué se construyó:** el documento `docs/reproducibilidad/monedas.md` —la unidad de cada monto, dónde está declarada su moneda y cómo se pasa a pesos—, su inventario verificado (`scripts/auditar_monedas.py`), un registro de anclas declaradas a mano (`docs/reproducibilidad/agregados_cmf.csv`), un motor que recalcula cada ancla sobre los Parquet publicados y la compara con su tolerancia (`scripts/cotejar_agregados.py`), y dos artefactos regenerables (`docs/reproducibilidad/cotejo_agregados.csv` y `.md`). Flujo mensual: `.github/workflows/cotejo_agregados.yml`.

**Qué se encontró:** el total de la industria de fondos mutuos estaba **11,3 % abajo** de lo publicado, y la causa era una sola: los fondos en dólares. Sus montos vienen en miles de dólares —así lo declara el diccionario del proyecto— y al sumarlos junto con los fondos en pesos quedaban contados como si fueran pesos. Convertidos, el total calza a **0,06 %**.

## La primera ancla, y la primera diferencia

Fuente: *Estadísticas Comentadas — Fondos Mutuos en Chile 2025* (CMF, 31-12-2025). Dice, con todas sus letras, que a **junio de 2025** la industria totalizó **inversiones por $86.437 miles de millones**.

Nuestra suma de `ffmm_cartera_nacional` + `ffmm_cartera_extranjera` para 2025-06 dio **$76.628 miles de millones**: **−11,35 %**. La misma brecha aparecía contra un segundo publicador: el patrimonio de la AFM es $90.393 en diciembre de 2025 y nuestro activo neto, $79.458 (−12,1 %).

## La causa: dos monedas sumadas como si fueran una

`valorizacion_miles_mf` está, dice el diccionario publicado, «en miles de la moneda funcional del fondo». Y en el registro hay dos monedas: `$$` (pesos) y `PROM` (dólar, según la codificación SEIL). Los 84 fondos en dólares —money market en dólares, no montos menores— suman **10,55** en las unidades del archivo. Contados como pesos aportan eso: diez mil millones y medio. Contados en pesos de verdad son **10,55 × 935,74 ≈ 9.870**, y la diferencia que faltaba era **9.809**. No es una coincidencia de orden de magnitud: es el mismo número. La conversión exacta suma 9.860 a nuestro total y lo deja en +0,06 % del publicado.

El caso que lo dejó a la vista, y que se puede verificar a mano en la tabla 3 del informe:

| AGF | celda publicada (miles de millones) | nuestro, sin convertir | el fondo en dólares que explica el resto |
|---|---:|---:|---|
| Banchile | 9.191 | 7.217,1 | *Corporate Dollar* (2,1 en la cartera; 2,1 × 935,74 ≈ 1.981) |
| Santander | 6.432 | 4.900,5 | *Money Market Dólar* (1,6 → 1.537) |
| BCI | 4.567 | 3.584,4 | *Dólar Cash* (1,1 → 986) |

Y no era solo el total: por tipo de fondo, los que calzaban al decimal (deuda ≤365 días, deuda mediano y largo plazo, dirigido a inversionistas calificados) eran los que no tienen tramo en dólares; los que fallaban eran deuda ≤90 días y libre inversión, que es donde están esos fondos.

**Corregido**, con el dólar observado del cierre del período (`macro_dolar_observado`, ya publicado en el proyecto):

| Ancla | Publicado | Antes | Ahora |
|---|---:|---:|---:|
| Industria, inversiones 2025-06 | 86.437 | 76.628 (−11,35 %) | **86.488 (+0,06 %)** |
| Banchile | 20.469 | 17.694 (−13,56 %) | **20.477 (+0,04 %)** |
| BancoEstado | 7.548 | 7.499 (−0,65 %) | **7.549 (+0,01 %)** |
| BCI | 10.385 | 8.999 (−13,34 %) | **10.388 (+0,03 %)** |

La conversión quedó en el motor (`_SQL_CARTERA_EN_PESOS` en `scripts/cotejar_agregados.py`), no en una nota al pie: cualquier ancla nueva de montos se calcula ya en pesos. La tasa es la del cierre del período; con el promedio del mes el total queda −0,04 % en vez de +0,06 %, o sea que la elección no cambia la conclusión.

## Lo que este hallazgo no es

No es un error de los datos publicados. La cartera está bien extraída y su unidad está declarada en el diccionario; el que sumaba monedas distintas era el cotejo, y antes que él, cualquiera que sumara esa columna entre fondos sin mirar la moneda. Las consultas sugeridas del sitio no lo hacen: la de fondos de inversión agrupa por `moneda_funcional`. Vale la pena, eso sí, que la ficha de `ffmm_cartera_nacional` y `ffmm_cartera_extranjera` diga en la descripción del objeto lo que hoy solo dice el diccionario de la columna: que para sumar entre fondos hay que convertir.

## Lo que se descartó antes de llegar ahí

Estas comprobaciones se hicieron y no explicaban la diferencia; quedan escritas para no repetirlas:

1. **Unidad de la cartera en pesos.** El Fondo Mutuo Conveniencia BancoEstado a septiembre de 2022 suma **$1.170.805 millones** en nuestra cartera, exactamente lo que publica el informe de clasificación de esa fecha, y nuestra suma de `pct_activo_fondo` para ese fondo es **99,5 %**, el mismo «99,5 % del activo total» que declara ese informe.
2. **Filas perdidas por fondo.** `sum(pct_activo_fondo)` da ~99 % en casi todos los fondos; los que quedan abajo son chicos (el faltante estimado de todos ellos, a junio de 2025, es ~$106 de $76.628).
3. **Fondos faltantes.** A junio de 2025 el registro tiene 489 fondos vigentes y la cartera cubre 478; los 11 sin cartera tienen `fecha_termino` en 2025-06. Los conteos calzan con la fuente: 478 fondos contra 476 (+0,42 %) y 23 AGF contra 22 (+4,55 %).
4. **Cartera contra estados financieros.** Donde tenemos ambos (2025-12), la cartera ($79.713) y los activos financieros del ESF ($79.918) difieren 0,26 %.
5. **Duplicados exactos.** La cartera trae filas idénticas (en 2025-06, 10 % de las filas, 9 % del monto) y la auditoría anterior las había dejado como pregunta abierta: «no se puede decidir si son lotes distintos o repetición». Acá se decide con el campo que trae el propio archivo. El Fondo Mutuo Banchile Capital Financiero (run 8026) trae hasta 22 copias de una misma fila del PDBC `BNPDBC020725`, de 9.948 millones de pesos cada una, y cada copia aporta su 0,236 % de `pct_activo_fondo`: con las copias, la suma del campo por fondo da **99,9 %** del activo; sin ellas, **25,1 %**. Son lotes distintos comprados por montos iguales, no un error de la extracción. Quitar las repeticiones recortaría la cartera de Banchile en un 33 % ese mes (de $17.694 a $11.800 miles de millones).
6. **Composición.** La participación por AGF coincide con la de la industria a décimas de punto (septiembre de 2026: Banchile 22,3 % contra 21,9 % de la AFM; Santander 18,0 contra 17,9; BCI 12,0 contra 12,5). Un universo incompleto se habría movido mucho más.

## La marca que no era la administradora

Quedaba una fila que no calzaba de ninguna manera: «Security» vale $3.355 en la tabla de la CMF y nuestra AGF Security suma $94. No era un faltante de datos sino un desacuerdo de perímetro, y el perímetro es la **marca comercial**, no la razón social: los fondos de marca Security los administra Bice desde que la AGF Security entró en liquidación. Nuestro registro los atribuye —correctamente— a Bice.

Buscando el texto en el nombre del fondo además de en la razón social, la fila se reproduce: **$3.326 contra $3.355, −0,88 %** (marca Security bajo Bice, $3.231, más los $94 de la AGF Security que sigue con cartera). El ancla queda como `aproximada`, con la heurística declarada: si la marca cambia de dueño, deja de calzar y conviene volver a mirarla. De paso, la fila «Bice» del informe también sube con la conversión ($5.553 nuestros contra $5.500 suyos, +1,0 %), lo que confirma que no nos faltaban fondos de Bice: los teníamos, con otro nombre.

## Las otras dos industrias

Con la regla de conversión escrita, el cotejo se extendió a las industrias que faltaban. Las dos
aparecieron en la serie de Estadísticas Comentadas de la CMF, ambas con datos a marzo de 2026:

**Fondos de inversión** (informe de octubre de 2026). Publica 47 administradoras con fondos
vigentes, 902 fondos reportados y, en el texto, **inversiones por $40.639 miles de millones**.
Nuestro cálculo, con la moneda convertida, da **39.814 (−2,0 %)**, 896 fondos (−0,7 %) y 47
administradoras exactas. Costó dos hallazgos antes de cuadrar:

- **`contexto`.** `fi_balance` trae en el mismo período el saldo actual y el comparativo al cierre
  del año anterior. Sumando todo, el activo de la industria se ve 77 % más grande; filtrando
  `contexto = 'PeriodoActual'`, el activo convertido queda en 41.667 contra los ~41.800 del gráfico
  que publica la CMF. Es la misma familia de error que la moneda: nada falla, y el número es
  creíble.
- **La administradora es el RUT.** Las 47 AGF aparecen escritas de 71 maneras distintas. Contando
  nombres, el ancla daba +51 %; contando RUT, calza exacta.

**Seguros** (mismo mes). El informe dice que la industria «supera los 81,7 mil millones de dólares
en inversiones», con 32 compañías generales y 32 de vida. Nuestra suma del control de inversiones
son $78.706 miles de millones, que al dólar del cierre son **84,49 mil millones de dólares
(+3,4 %)**, y 63 compañías (−1,6 %, la que no reportó ese cierre). Acá la conversión va al revés:
la fuente publica en dólares y nosotros tenemos pesos.

El registro quedó con **16 anclas de tres industrias y dos publicadores** (CMF y AFM), todas
calzando.

## La causa se repite en otra fuente y en otra fecha

Una explicación que solo sirve para el número que la motivó no es una explicación. Se buscaron las
mismas cifras en otro lugar:

- **Composición por tipo de fondo (jun-2025, CMF).** El informe dice que la deuda es el 64,9 % de
  las inversiones y la libre inversión el 28,4 %. Nuestro cálculo convertido da **64,91 % y 28,52 %**.
  Sin convertir habría dado 66,7 % y 26,3 %: el error de moneda no solo movía el total, también
  movía la mezcla, porque los fondos en dólares son casi todos de libre inversión.
- **Inversiones al cierre de diciembre de 2025 (AFM, otra fuente).** La AFM publica el patrimonio
  efectivamente invertido en **89.515,5 miles de millones**; nuestra cartera convertida da
  **89.200,2 (−0,35 %)**. Sin convertir quedaba en 79.713, la misma brecha de 11 % que en junio.
- **Patrimonio al cierre de diciembre de 2025 (AFM y ESF).** El patrimonio efectivo promedio de la
  AFM es **90.392,5** y nuestro activo neto atribuible a los partícipes, convertido, **89.076,6
  (−1,46 %)**. Antes de convertir la diferencia era −12,1 %. Acá la tabla es otra —el estado de
  situación financiera, no la cartera— y la moneda vuelve a estar en la columna `moneda` de cada
  fila: la misma lección, en otro lugar del proyecto. Queda declarada como ancla `aproximada` porque
  la AFM publica un promedio mensual y nuestro ESF es una foto al cierre.

Son cuatro anclas nuevas (dos de composición, dos de la AFM) y las once del registro calzan.

## El documento que faltaba: la moneda de los montos

La lección no servía si quedaba en esta nota. Quedó en `docs/reproducibilidad/monedas.md`, con un
inventario que se regenera y una guardia que falla. Lo que el inventario dejó a la vista:

- **Dieciséis objetos con moneda variable y veintinueve con unidad fija.** Los casos con moneda
  variable son los que importan: `ffmm_balance` y `ffmm_resultados` (columna `moneda` por fila),
  `fi_balance` y `fi_resultados` (USD, CLP, EUR), las carteras de fondos mutuos y de fondos de
  inversión (moneda funcional en el registro de cada industria) y las carteras de seguros.
- **En seguros la trampa es la inversa.** `moneda` dice en qué moneda está emitido el instrumento y
  el monto ya está en pesos: convertir `valor_razonable_m_clp` por `moneda` sería el error opuesto.
  Solo las columnas sin sufijo (`monto`, `_monto`) van en la moneda de la fila. Aparecen divisas de
  medio mundo (GBP, MXN, BRL, COP, PEN, CAD, KRW…) y también dos códigos que no son de nadie (`YY`,
  `DA`), listados para que alguien los mire en el archivo original.
- **Fondos de inversión tiene el mismo problema que los mutuos, en chico:** 2,6 en PROM que son
  ~2.400 millones de pesos, y un fondo en pesos colombianos.
- **Un hueco de publicación.** La moneda funcional del fondo mutuo no está publicada en
  `ffmm_maestro`: la usamos desde el registro interno. Quien sume `ffmm_cartera_nacional` con el
  catálogo publicado no puede saber cuál de los 94 fondos en dólares está sumando. Conviene
  publicarla como columna del registro (o al menos documentarla en la ficha del objeto).

La guardia también atrapó un error real mientras se escribía: la métrica de patrimonio apuntaba a
una cuenta mal escrita (`...Participipes`) y devolvía **0**. El cotejo ahora trata un cero donde la
fuente publica un positivo como consulta rota, no como diferencia de −100 %.

## Lo que queda abierto

- **Doce meses en vez de un punto.** Con una serie (BEST+, clave gratuita) se puede ver si el 0,06 % residual es estable o si se mueve con el tipo de cambio, y si conviene convertir con la tasa de cierre o con el promedio del período.
- **Bancos.** Es la única industria grande que queda sin ancla: `bancos_cmf_lineas` está publicado desde 2022-01 y la CMF entrega el total de activos y colocaciones por su cuenta, así que la comparación es del mismo tipo. Ahí los montos están en pesos (`importe_clp`), de modo que la dificultad será otra: el perímetro de los códigos de línea, no la moneda.
- **La tabla 3 completa como ancla.** Hoy la desagregación por AGF y tipo de fondo es evidencia transcrita a mano (`agregados_cmf_ffmm_tabla3_2025-06.csv`); convertirla en métrica por tipo haría que el informe muestre, celda por celda, dónde se abre una diferencia nueva.

## Lo que este cotejo no dice

- No certifica calidad. Un ancla que calza muestra que dos caminos independientes llegan al mismo número para ese período; no prueba que el número signifique lo que creemos.
- No convierte por nosotros en la web: el dato publicado sigue en la moneda del fondo, que es como lo informa la fuente. Convertir es una decisión del análisis y ahora está explícita en el cotejo.

## Cómo se sigue

1. Agregar anclas de seguros y fondos de inversión con los informes ya publicados (ambos están en la serie de Estadísticas Comentadas) y repetir el ejercicio: primero por tipo de fondo, que es lo que localiza la causa.
2. Sumar una ancla por mes a medida que salgan los informes; el registro crece sin tocar el código mientras la métrica exista.
3. Si aparece una diferencia nueva, el orden que funcionó: total → por tipo de fondo → por AGF → fondo por fondo.

El registro y el informe quedan en `docs/reproducibilidad/`; el método corto, en `scripts/cotejar_agregados.py`.
