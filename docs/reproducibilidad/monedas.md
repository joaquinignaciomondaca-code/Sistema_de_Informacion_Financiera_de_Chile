# La moneda de los montos: cómo se lee y cómo se suma

> Documento de consulta obligada antes de sumar cualquier columna de montos del proyecto.
> Si vas a agregar, comparar o graficar plata, lee la regla y el chequeo de abajo.

## La regla, en una línea

**Cada monto está en la unidad que declara la fuente, y antes de sumarlo con otro hay que
llevarlo a pesos con el tipo de cambio del período.** El proyecto no convierte al extraer: publica
lo que la fuente dice, con la columna que dice en qué moneda está. Convertir es una decisión del
análisis y va explícita, con su tasa y su fecha.

## Por qué este documento existe

En diciembre de 2026 cotejamos los agregados de la CMF contra nuestras tablas desagregadas y el
total de la industria de fondos mutuos aparecía **11,35 % abajo** ($76.628 contra $86.437 miles de
millones a junio de 2025). No faltaba ninguna fila. `valorizacion_miles_mf` viene «en miles de la
moneda funcional del fondo», y en el registro conviven pesos (`$$`) y dólares (`PROM`): los 84
fondos en dólares —money market en dólares, no montos menores— se estaban sumando como si fueran
pesos. Convertidos con el dólar observado del cierre, el total quedó a **0,06 %**.

El mismo error, con otra tabla, daba la segunda diferencia: el activo neto del ESF a diciembre de
2025 estaba 12,1 % abajo del patrimonio que publica la AFM; convertido, quedó a **1,46 %**.

Ninguna de las dos cosas dio un error. Las dos dieron un número más chico, silencioso y creíble.
De ahí este documento y la guardia que lo acompaña.

## Las tres formas en que la moneda aparece en el proyecto

1. **Una columna que la declara.** Es el caso bueno: `moneda` (ESF y resultados de fondos),
   `moneda_funcional` (registro de fondos de inversión), `moneda_liquidacion` (cartera, forwards y
   opciones), `moneda_cmf` (el código tal como viene del archivo), `unidad_cotizacion` (contratos),
   `moneda_origen` (pactos). Hay que agrupar o convertir por esa columna, nunca ignorarla.
2. **El nombre de la columna.** `importe_clp`, `valor_miles_mf`, `monto_arriendo_uf`. El sufijo
   dice la unidad, pero no su fecha: una columna `_uf` no trae el valor de la UF, y `_miles_mf` no
   trae la moneda funcional, que está en otra tabla.
3. **Nada.** Unas pocas tablas no informan la moneda porque la fuente usa una sola (`bancos_balance`
   e `importe_clp`, por ejemplo). Están inventariadas abajo como «moneda fija» para que la ausencia
   sea una decisión declarada y no un olvido.

## Lo que hay para convertir

| Serie | Qué trae | Cobertura | Dónde |
|---|---|---|---|
| Dólar observado | pesos por dólar, diario | 2014-01-02 a hoy | `macro/macro_dolar_observado.parquet` |
| Euro observado | pesos por euro, diario | 2014-01-02 a hoy | `macro/macro_euro_observado.parquet` |
| UF | pesos por UF, diario | según serie del BCCh | `macro/macro_uf.parquet` |

La tasa que usa el motor de cotejo es **el último dato publicado del mes del cierre**. Con el
promedio del mes los totales de junio de 2025 quedan en −0,04 % en vez de +0,06 %: la elección no
cambia ninguna conclusión, pero queda declarada.

## El chequeo, antes de sumar

1. ¿La tabla tiene columna de moneda? Agrúpala o conviértela; no la mires «porque casi todo es CLP».
2. ¿El monto está en miles, en millones o en unidades? El sufijo de la columna lo dice; el diccionario
   de la tabla lo confirma.
3. ¿La unidad es la moneda de la entidad o la del instrumento? En la cartera es la del fondo, no la
   del bono: un fondo en pesos con bonos en dólares sigue midiéndose en pesos.
