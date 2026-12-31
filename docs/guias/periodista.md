# Guía para Periodistas y Comunicadores

> **Objetivo**: Encontrar datos financieros oficiales para notas, gráficos y fact-checking sin ser experto en bases de datos.

---

## 🎯 Lo que Puedes Hacer en 5 Minutos

| Pregunta típica | Solución |
|-----------------|----------|
| "¿Cuánto ganó el Banco X el último trimestre?" | Buscar en **Resultados Bancarios** |
| "¿Subió o bajó la UF este mes?" | Ver **Serie UF** (gráfico automático) |
| "¿En qué invierten las AFP?" | **Carteras AFP** por fondo/multifondo |
| "¿Qué aseguradora tiene más inmuebles?" | **Inversiones Seguros** → Bienes raíces |
| "¿Cuántos bancos hay en Chile?" | **Catálogo Bancos** (7 grandes + nicho) |

---

## 📈 Datos Listos para Gráficos (Sin SQL)

### 1. UF Histórica (Gráfico de línea)
- **URL**: `/datos/macro/uf` → Click **"Ver gráfico"**
- **Frecuencia**: Diaria desde 1977
- **Descarga**: CSV / PNG / SVG

### 2. TPM (Tasa Política Monetaria)
- **URL**: `/datos/macro/tpm`
- **Contexto**: Decisiones de política monetaria del BCCh

### 3. Dólar Observado
- **URL**: `/datos/macro/dolar_observado`
- **Serie oficial** del Banco Central

### 4. IPC e IMACEC
- **URL**: `/datos/macro/ipc` y `/datos/macro/imacec`
- **Actividad económica** e **inflación** oficial

---

## 🏦 Bancos: Datos Clave para Cobertura

### Qué buscar en **Bancos → Resultados (R1)**

| Concepto | Código CMF | Qué significa |
|----------|------------|---------------|
| **Utilidad Neta** | `1.1.1.1.1.1` | Ganancia final del trimestre |
| **Ingresos Operacionales** | `1.1.1.1.x` | Ingresos por préstamos, comisiones |
| **Gastos de Provisión** | `1.2.x.x.x` | Provisiones por créditos de riesgo |
| **ROE Implícito** | Calculado | Utilidad / Patrimonio |

### Qué buscar en **Bancos → Balance (B1/B2)**

| Concepto | Código CMF | Qué significa |
|----------|------------|---------------|
| **Préstamos Totales** | `1.1.1.1.1.x` | Carteras de crédito |
| **Depósitos** | `2.1.1.x.x` | Pasivos (ahorro del público) |
| **Patrimonio** | `1.1.1.1.1.1` | Capital + reservas + resultados |
| **Activos Totales** | `1.1.%` | Tamaño del banco |

### Nombres de Bancos para Citar
| RUT | Nombre Corto (para citar) | Nombre Legal |
|-----|---------------------------|--------------|
| 97004000-5 | **Banco de Chile** | Banco de Chile |
| 97023000-9 | **Banco Itaú** | Itaú Corpbanca |
| 97053000-2 | **Banco Santander** | Santander Chile |
| 97036000-8 | **BCI** | Banco de Crédito e Inversiones |
| 97080000-K | **BancoEstado** | Banco del Estado de Chile |
| 76265736-8 | **Scotiabank** | Scotiabank Chile |
| 97004000-5 | **Banco BICE** | BICE |

> **Tip**: Usa siempre el **nombre corto** en gráficos y el **nombre legal** en texto.

---

## 🏠 AFP: Pensiones y Rentabilidad

### Qué consultar
| Fondo | Perfil | Dónde ver |
|-------|--------|-----------|
| **A** | Muy riesgo | `/datos/pensiones/afp_valor_cuota_fondo_a` |
| **B** | Riesgo | `/datos/pensiones/afp_valor_cuota_fondo_b` |
| **C** | Moderado | `/datos/pensiones/afp_valor_cuota_fondo_c` |
| **D** | Conservador | `/datos/pensiones/afp_valor_cuota_fondo_d` |
| **E** | Muy conservador | `/datos/pensiones/afp_valor_cuota_fondo_e` |

