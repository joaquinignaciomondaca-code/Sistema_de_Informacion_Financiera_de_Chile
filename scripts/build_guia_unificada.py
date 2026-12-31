#!/usr/bin/env python3
"""Genera una sola guía unificada para todo público."""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "guias" / "guia.html"

GUIDA_MD = """# Guía para usar los datos financieros de Chile

> **Datos oficiales de CMF, Banco Central y SPensiones**, listos para explorar, consultar en SQL y descargar. Sin registro, sin API keys, gratis.

---

## 🎯 ¿Qué buscas hoy?

| Si necesitas... | Ve directo a... |
|-----------------|-----------------|
| **Saber cuánto vale la UF hoy** | [Indicadores → UF](#indicadores-macro) |
| **Ver la TPM (tasa de interés del BCCh)** | [Indicadores → TPM](#indicadores-macro) |
| **Elegir mi fondo AFP / ver rentabilidad** | [Pensiones → Rentabilidad fondos](#pensiones) |
| **Saber si mi banco es sólido** | [Bancos → Solvencia](#bancos) |
| **Ver en qué invierten los seguros** | [Seguros → Inversiones](#seguros) |
| **Descargar datos completos (Parquet/CSV)** | [Descargas](#descargas) |
| **Hacer mi propia consulta SQL** | [Editor SQL](#editor-sql) |
| **Obtener una cifra por URL (para Excel/R/Python)** | [API resultados](#api-resultados) |

---

## 📊 Indicadores Macro (UF, TPM, Dólar, IPC, IMACEC)

**Datos diarios/mensuales del Banco Central de Chile.**

| Indicador | Qué mide | Frecuencia | Enlace directo |
|-----------|----------|------------|----------------|
| **UF** | Unidad de Fomento (inflación) | Diaria | `/datos/macro/uf` |
| **TPM** | Tasa de Política Monetaria | Diaria | `/datos/macro/tpm` |
| **Dólar Observado** | Tipo de cambio oficial | Diaria | `/datos/macro/dolar_observado` |
| **IPC** | Inflación mensual | Mensual | `/datos/macro/ipc` |
| **IMACEC** | Actividad económica (PIB mensual) | Mensual | `/datos/macro/imacec` |
| **Tasa Desempleo** | Mercado laboral | Trimestral | `/datos/macro/tasa_desempleo` |

**Cómo usarlos:**
- Cada tabla tiene botón **"Ver gráfico"** (línea temporal)
- **Descargar CSV** para llevar a Excel
- **Copiar enlace JSON** para scripts: `api/v2/resultados/uf-ultimos-12-meses-xxx.json`

**Ejemplo rápido (UF último año):**
```sql
SELECT fecha, valor FROM macro_uf
WHERE fecha >= (SELECT MAX(fecha) FROM macro_uf) - INTERVAL '12 months'
ORDER BY fecha;
```

---

## 🏦 Bancos: Solvencia, Utilidades y Carteras

**Fuente: CMF — Balances B1/B2 (trimestral) y Resultados R1 (trimestral).**

### Qué buscar y dónde

| Concepto | Tabla | Código CMF | Qué significa |
|----------|-------|------------|---------------|
| **Utilidad neta** | `bancos_resultados` | `1.1.1.1.1.1` | Ganancia final del trimestre |
| **Patrimonio** | `bancos_balance` | `1.1.1.1.1.1` | Capital + reservas + resultados |
| **Activos totales** | `bancos_balance` | `1.1.%` | Tamaño del banco |
| **Préstamos totales** | `bancos_balance` | `1.1.1.1.1.x` | Carteras de crédito |
| **Depósitos (pasivos)** | `bancos_balance` | `2.1.1.x.x` | Ahorro del público |
| **Mora / Provisión** | `bancos_resultados` | `1.2.x.x.x` | Créditos de riesgo |

### Indicadores clave (calculados)

| Indicador | Fórmula | Bueno | Preocupante |
|-----------|---------|-------|-------------|
| **Solvencia** | Patrimonio / Activos × 100 | > 8% | < 6% |
| **ROE** | Utilidad / Patrimonio × 100 | 15–25% | < 10% o > 30% |
| **Mora** | Créditos vencidos / Total préstamos | < 2% | > 3% |
| **Cobertura prov.** | Provisiones / Créditos vencidos × 100 | > 150% | < 100% |

### Bancos sistémicos (referencia rápida)

| Banco (nombre corto) | RUT | Categoría |
|----------------------|-----|-----------|
| **BancoEstado** | 97004000-5 | Estatal, sistémico |
| **Banco de Chile** | 97023000-9 | Sistémico |
| **Santander** | 97053000-2 | Sistémico |
| **BCI** | 97036000-8 | Sistémico |
| **Itaú** | 76265736-8 | Sistémico |
| **Scotiabank** | 97080000-K | Sistémico |

> **Todos los bancos en Chile están supervisados por la CMF** y tienen **seguro de depósitos hasta UF 108** (~$4.2M CLP) por persona por banco.

### Consultas útiles (copiar al Editor SQL)

**Solvencia por banco (último trimestre):**
```sql
WITH latest AS (SELECT MAX(periodo) AS p FROM bancos_balance)
SELECT b.periodo, b.rut_entidad, m.nombre_corto,
       ROUND(100.0 * SUM(CASE WHEN b.codigo_linea = '1.1.1.1.1.1' THEN b.importe ELSE 0 END) /
             NULLIF(SUM(CASE WHEN b.codigo_linea LIKE '1.1.%' THEN b.importe ELSE 0 END), 0), 2) AS solvencia_pct
FROM bancos_balance b
JOIN bancos_maestro m ON b.rut_entidad = m.rut_entidad
JOIN latest l ON b.periodo = l.p
WHERE m.vigente = true
GROUP BY b.periodo, b.rut_entidad, m.nombre_corto
ORDER BY solvencia_pct DESC;
```

**ROE trimestral (últimos 12 trimestres):**
```sql
WITH pat AS (
  SELECT periodo, rut_entidad, SUM(CASE WHEN codigo_linea = '1.1.1.1.1.1' THEN importe ELSE 0 END) AS patrimonio
  FROM bancos_balance WHERE codigo_linea LIKE '1.1.1.1.1.%' GROUP BY periodo, rut_entidad
), uti AS (
  SELECT periodo, rut_entidad, SUM(CASE WHEN codigo_linea = '1.1.1.1.1.1' THEN importe ELSE 0 END) AS utilidad
  FROM bancos_resultados WHERE codigo_linea LIKE '1.1.1.1.1.%' GROUP BY periodo, rut_entidad
)
SELECT p.periodo, p.rut_entidad, m.nombre_corto,
       ROUND(100.0 * u.utilidad / NULLIF(p.patrimonio, 0), 2) AS roe_pct
FROM pat p JOIN uti u ON p.periodo=u.periodo AND p.rut_entidad=u.rut_entidad
JOIN bancos_maestro m ON p.rut_entidad=m.rut_entidad
WHERE p.patrimonio > 0 ORDER BY p.periodo DESC, roe_pct DESC;
```

---

## 🏥 Seguros: En qué invierten las aseguradoras

**Fuente: CMF — Circular 1835 (trimestral). Tabla principal: `seguros_control_inversiones`.**

### Tipos de inversión que reportan

| Tipo | Qué incluye |
|------|-------------|
| **Renta Fija Nacional** | Bonos BCCh, bonos Banco Central, depósitos a plazo |
| **Renta Fija Extranjera** | Bonos soberanos, corporativos en USD/EUR |
| **Renta Variable Nacional** | Acciones IPSA, fondos mutuos locales |
| **Renta Variable Extranjera** | ETFs, acciones globales |
| **Bienes Raíces** | Inmuebles en renta, terrenos |
| **Préstamos** | Hipotecarios, prendarios |
| **Derivados** | Coberturas, forwards, swaps |

### Consulta: Composición de cartera (último trimestre)
```sql
WITH latest AS (SELECT MAX(periodo) AS p FROM seguros_control_inversiones)
SELECT i.rut_aseguradora, a.nombre_corto, i.tipo_instrumento,
       SUM(i.valor_razonable_m_clp) AS valor_razonable_m_clp
FROM seguros_control_inversiones i
JOIN seguros_maestro a ON i.rut_aseguradora = a.rut_aseguradora
JOIN latest l ON i.periodo = l.p
WHERE a.vigente = true
GROUP BY i.rut_aseguradora, a.nombre_corto, i.tipo_instrumento
ORDER BY i.rut_aseguradora, valor_razonable_m_clp DESC;
```

**Gráfico listo:** Ve a `/datos/seguros/inversiones` → "Ver gráfico" → *Stacked area chart* por tipo de instrumento.

---

## 💰 Pensiones / AFP: Rentabilidad de fondos

**Fuente: SPensiones — Valor cuota diario (días 10, 20, 28 de cada mes).**

### Fondos por perfil de riesgo

| Fondo | Perfil | Para quién |
|-------|--------|------------|
| **A** | Muy riesgo | < 35 años, horizonte largo |
| **B** | Riesgo | 35–50 años |
| **C** | Moderado | 50–60 años, balance riesgo/retorno |
| **D** | Conservador | > 60 años, preservar capital |
| **E** | Muy conservador | Jubilados, capital protegido |

### Multifondos (asignación por edad automática)
- Tablas: `afp_valor_cuota_multifondo_*`
- Se actualizan 3× mes (días 10, 20, 28)

### Rentabilidad anualizada (cálculo simple)
```
Rentabilidad % = (Valor_cuota_hoy / Valor_cuota_hace_1_año - 1) * 100
```

### Consulta: Valor cuota fondo C (último año)
```sql
SELECT fecha, valor_cuota
FROM afp_valor_cuota_fondo_c
WHERE fecha >= (SELECT MAX(fecha) FROM afp_valor_cuota_fondo_c) - INTERVAL '12 months'
ORDER BY fecha;
```

**Cambiar de AFP:** 100% online en [SPensiones](https://www.spensiones.cl). Compara **rentabilidad neta** (descontada comisión ~1.44%) a 5 y 10 años.

---

## 📥 Descargas: Datos completos (Parquet, CSV, Excel)

### Desde el navegador
1. Pestaña **Descargas** → elige sector/tabla
2. Ver **filas, período, peso** antes de bajar
3. Formatos:
   - **Parquet** (original, particionado por período) — para análisis en Python/R/DuckDB
   - **CSV completo** (ya generado, si existe) — para Excel/Power BI
   - **JSON completo** (ya generado, si existe) — para conectores JSON
   - **Excel/CSV generado en navegador** — para tablas sin pre-generado

### Desde terminal (wget/curl)
```bash
# Catálogo completo (qué tablas existen)
curl -s https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile/api/v2/catalog.json

# Manifest de una tabla (lista archivos Parquet + SHA256)
curl -s https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile/api/v2/partitions/bancos_balance.json

# Descargar un Parquet específico
wget https://raw.githubusercontent.com/joaquinignaciomondaca-code/Sistema_de_Informacion_Financiera_de_Chile/main/docs/outputs/bancos/balance_b1_b2/2024.parquet
```

> **Los Parquet admiten `Range` requests**: puedes leer una muestra sin bajar el archivo completo.

---

## 💻 Editor SQL: Consultas en tu navegador (DuckDB-Wasm)

**Pestaña "Consultas SQL"** — el motor corre **local en tu navegador** sobre los Parquet publicados. No hay servidor de datos.

### Atajos
| Tecla | Acción |
|-------|--------|
| `Enter` | Ejecutar |
| `Tab` | Autocompletar tabla/columna |
| `↑` `↓` | Historial |
| `Alt` + `1`…`7` | Cambiar pestaña |
| `/` | Enfocar búsqueda del explorador |

### Chips de consultas rápidas (click para cargar)
- Acciones y cuotas de fondos en seguros
- Fondos mutuos: posiciones por tipo
- Renta fija de seguros (último período)
- Derivados de seguros por tipo
- Cartera extranjera FFMM por país
- Fondos de inversión: cartera por tipo y moneda
- Aseguradoras que reportan

### Compartir una consulta
1. Escribe/ejecuta tu query
2. Botón **"Compartir enlace"** → copia URL con `#sql=...`
3. Quien la abra verá la query y podrá ejecutarla

---

## 🔗 API: Una cifra por URL (para scripts, Excel, R)

**159 consultas precalculadas** con resultado JSON listo.

```bash
# Índice de todas las consultas
curl -s "https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile/api/v2/resultados/index.json"

# Un resultado concreto (ej: top acciones en seguros)
curl -s "https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile/api/v2/resultados/acciones-y-cuotas-de-fondos-en-seguros-4057a4.json"

# Sello de la edición (data_release) para citar
curl -s "https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile/api/v2/catalog.json" | python3 -c 'import json,sys; print(json.load(sys.stdin)["data_release"])'
```

### Python (SDK)
```bash
pip install "sif-chile @ git+https://github.com/joaquinignaciomondaca-code/Sistema_de_Informacion_Financiera_de_Chile@main#subdirectory=sdk/python"
```
```python
import sif_chile
sif = sif_chile.connect()           # catálogo + views.sql publicados
sif.sql("SELECT * FROM macro_uf ORDER BY fecha DESC LIMIT 10").fetchall()
```

### R (sin SDK)
```r
library(DBI); library(duckdb)
con <- dbConnect(duckdb::duckdb())
dbExecute(con, "INSTALL httpfs; LOAD httpfs;")
dbExecute(con, "SET enable_httpfs = true;")
# views.sql crea 105 vistas: ver examples/r/01_basico.R
```

---

## ⚠️ Antes de comparar o sumar: 4 reglas de oro

1. **Período y frecuencia** — Cada tabla declara su corte; una entidad en un directorio no necesariamente reportó en todos los períodos.
2. **Unidades** — Montos en **CLP originales** (sin convertir). Ver `formato_monto_fuente` en cada fila.
3. **Consolidación bancaria** — **B1 = consolidado global**, **B2 = individual**. **R1 = consolidado global**.
4. **Claves duplicadas** — 22 de 90 tablas tienen filas repetidas (1.1% del total). **Siempre agrupa por clave primaria antes de sumar**. Ver [nota técnica](https://github.com/joaquinignaciomondaca-code/Sistema_de_Informacion_Financiera_de_Chile/blob/main/archive/notas/claves_duplicados_2026-10-23.md).

---

## ✅ Checklist para citar datos

- [ ] **Fuente**: "Fuente: CMF / Banco Central / SPensiones, procesado por SIF Chile"
- [ ] **Fecha de corte**: Ver "Última actualización" en cada tabla
- [ ] **Unidades**: CLP salvo indicado (miles, UF, %)
- [ ] **Enlace a datos**: Incluye link a la tabla/gráfico/consulta en SIF Chile
- [ ] **data_release**: Incluye el sello de la edición (ej: `2026-12-30.ae7e71f48448`)

---

## 🛠️ Herramientas gratuitas recomendadas

| Herramienta | Para qué | Link |
|-------------|----------|------|
| **Simulador Dividendo BCCh** | Cuota mensual crédito hipotecario | [BCCh](https://www.bcentral.cl) |
| **Calculadora APV** | Ahorro tributario | [SPensiones](https://www.spensiones.cl) |
| **Comparador CAE** | Tasa real créditos consumo/auto | [SERNAC](https://www.sernac.cl) |
| **Reclamos Financieros** | Problemas banco/seguro/AFP | [CMF](https://www.cmfchile.cl) / [SERNAC](https://www.sernac.cl) |

---

## 📞 ¿Problemas o dudas?

| Tema | Contacto |
|------|----------|
| **Problema con banco** | CMF: 600 390 9000 / [Web](https://www.cmfchile.cl) |
| **Problema con AFP** | SPensiones: 600 836 8000 / [Web](https://www.spensiones.cl) |
| **Problema con seguro** | CMF / SERNAC: 800 700 100 |
| **Duda sobre UF/TPM** | Banco Central: [Estadísticas](https://si3.bcentral.cl/Siete/) |
| **Error en los datos / Sugerencia** | [GitHub Issues](https://github.com/joaquinignaciomondaca-code/Sistema_de_Informacion_Financiera_de_Chile/issues) |

---

## 🔖 Accesos rápidos (guarda en favoritos)

| Qué necesitas | Link |
|---------------|------|
| **UF Hoy** | `/datos/macro/uf` |
| **TPM Hoy** | `/datos/macro/tpm` |
| **Rentabilidad AFP** | `/datos/pensiones/afp_valor_cuota_fondo_c` |
| **Solvencia Bancos** | `/consultas` → query solvencia (ver arriba) |
| **Inversiones Seguros** | `/datos/seguros/inversiones` |
| **Descargas Parquet** | `/descargas` |
| **Editor SQL** | `/consultas` |
| **Catálogo API** | `/api/v2/catalog.json` |

---

> **Nota**: Esta información es **educativa**, no asesoría financiera. Para decisiones importantes, consulta a un asesor certificado.  
> **Datos**: CMF · Banco Central · SPensiones | **Código**: MIT | **Privacidad**: [aviso](privacidad.html)  
> **Proyecto independiente** — Sin respaldo de la CMF, Banco Central ni SPensiones.
"""