4. ¿Qué tasa y de qué fecha? La del cierre del período, tomada de las series de arriba.
5. ¿El resultado cambia si conviertes? Si sí, la diferencia es tu hallazgo, no un detalle: repórtala.

## Dos trampas que aparecen junto con la moneda

Cotejar fondos de inversión y seguros dejó dos formas de sumar de más que no son de moneda pero se
comportan igual —dan un número creíble y equivocado—:

1. **`contexto` en los estados financieros.** `fi_balance` y `fi_resultados` traen, dentro del mismo
   período, el saldo actual (`PeriodoActual`) y el comparativo al cierre del año anterior
   (`PeriodoAnualAnterior`). Sumar sin filtrar el contexto da el activo de la industria 77 % más
   grande. En fondos mutuos el comparativo viene en otra columna (`valor_anterior_miles_mf`), así
   que la trampa es de las tablas de fondos de inversión.
2. **La entidad por RUT, no por nombre.** En `fi_balance` las 47 administradoras aparecen escritas
   de 71 maneras (mayúsculas, puntos, abreviaturas). Agrupar o contar por razón social infla el
   conteo 51 %. La columna `rut_agf` es la que sirve.

## Dónde se aplica hoy

- `scripts/cotejar_agregados.py`: toda métrica de montos convierte a pesos (`SQL_A_PESOS`, con
  `MONEDAS_DOLAR` y `MONEDAS_EURO`). Las anclas de junio y diciembre de 2025 calzan con esa regla.
- `docs/reproducibilidad/cotejo_agregados.md`: el informe publica el veredicto ya convertido.
- El sitio publica los montos en la moneda de la fuente, como corresponde: la ficha de la columna y
  la de la tabla dicen la unidad, y dos fondos en monedas distintas no se suman sin decir cuál es cuál.

## La guardia

`python3 scripts/auditar_monedas.py` recorre el diccionario y los Parquet, y **falla** si:

- aparece un código de moneda que la tabla de reglas no conoce (una moneda nueva que nadie convierte);
- un código clasificado como dólar o euro no está en la lista que el motor de cotejo convierte.

Con `--escribir` regenera el inventario de abajo y el CSV `monedas.csv`.

## Inventario (generado)

<!-- INVENTARIO:INICIO -->

### Dónde la moneda es la unidad del monto

Son las tablas en las que sumar sin convertir **cambia el número**. La columna de monto está
en las unidades del archivo, sin convertir: es el tamaño del bloque, no un total —sumar esa
columna entre monedas distintas es justamente el error que este documento evita—.

