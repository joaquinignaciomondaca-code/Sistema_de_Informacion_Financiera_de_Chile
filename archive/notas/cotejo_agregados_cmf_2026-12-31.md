# Cotejo de agregados: cuando la CMF publica el total que nosotros sumamos

**Motivo:** tenemos filas desagregadas (instrumento por instrumento, cuenta por cuenta) y la CMF publica de vez en cuando el mismo fenómeno ya sumado. Ese total es un ancla externa gratis: sirve para saber si nuestra suma calza y, cuando no calza, para saber cuánto y dónde.

**Qué se construyó:** un registro de anclas declaradas a mano (`docs/reproducibilidad/agregados_cmf.csv`), un motor que recalcula cada ancla sobre los Parquet publicados y la compara con su tolerancia (`scripts/cotejar_agregados.py`), y dos artefactos regenerables (`docs/reproducibilidad/cotejo_agregados.csv` y `.md`).

## La primera ancla, y la primera diferencia

Fuente: *Estadísticas Comentadas — Fondos Mutuos en Chile 2025* (CMF, 31-12-2025), el mismo informe del que ya citamos la serie. Dice, con todas sus letras, que a **junio de 2025** la industria totalizó **inversiones por $86.437 miles de millones**.

Nuestra suma de `ffmm_cartera_nacional` + `ffmm_cartera_extranjera` para 2025-06 es **$76.628 miles de millones**: **−11,35 %**.

No es ruido: el mismo nivel aparece contra un segundo publicador independiente. La Asociación de Fondos Mutuos informa patrimonio por $84.243 miles de millones en mayo de 2025 y $90.393 en diciembre de 2025; nuestro patrimonio (activo neto del `ffmm_balance`) es $79.458 en diciembre de 2025, un −12,1 %.

Y no es uniforme entre administradoras: con la tabla 3 del mismo informe —montos por AGF y tipo de fondo— BancoEstado calza (−0,65 %) mientras Banchile (−13,56 %) y BCI (−13,34 %) no. Que una calce y otras no descarta un factor de escala global (unidad equivocada, conversión de moneda) y apunta a perímetro de la fuente o a filas perdidas en fondos específicos.

## Lo que ya se descartó (para no volver a mirarlo)

Estas comprobaciones están hechas y no explican la diferencia:

1. **Unidad.** `valorizacion_miles_mf` está en miles de pesos. Prueba independiente: el Fondo Mutuo Conveniencia BancoEstado a septiembre de 2022 suma **$1.170.805 millones** en nuestra cartera, exactamente el monto que publica el informe de clasificación de esa fecha, y nuestra suma de `pct_activo_fondo` para ese fondo es **99,5 %**, el mismo «99,5 % del activo total» que declara ese informe. La unidad y la completitud por fondo están bien.
2. **Filas perdidas por fondo.** Para cada fondo, `sum(pct_activo_fondo)` da ~99 %: nuestras filas cubren el activo del fondo que reportamos. Los fondos con la suma baja son chicos (el faltante estimado de todos ellos, a junio de 2025, es ~$106 de $76.628).
3. **Fondos faltantes.** A junio de 2025 el registro tiene 489 fondos vigentes y la cartera cubre 478. Los 11 que no reportan tienen `fecha_termino` en 2025-06: se liquidaron ese mes y ya no enviaban cartera. Los conteos calzan con la fuente: 478 fondos contra los 476 que declara el informe (+0,42 %) y 23 AGF contra 22 (+4,55 %).
4. **Cartera contra estados financieros.** Donde tenemos ambos (2025-12), la suma de cartera ($79.713) y los activos financieros del ESF ($79.918) difieren 0,26 %. Las dos fuentes internas se sostienen entre sí; el desacuerdo es con el agregado publicado.
5. **Duplicados exactos.** La cartera trae filas idénticas (en 2025-06, 10 % de las filas, 9 % del monto) y la auditoría anterior las había dejado como pregunta abierta: «no se puede decidir si son lotes distintos o repetición». Acá se decide con el campo que trae el propio archivo. El Fondo Mutuo Banchile Capital Financiero (run 8026) trae hasta 22 copias de una misma fila del PDBC `BNPDBC020725`, de 9.948 millones de pesos cada una, y cada copia aporta su 0,236 % de `pct_activo_fondo`: con las copias, la suma del campo por fondo da **99,9 %** del activo; sin ellas, **25,1 %**. Son lotes distintos comprados por montos iguales, no un error de la extracción, y la suma correcta los incluye. Quitar las repeticiones recortaría la cartera de Banchile en un 33 % ese mes (de $17.694 a $11.800 miles de millones).

## La diferencia es proporcional, no de composición

Dos comprobaciones más, con los datos que ya tenemos:

- **La participación por administradora coincide con la de la industria.** A septiembre de 2026 nuestra cartera da Banchile 22,3 %, Santander 18,0 %, BCI 12,0 % y BancoEstado 9,3 % del total; el informe mensual de la AFM, para el mismo mes, publica 21,9 %, 17,9 %, 12,5 % y 8,8 %. Son diferencias de décimas de punto. Si faltara un fondo grande —la explicación más cómoda— las participaciones se moverían mucho más que eso.
- **El nivel está abajo por un factor parecido en todo el período, no en un mes suelto.** Contra el agregado de la CMF: −11,3 % en junio de 2025. Contra el patrimonio de la industria que publica la AFM (difundido en prensa): −12,1 % en diciembre de 2025 y −10,1 % en septiembre de 2026, con nuestra suma mensual creciendo de $79.713 a $92.196 miles de millones en ese lapso.

