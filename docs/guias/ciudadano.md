# Guía para Ciudadanos y Usuarios Generales

> **Objetivo**: Entender y usar datos financieros oficiales para decisiones personales (ahorro, crédito, pensiones) sin conocimientos técnicos.

---

## 🎯 ¿Para Qué Sirve Esto?

| Tu duda | Dónde buscar |
|----------|--------------|
| "¿Cuánto vale la UF hoy?" | **Indicadores → UF** |
| "¿Cuánto me cobrarán de interés?" | **Indicadores → TPM / Tasas** |
| "¿En qué fondo AFP debo estar?" | **Pensiones → Rentabilidad fondos** |
| "¿Mi banco es sólido?" | **Bancos → Solvencia** |
| "¿Dónde invierten mi seguro?" | **Seguros → Inversiones** |

---

## 🏠 Decisiones de Vida Cotidiana

### 1. Comprar Vivienda (Crédito Hipotecario)
| Paso | Qué ver | Dónde |
|------|---------|-------|
| **Valor UF actual** | Precio en UF × UF del día | `/indicadores/uf` |
| **Tasa referencial** | TPM + spread bancario | `/indicadores/tpm` |
| **Comparar bancos** | Tasa anual equivalente (CAE) | Cada banco publica en su web |
| **Simular cuota** | Usa simulador BCCh | [BCCh Simulador](https://www.bcentral.cl/web/banco-central/areas/estadisticas/series-estadisticas) |

> **Tip**: La UF se actualiza **diariamente**. Usa el valor del día de la firma.

### 2. Elegir Fondo AFP (Multifondo)
| Tu edad | Fondo sugerido | Por qué |
|---------|----------------|---------|
| **< 35 años** | **A o B** | Más tiempo para recuperar caídas |
| **35-50 años** | **B o C** | Balance riesgo/retorno |
| **50-60 años** | **C o D** | Proteger lo acumulado |
| **> 60 años** | **D o E** | Preservar capital |

**Ver rentabilidad histórica**: `/pensiones/rentabilidad` → Gráficos por fondo y horizonte (1, 3, 5, 10 años).

### 3. Cambiar de AFP
1. Revisa **comisión** (todos cobran ~1.44% sobre sueldo imponible)
2. Compara **rentabilidad neta** (descontada comisión) a 5 y 10 años
3. Trámite: 100% online en [SPensiones](https://www.spensiones.cl)

### 4. Ahorro en Cuenta 2 / APV
- **Cuenta 2**: Ahorro voluntario en tu AFP (mismo fondo)
- **APV**: Ahorro Previsional Voluntario (beneficio tributario)
- **Diferencia**: APV tiene tope anual y beneficio tributario; Cuenta 2 no

---

## 🏦 Tu Banco: ¿Es Seguro?

### Señales de Solidez (Busca en `/bancos/solvencia`)
| Indicador | Bueno | Preocupante |
|-----------|-------|-------------|
| **Solvencia (Patrimonio/Activos)** | > 8% | < 6% |
| **ROE (Rentabilidad patrimonio)** | 15-25% | < 10% o > 30% |
| **Mora (créditos vencidos)** | < 2% | > 3% |
| **Cobertura provisiones** | > 150% | < 100% |

### Bancos Sistémicos (Too Big to Fail)
| Banco | Activos aprox. | Categoría |
|-------|----------------|-----------|
| **BancoEstado** | $50B+ USD | Estatal, sistémico |
| **Banco de Chile** | $45B+ USD | Sistémico |
| **Santander** | $40B+ USD | Sistémico |
| **BCI** | $35B+ USD | Sistémico |
| **Itaú** | $25B+ USD | Sistémico |
| **Scotiabank** | $20B+ USD | Sistémico |

> **Todos los bancos en Chile están supervisados por la CMF** y tienen seguro de depósitos hasta **UF 108** (~$4.2M CLP) por persona por banco.

---

## 🏥 Tu Seguro: ¿En Qué Invierten?

### Seguros de Vida / Ahorro
- Parte de tu prima va a **fondo de inversión** (ver rentabilidad en `/seguros/inversiones`)
- Pregunta a tu corredor: **¿En qué fondo estoy? ¿Cuál es la rentabilidad neta?**

### Seguros Generales (Auto, Hogar, Salud)
- Las reservas técnicas (dinero para pagar siniestros) se invierten conservadoramente
- Mayoría en **renta fija** (bonos BCCh, depósitos a plazo)

---

## 📊 Indicadores que Afectan Tu Bolsillo

| Indicador | Qué significa para ti | Dónde ver |
|-----------|----------------------|-----------|
| **UF** | Arriendos, dividendos, planes de salud | `/indicadores/uf` |
| **TPM** | Base para tasas de crédito/consumo | `/indicadores/tpm` |
| **IPC** | Inflación = pierde poder adquisitivo | `/indicadores/ipc` |
| **Dólar** | Importados, viajes, tecnología | `/indicadores/dolar` |
| **IMACEC** | Actividad económica = empleo/ingresos | `/indicadores/imacec` |
| **Tasa desempleo** | Mercado laboral | `/indicadores/desempleo` |

---

## 🛠️ Herramientas Gratuitas para Ti

| Herramienta | Para qué sirve | Link |
|-------------|----------------|------|
| **Simulador Dividendo BCCh** | Cuánto pagas mensual por crédito hipotecario | [BCCh](https://www.bcentral.cl) |
| **Calculadora APV** | Cuánto ahorras en impuestos | [SPensiones](https://www.spensiones.cl) |
| **Comparador CAE** | Tasa real de créditos consumo/auto | [SERNAC](https://www.sernac.cl) |
| **Reclamos Financieros** | Problemas con banco/seguro/AFP | [CMF](https://www.cmfchile.cl) / [SERNAC](https://www.sernac.cl) |

---

## ❓ Preguntas Frecuentes

### "¿Puedo confiar en estos datos?"
**Sí**. Son datos **oficiales** de:
- **CMF** (bancos, seguros, valores, cooperativas)
- **Banco Central** (macro, tasas, UF, dólar)
- **SPensiones** (AFP, multifondos, valor cuota)
- Se actualizan **automáticamente** desde las fuentes.

### "¿Los montos son reales?"
**Sí**. Están en **pesos chilenos (CLP) de la fecha**, sin ajustar por inflación.
- Para comparar años distintos: usa **UF** o **IPC** para ajustar.

### "¿Puedo descargar los datos?"
**Sí**. Cada tabla tiene botón **Descargar CSV/Parquet**.
- Para Excel: abre el CSV → "Datos" → "Desde texto/CSV"

### "¿Qué pasa si encuentro un error?"
Reporta en [GitHub Issues](https://github.com/joaquinignaciomondaca-code/Sistema_de_Informacion_Financiera_de_Chile/issues) o email al mantenedor.

---

## 📱 Accesos Rápidos (Guarda en Favoritos)

| Qué necesitas | Link directo |
|---------------|--------------|
| **UF Hoy** | `/indicadores/uf` |
| **TPM Hoy** | `/indicadores/tpm` |
| **Mi Fondo AFP** | `/pensiones/rentabilidad` |
| **Mi Banco - Solvencia** | `/bancos/solvencia` |
| **Simulador Crédito** | [BCCh Simulador](https://www.bcentral.cl/web/banco-central/areas/estadisticas/series-estadisticas) |
| **Reclamo Banco/Seguro** | [CMF Reclamos](https://www.cmfchile.cl/portal/consultas/666/w3-propertyvalue-51595.html) |

---

## 📞 ¿Necesitas Ayuda?

| Tema | Dónde ir |
|------|----------|
| **Problema con banco** | CMF: 600 390 9000 / [Web](https://www.cmfchile.cl) |
| **Problema con AFP** | SPensiones: 600 836 8000 / [Web](https://www.spensiones.cl) |
| **Problema con seguro** | CMF / SERNAC: 800 700 100 |
| **Duda sobre UF/TPM** | Banco Central: [Estadísticas](https://si3.bcentral.cl/Siete/) |

---

> **Recuerda**: Esta información es **educativa**, no asesoría financiera. Para decisiones importantes, consulta a un asesor certificado.