| Objeto | Grupo | Unidad | Dónde está la moneda | Códigos observados | Filas | Monto sin convertir (mm) |
|---|---|---|---|---|---|---|
| `fi_cartera_nacional` | unidad_registro_fi | miles de la moneda funcional del fondo | `fi_maestro.moneda_funcional`, unida por `run_fondo` | $$=peso chileno; PROM=dólar de EE. UU. (código SEIL del dólar); EUR=euro; COP=peso colombiano | 45463 | 18565.2 |
| `fi_cartera_extranjera` | unidad_registro_fi | miles de la moneda funcional del fondo | `fi_maestro.moneda_funcional`, unida por `run_fondo` | PROM=dólar de EE. UU. (código SEIL del dólar); $$=peso chileno; EUR=euro; COP=peso colombiano | 2151 | 3184.1 |
| `fi_metodo_participacion` | unidad_registro_fi | miles de la moneda funcional del fondo | `fi_maestro.moneda_funcional`, unida por `run_fondo` | $$=peso chileno; PROM=dólar de EE. UU. (código SEIL del dólar); EUR=euro | 458 | 15104.5 |
| `fi_bienes_raices` | unidad_registro_fi | miles de la moneda funcional del fondo | `fi_maestro.moneda_funcional`, unida por `run_fondo` | — | — | — |
| `fi_futuros` | unidad_registro_fi | miles de la moneda funcional del fondo | `fi_maestro.moneda_funcional`, unida por `run_fondo` | $$=peso chileno; PROM=dólar de EE. UU. (código SEIL del dólar); COP=peso colombiano | 581 | 3259.6 |
| `fi_opciones` | unidad_registro_fi | miles de la moneda funcional del fondo | `fi_maestro.moneda_funcional`, unida por `run_fondo` | $$=peso chileno; PROM=dólar de EE. UU. (código SEIL del dólar) | 5 | 14947.7 |
| `fi_pactos` | unidad_registro_fi | miles de la moneda funcional del fondo | `fi_maestro.moneda_funcional`, unida por `run_fondo` | $$=peso chileno | 59 | 8531.9 |
| `ffmm_cartera_nacional` | unidad_registro_ffmm | miles de la moneda funcional del fondo | `ffmm_registro_fondos.moneda`, unida por `run_fondo` | $$=peso chileno; PROM=dólar de EE. UU. (código SEIL del dólar) | 29256 | 84515.4 |
| `ffmm_cartera_extranjera` | unidad_registro_ffmm | miles de la moneda funcional del fondo | `ffmm_registro_fondos.moneda`, unida por `run_fondo` | $$=peso chileno; PROM=dólar de EE. UU. (código SEIL del dólar) | 2388 | 10068.5 |
| `ffmm_futuros` | unidad_registro_ffmm | miles de la moneda funcional del fondo | `ffmm_registro_fondos.moneda`, unida por `run_fondo` | $$=peso chileno; PROM=dólar de EE. UU. (código SEIL del dólar) | 1605 | 7823.7 |
| `ffmm_opciones` | unidad_registro_ffmm | miles de la moneda funcional del fondo | `ffmm_registro_fondos.moneda`, unida por `run_fondo` | $$=peso chileno | 5 | 0.0 |
| `fi_balance` | unidad_columna | la moneda de la misma fila | la columna `moneda` de la fila | USD=dólar de EE. UU.; CLP=peso chileno; EUR=euro | 68208 | 257683.8 |
| `fi_resultados` | unidad_columna | la moneda de la misma fila | la columna `moneda` de la fila | USD=dólar de EE. UU.; CLP=peso chileno; EUR=euro | 99480 | 19646.4 |
| `ffmm_balance` | unidad_columna | la moneda de la misma fila | la columna `moneda` de la fila | CLP=peso chileno; USD=dólar de EE. UU. | 7184 | 241847.3 |
| `ffmm_resultados` | unidad_columna | la moneda de la misma fila | la columna `moneda` de la fila | CLP=peso chileno; USD=dólar de EE. UU. | 8531 | 30526.1 |
| `patrimonios_separados_lista_entidades` | unidad_columna | la moneda de la misma fila | la columna `moneda` de la fila | — | — | — |

### Dónde la columna de moneda es del instrumento y el monto ya está en pesos

Acá convertir sería un error: `valor_razonable_m_clp` está en pesos aunque el bono sea en
dólares, y `moneda` dice en qué moneda está emitido el instrumento. Solo las columnas sin
sufijo (`_monto`, `monto`) van en la moneda de la fila.