Composición que calza con nivel que no calza apunta a una diferencia **uniforme de valorización o de perímetro monetario**, no a filas perdidas ni a fondos ausentes. Es exactamente el tipo de diferencia que un control interno no puede ver: nuestras dos fuentes internas se sostienen entre sí y las dos están, a la vez, 11 % abajo del número publicado.

## Hipótesis que quedan abiertas

- **Perímetro del agregado publicado.** El informe puede sumar «inversiones» con un criterio más amplio que la cartera mensual (por ejemplo, incluyendo efectivo, cuentas por cobrar y otras inversiones que en el ESF están fuera de los activos financieros). No alcanza a explicar 11 %: en 2025-12 el efectivo, las cuentas por cobrar y los otros activos suman unos $410 miles de millones, y la diferencia a explicar es de $10.000.
- **Base de valorización.** Cartera a valor razonable contra un total a valor nominal o con intereses devengados. Es la hipótesis que una serie de 12 meses discrimina mejor que un punto.
- **Universo de la fuente.** Que el total publicado incluya fondos que no envían la cartera mensual que consumimos. La composición por AGF que coincide lo hace menos probable, pero no lo descarta: un universo puede coincidir en número y en proporciones y diferir en valorización.
- **Atribución por AGF.** La fila «Security» de la tabla 3 vale $3.355 y nuestra AGF Security suma $56: la marca Security está repartida en nuestro registro (los fondos de marca Security los administra Bice). Se conserva como ancla `no_comparable`, como detector de atribución, no como prueba de datos. Es la razón por la que el registro distingue `directa`, `aproximada` y `no_comparable` en vez de tener una sola tolerancia para todo.

## Plan para ubicar la diferencia

Ordenado por poder de discriminación y por costo. El primero es el más corto y el que
más decide.

1. **Comparar fondo por fondo, no el total.** La CMF publica patrimonio, partícipes y
   valor cuota por serie en el *Boletín de Patrimonio y Rentabilidad* (`cmf_fondos_mutuos_bpr`
   en el servidor MCP de la CMF; también en la sección de estadísticas del sitio). Nuestro
   `ffmm_balance` trae el activo neto por fondo, que es comparable. Son dos resultados
   posibles y ambos son información: si el patrimonio **calza fondo por fondo**, el total
   publicado no es la suma de los patrimonios y hay que buscar qué agrega el informe; si
   **no calza en algunos fondos**, el problema está en nuestra extracción y queda un caso
   concreto que perseguir. La métrica `ffmm_patrimonio_neto` ya está en el motor para esta
   comparación (hoy el ESF solo trae diciembre, así que el ancla sería de diciembre).
2. **Serie de 12 meses, no un punto.** Con BEST+ (clave gratuita; series mensuales de FFMM
   desde 1998) se mira la forma de la diferencia: **constante en porcentaje** apunta a
   valorización o a una unidad monetaria distinta; **salto en una fecha** apunta a un
   cambio de perímetro o a un empalme de metodología de la fuente.
3. **Desagregar por tipo de fondo.** La tabla 3 del informe trae las ocho categorías por
   AGF. Si la diferencia se concentra en deuda de corto plazo o en capitalización, se
   localiza el instrumento; si se reparte parejo, es del agregado.
4. **Buscar el total que reproduce.** Antes de dar la diferencia por explicada, encontrar
   la combinación de nuestras columnas que da el número publicado (¿cartera + efectivo +
   cuentas por cobrar? ¿valor nominal en vez de valor razonable?). Un total que se
   reproduce con una definición explícita convierte una anomalía en una decisión editorial:
   o se documenta el perímetro de la fuente, o se corrige la extracción.

Mientras eso no esté hecho, el ancla sigue diciendo `difiere`. Cambiar la tolerancia para
que calce sería borrar la pregunta, no responderla.

## Lo que este cotejo no dice

- No dice que los datos estén malos: con las comprobaciones de arriba, la evidencia favorece una diferencia de perímetro o de valorización antes que filas perdidas. Pero mientras la causa no esté identificada, el informe se publica como **difiere**, no como «explicado».
- No certifica calidad. Un ancla que calza prueba que dos caminos independientes llegan al mismo número para ese período; no prueba que el número signifique lo que creemos.

## Siguiente paso

1. Resolver la diferencia con una fuente serie: **BEST+** (`best.cmfchile.cl`) publica las series de FFMM desde 1998 —número de fondos, partícipes, activo, patrimonio e inversiones— y habilita acceso automatizado por API con clave gratuita. Con 12 meses de serie en vez de un punto, la forma de la diferencia (constante en % o salto en una fecha) distingue valorización de perímetro.
2. Agregar anclas por tipo de fondo (la tabla 3 trae las ocho categorías por AGF): si la diferencia se concentra en deuda o en capitalización, se localiza el instrumento.
3. Repetir el ejercicio en seguros y fondos de inversión: BEST+ ya publica series trimestrales de ambas industrias, y el motor acepta cualquier métrica nueva escrita en SQL sobre los Parquet publicados.

El registro de anclas y el informe regenerable quedan en `docs/reproducibilidad/`; el método corto, en `scripts/cotejar_agregados.py`.