def md_to_html(md: str) -> str:
    html = md
    # Headers
    html = re.sub(r'^### (.+)$', r'<h3>\1</h3>', html, flags=re.MULTILINE)
    html = re.sub(r'^## (.+)$', r'<h2>\1</h2>', html, flags=re.MULTILINE)
    html = re.sub(r'^# (.+)$', r'<h1>\1</h1>', html, flags=re.MULTILINE)
    # Bold/italic
    html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html)
    html = re.sub(r'\*(.+?)\*', r'<em>\1</em>', html)
    # Code blocks
    def code_block(m):
        lang = m.group(1) or ''
        code = m.group(2)
        return f'<pre><code class="language-{lang}">{code}</code></pre>'
    html = re.sub(r'```(\w+)?\n(.+?)\n```', code_block, html, flags=re.DOTALL)
    html = re.sub(r'`(.+?)`', r'<code>\1</code>', html)
    # Links
    html = re.sub(r'\[(.+?)\]\((.+?)\)', r'<a href="\2">\1</a>', html)
    # Tables
    def table_to_html(m):
        lines = m.group(0).strip().split('\n')
        if len(lines) < 2: return m.group(0)
        headers = [h.strip() for h in lines[0].split('|') if h.strip()]
        rows = []
        for line in lines[2:]:
            cells = [c.strip() for c in line.split('|') if c.strip()]
            if cells: rows.append(cells)
        th = ''.join(f'<th>{h}</th>' for h in headers)
        trs = ''.join(''.join(f'<td>{c}</td>' for c in row) for row in rows)
        return f'<table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table>'
    html = re.sub(r'(\|.+\|\n\|[-:| ]+\|\n(?:\|.+\|\n?)+)', table_to_html, html)
    # Blockquotes
    html = re.sub(r'^> (.+)$', r'<blockquote>\1</blockquote>', html, flags=re.MULTILINE)
    html = re.sub(r'^---$', '<hr>', html, flags=re.MULTILINE)
    # Paragraphs (simple)
    lines = html.split('\n')
    out = []
    in_p = False
    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith('<') and not in_p:
            out.append(f'<p>{stripped}')
            in_p = True
        elif not stripped and in_p:
            out[-1] += '</p>'
            in_p = False
        elif stripped and not stripped.startswith('<'):
            out[-1] += f'<br>{stripped}'
        else:
            if in_p:
                out[-1] += '</p>'
                in_p = False
            out.append(line)
    if in_p: out[-1] += '</p>'
    html = '\n'.join(out)
    html = re.sub(r'<p></p>', '', html)
    html = re.sub(r'<p>\s*<', '<', html)
    html = re.sub(r'>\s*</p>', '>', html)
    return html