### Multifondos (por edad)
- **URL**: `/datos/pensiones/afp_valor_cuota_multifondo_*`
- **Actualización**: Días 10, 20, 28 de cada mes (SPensiones)

### Rentabilidad Anualizada (Cálculo simple)
```
Rentabilidad % = (Valor_cuota_hoy / Valor_cuota_hace_1_año - 1) * 100
```

---

## 🏥 Seguros: Inversiones y Solvencia

### Datos para "¿En qué invierten las aseguradoras?"
**Tabla**: `seguros_control_inversiones`

| Tipo de instrumento | Qué incluye |
|---------------------|-------------|
| **Renta Fija Nacional** | Bonos BCCh, bonos Banco Central, depósitos |
| **Renta Fija Extranjera** | Bonos soberanos, corporativos en USD/EUR |
| **Renta Variable Nacional** | Acciones IPSA, fondos mutuos locales |
| **Renta Variable Extranjera** | ETFs, acciones globales |
| **Bienes Raíces** | Inmuebles en renta, terrenos |
| **Préstamos** | Préstamos hipotecarios, prendarios |
| **Derivados** | Coberturas, forwards, swaps |

### Gráfico listo: Composición de cartera
1. Ir a `/datos/seguros/inversiones`
2. Click **"Ver gráfico"** → **Stacked area chart**
3. Filtra por aseguradora o ve **mercado total**

---

## 📊 Macro: Indicadores para Contexto Económico

| Indicador | Qué mide | Frecuencia | Dónde |
|-----------|----------|------------|-------|
| **UF** | Unidad de Fomento (inflación) | Diaria | `/datos/macro/uf` |
| **TPM** | Tasa de política monetaria | Diaria | `/datos/macro/tpm` |
| **Dólar Observado** | Tipo de cambio oficial | Diaria | `/datos/macro/dolar_observado` |
| **IPC** | Inflación mensual | Mensual | `/datos/macro/ipc` |
| **IMACEC** | Actividad económica (PIB mensual) | Mensual | `/datos/macro/imacec` |
| **Tasa Desempleo** | Mercado laboral | Trimestral | `/datos/macro/tasa_desempleo` |
| **PIB Trimestral** | Crecimiento económico | Trimestral | `/datos/macro/pib_trimestral` |

---

## ✅ Checklist para Tu Nota

- [ ] **Cita la fuente**: "Fuente: CMF / Banco Central / SPensiones, procesado por SIF Chile"
- [ ] **Fecha de corte**: Ver "Última actualización" en cada tabla
- [ ] **Unidades**: Montos en **CLP** (pesos chilenos) salvo indicado
- [ ] **Consolidación**: B1 = consolidado, B2 = individual (bancos)
- [ ] **Enlace a datos**: Incluye link a la tabla/gráfico en SIF Chile

---

## 🔗 Accesos Directos para Redacción

| Necesitas | Link directo |
|-----------|--------------|
| Gráfico UF último año | `/datos/macro/uf?chart=line&period=1y` |
| Top 5 bancos por utilidad | `/consultas?sql=...` (ver guía analista) |
| Carteras AFP hoy | `/datos/pensiones/afp_valor_cuota_fondo_c` |
| Inversiones seguros | `/datos/seguros/inversiones` |
| Catálogo bancos | `/api/v2/schema/bancos_maestro` |

---

## ⚡ Fact-Checking Rápido

| Afirmación | Cómo verificar |
|------------|----------------|
| "El Banco X ganó $Y millones" | `/consultas` → query utilidad neta R1 |
| "La UF subió Z%" | `/datos/macro/uf` → comparar fechas |
| "Las AFP perdieron plata" | `/datos/pensiones/afp_valor_cuota_fondo_*` → comparar YoY |
| "Los seguros invierten en inmuebles" | `/datos/seguros/inversiones` → filtrar "Bienes Raíces" |

---

## 📞 Contacto y Créditos

- **Datos**: CMF, Banco Central, SPensiones (fuentes oficiales)
- **Plataforma**: [SIF Chile](https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile/)
- **Citar como**: "Fuente: CMF/BCCh/SPensiones vía SIF Chile"
- **Issues/Errores**: [GitHub Issues](https://github.com/joaquinignaciomondaca-code/Sistema_de_Informacion_Financiera_de_Chile/issues)