| Objeto | Columnas monetarias | Códigos de instrumento observados | Filas |
|---|---|---|---|
| `seguros_extranjeros` | `valor_compra_clp, valor_presente_tir_de_compra_m_clp, valor_razonable_m_clp…` | PROM=dólar de EE. UU. (código SEIL del dólar); EUR=euro; GBP=libra esterlina; $$=peso chileno; UF=unidad de fomento; UVR=unidad de valor real (Colombia); BRL=real brasileño; (vacío)=sin código; UDI=unidad de inversión (México); PEN=sol peruano; NOK=corona noruega | 6134 |
| `seguros_derivados` | `prima_de_la_opcion_monto, valor_razonable_del_activo_objeto_a_la_fecha_de_informacion_monto, valor_razonable_m_clp…` | (vacío)=sin código; PROM=dólar de EE. UU. (código SEIL del dólar); UF=unidad de fomento; GBP=libra esterlina; EUR=euro; $$=peso chileno; DA=código de la fuente sin identificar | 6301 |
| `seguros_pactos` | `valor_de_mercado_a_la_fecha_de_suscripcion_monto, valorizacion_de_pacto_a_la_fecha_de_cierre_m_clp` | UF=unidad de fomento; PROM=dólar de EE. UU. (código SEIL del dólar); $$=peso chileno | 239 |
| `seguros_extranjeros_relevantes` | `valor_compra_clp, valor_razonable_m_clp, deterioro_m_clp…` | PROM=dólar de EE. UU. (código SEIL del dólar); EUR=euro; GBP=libra esterlina; $$=peso chileno; UF=unidad de fomento; UVR=unidad de valor real (Colombia); BRL=real brasileño; (vacío)=sin código; UDI=unidad de inversión (México); PEN=sol peruano; NOK=corona noruega | 6134 |
| `seguros_derivados_relevantes` | `nocional_posicion_larga_monto, nocional_posicion_corta_monto_m_clp, valor_razonable_m_clp…` | (vacío)=sin código; PROM=dólar de EE. UU. (código SEIL del dólar); UF=unidad de fomento; GBP=libra esterlina; EUR=euro; $$=peso chileno; DA=código de la fuente sin identificar | 6301 |
| `seguros_garantias_derivados` | `valor_contable_activo_en_garantia_m_clp, valor_razonable_activo_en_garantia_m_clp` | $$=peso chileno; PROM=dólar de EE. UU. (código SEIL del dólar); UF=unidad de fomento; USD=dólar de EE. UU.; UDI=unidad de inversión (México) | 299 |

### Dónde la unidad está en el nombre de la columna

No hay columna de moneda porque la fuente usa una sola. Se declara para que la ausencia sea
una decisión revisada y no un olvido.

| Objeto | Grupo | Unidad | Conversión |
|---|---|---|---|
| `macro_uf` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `macro_utm` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `macro_pib_trimestral` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `macro_mercado_laboral` | no_monetaria | no es dinero (personas) | no requiere conversión |
| `seguros_renta_fija` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `seguros_acciones` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `seguros_fondos_mutuos` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `seguros_bienes_raices` | fija_uf | unidad de fomento (la unidad está en el nombre: `_uf`) | × valor de la UF del día |
| `seguros_control_inversiones` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `seguros_otras_inversiones` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `seguros_flujos_activos_elegibles` | fija_uf | unidad de fomento (la unidad está en el nombre: `_uf`) | × valor de la UF del día |
| `corredoras_bolsa_balance` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `corredoras_bolsa_resultados` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `bancos_balance` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | sin Parquet publicado: no se puede verificar |
| `bancos_resultados` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | sin Parquet publicado: no se puede verificar |
| `patrimonios_separados_balance` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `seguros_prestamos` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `seguros_bienes_raices_arriendo_morosidad` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `seguros_renta_fija_relevante` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `seguros_acciones_relevantes` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `seguros_bienes_raices_relevantes` | fija_uf | unidad de fomento (la unidad está en el nombre: `_uf`) | × valor de la UF del día |
| `seguros_prestamos_relevantes` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |
| `seguros_bienes_raices_arriendo_morosidad_relevantes` | fija_clp | peso chileno (la unidad está en el nombre: `_clp`, `_m_clp`, `miles_clp`) | no requiere conversión |

<!-- INVENTARIO:FIN -->

## Cómo se mantiene

- Una moneda nueva (peso argentino, real, yen) se agrega a `MONEDAS` en `scripts/auditar_monedas.py`
  y a la conversión de `scripts/cotejar_agregados.py`; la guardia exige las dos cosas.
- Una tabla nueva con montos aparece sola en el inventario cuando se publica el diccionario.
- Si una tabla cambia de unidad, el inventario lo muestra y la ficha de la columna hay que corregirla.