def wrap_page(body: str) -> str:
    return f'''<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Guía de uso · SIF Chile</title>
  <link rel="canonical" href="https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile/guias/guia.html">
  <meta name="description" content="Guía completa para usar datos financieros oficiales de Chile: UF, bancos, AFP, seguros, SQL, descargas, API.">
  <meta property="og:title" content="Guía de uso · SIF Chile">
  <meta property="og:description" content="Datos oficiales de CMF, Banco Central y SPensiones listos para explorar, consultar y descargar.">
  <meta property="og:type" content="article">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link rel="preload" as="style" href="https://fonts.googleapis.com/css2?family=Schibsted+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap" onload="this.onload=null;this.rel='stylesheet'">
  <noscript><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Schibsted+Grotesk:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap"></noscript>
  <style>
    :root {{
      --fg: #1a1a2e; --fg-muted: #4a4a6a; --bg: #fafafa; --card: #ffffff;
      --border: #e0e0e0; --accent: #00a6a6; --accent-hover: #008a8a;
      --code-bg: #f0f0f0; --table-header: #f5f5f5;
    }}
    @media (prefers-color-scheme: dark) {{
      :root {{ --fg: #e8e8f0; --fg-muted: #a0a0b0; --bg: #12121a; --card: #1a1a24;
              --border: #2a2a3a; --accent: #00d4d4; --accent-hover: #00e8e8;
              --code-bg: #2a2a3a; --table-header: #1e1e28; }}
    }}
    * {{ box-sizing: border-box; }}
    body {{ font-family: 'Schibsted Grotesk', system-ui, sans-serif; background: var(--bg); color: var(--fg); line-height: 1.7; margin: 0; padding: 0; max-width: 900px; margin: 0 auto; }}
    header {{ padding: 24px 16px; border-bottom: 1px solid var(--border); display: flex; flex-wrap: wrap; gap: 12px; align-items: center; }}
    header a {{ color: var(--fg-muted); text-decoration: none; padding: 8px 16px; border-radius: 8px; background: var(--card); border: 1px solid var(--border); font-size: 14px; font-weight: 500; transition: all 0.2s; }}
    header a:hover {{ color: var(--accent); border-color: var(--accent); }}
    header a.home {{ margin-left: auto; font-size: 13px; }}
    main {{ padding: 0 16px 48px; }}
    h1 {{ font-size: 2.2rem; margin-bottom: 0.5rem; }}
    h2 {{ font-size: 1.5rem; margin-top: 2.5rem; margin-bottom: 1rem; border-bottom: 1px solid var(--border); padding-bottom: 0.5rem; }}
    h3 {{ font-size: 1.2rem; margin-top: 2rem; margin-bottom: 0.75rem; }}
    p {{ margin-bottom: 1rem; }}
    a {{ color: var(--accent); text-decoration: none; }}
    a:hover {{ text-decoration: underline; }}
    code {{ font-family: 'JetBrains Mono', monospace; background: var(--code-bg); padding: 0.15em 0.4em; border-radius: 4px; font-size: 0.9em; }}
    pre {{ background: var(--code-bg); padding: 16px; border-radius: 8px; overflow-x: auto; margin: 16px 0; border: 1px solid var(--border); }}
    pre code {{ background: none; padding: 0; font-size: 0.85rem; line-height: 1.6; }}
    table {{ width: 100%; border-collapse: collapse; margin: 16px 0; font-size: 0.9rem; }}
    th, td {{ padding: 10px 12px; border: 1px solid var(--border); text-align: left; }}
    th {{ background: var(--table-header); font-weight: 600; }}
    tr:nth-child(even) td {{ background: var(--card); }}
    blockquote {{ border-left: 4px solid var(--accent); padding-left: 16px; margin: 16px 0; color: var(--fg-muted); font-style: italic; }}
    hr {{ border: none; border-top: 1px solid var(--border); margin: 32px 0; }}
    strong {{ color: var(--fg); }} em {{ color: var(--fg-muted); }}
    ul, ol {{ padding-left: 24px; }} li {{ margin-bottom: 6px; }}
    .quick-links {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 16px; margin: 24px 0; }}
    .quick-link {{ background: var(--card); border: 1px solid var(--border); border-radius: 12px; padding: 20px; text-decoration: none; color: var(--fg); transition: transform 0.2s, box-shadow 0.2s; }}
    .quick-link:hover {{ transform: translateY(-4px); box-shadow: 0 8px 24px rgba(0,0,0,0.08); border-color: var(--accent); text-decoration: none; }}
    .quick-link strong {{ display: block; color: var(--accent); margin-bottom: 8px; font-size: 1.1rem; }}
    .quick-link span {{ color: var(--fg-muted); font-size: 0.9rem; }}
    footer {{ margin-top: 48px; padding-top: 24px; border-top: 1px solid var(--border); color: var(--fg-muted); font-size: 0.9rem; text-align: center; }}
    footer a {{ color: var(--fg-muted); }} footer a:hover {{ color: var(--accent); }}
    @media (max-width: 640px) {{ main {{ padding: 0 12px 32px; }} h1 {{ font-size: 1.8rem; }} h2 {{ font-size: 1.3rem; }} header {{ gap: 8px; }} header a {{ padding: 6px 12px; font-size: 13px; }} }}
  </style>
</head>
<body>
  <header>
    <a href="#indicadores-macro">📈 UF, TPM, Dólar, IPC</a>
    <a href="#bancos">🏦 Bancos: Solvencia</a>
    <a href="#seguros">🏥 Seguros: Inversiones</a>
    <a href="#pensiones">💰 AFP: Rentabilidad</a>
    <a href="#descargas">📥 Descargar datos</a>
    <a href="#editor-sql">💻 Editor SQL</a>
    <a href="#api-resultados">🔗 API Resultados</a>
    <a href="/" class="home">← Inicio SIF</a>
  </header>
  <main>
    {body}
  </main>
  <footer>
    Datos: CMF · Banco Central · SPensiones | Código: MIT |
    <a href="https://github.com/joaquinignaciomondaca-code/Sistema_de_Informacion_Financiera_de_Chile/issues">Reportar error</a> |
    <a href="https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile/">SIF Chile</a>
  </footer>
</body>
</html>'''

def main():
    body = md_to_html(GUIDA_MD)
    full = wrap_page(body)
    OUT.write_text(full, encoding='utf-8')
    print(f"✅ Generado: {OUT.relative_to(Path(__file__).resolve().parents[1])}")

if __name__ == "__main__":
    main()