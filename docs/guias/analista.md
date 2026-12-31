# Guía para Analistas Financieros

> **Objetivo**: Consultar, analizar y exportar datos financieros oficiales de Chile sin programar.

---

## 🚀 Acceso Rápido

| Qué necesitas | Dónde ir |
|---------------|----------|
| Explorar tablas disponibles | [Catálogo](/api/v2/catalog) |
| Ver estructura de una tabla | [Esquema](/api/v2/schema/{tabla_id}) |
| Consultar en SQL | [Editor SQL](/consultas) |
| Descargar Parquet completo | [Descargas](/descargas) |

---

## 📊 Tablas Clave para Análisis

### Bancos
| Tabla | Qué contiene | Frecuencia | Clave primaria |
|-------|--------------|------------|----------------|
| `bancos_balance` | Balance B1/B2 (activo, pasivo, patrimonio) | Trimestral | `periodo, rut_entidad, codigo_linea` |
| `bancos_resultados` | Resultados R1 (ingresos, gastos, utilidad) | Trimestral | `periodo, rut_entidad, codigo_linea` |
| `bancos_maestro` | Catálogo de bancos (RUT, nombre, estado) | Mensual | `rut_entidad` |

### Seguros
| Tabla | Qué contiene | Frecuencia |
|-------|--------------|------------|
| `seguros_control_inversiones` | Carteras por tipo instrumento (renta fija, variable, derivados) | Trimestral |
| `seguros_maestro` | Catálogo de aseguradoras | Trimestral |

### AFP / Pensiones
| Tabla | Qué contiene | Frecuencia |
|-------|--------------|------------|
| `afp_lista_entidades` | 7 AFPs con RUT y nombre | 3×/mes |
| `afp_valor_cuota_fondo_*` | Valor cuota por fondo (A-E) y multifondo | Diario |

### Macro
| Tabla | Qué contiene | Frecuencia |
|-------|--------------|------------|
| `macro_uf` | Valor UF diario | Diario |
| `macro_tpm` | Tasa de Política Monetaria | Diario |
| `macro_dolar_observado` | Dólar observado | Diario |
| `macro_ipc` | IPC mensual | Mensual |
| `macro_imacec` | IMACEC mensual | Mensual |

---

## 💡 Consultas Útiles (Copiar-Pegar en Editor SQL)

### 1. ROE Trimestral por Banco
```sql
WITH patrimonio AS (
    SELECT periodo, rut_entidad,
           SUM(CASE WHEN codigo_linea = '1.1.1.1.1.1' THEN importe ELSE 0 END) AS patrimonio
    FROM bancos_balance
    WHERE codigo_linea LIKE '1.1.1.1.1.%'
    GROUP BY periodo, rut_entidad
),
utilidad AS (
    SELECT periodo, rut_entidad,
           SUM(CASE WHEN codigo_linea = '1.1.1.1.1.1' THEN importe ELSE 0 END) AS utilidad
    FROM bancos_resultados
    WHERE codigo_linea LIKE '1.1.1.1.1.%'
    GROUP BY periodo, rut_entidad
)
SELECT p.periodo, p.rut_entidad, b.nombre_corto,
       ROUND(100.0 * u.utilidad / NULLIF(p.patrimonio, 0), 2) AS roe_pct
FROM patrimonio p
JOIN utilidad u ON p.periodo = u.periodo AND p.rut_entidad = u.rut_entidad
JOIN bancos_maestro b ON p.rut_entidad = b.rut_entidad
WHERE p.patrimonio > 0
ORDER BY p.periodo DESC, roe_pct DESC;
```

### 2. Solvencia (Patrimonio / Activos) por Banco
```sql
SELECT periodo, rut_entidad, b.nombre_corto,
       ROUND(100.0 * SUM(CASE WHEN codigo_linea = '1.1.1.1.1.1' THEN importe ELSE 0 END) /
             NULLIF(SUM(CASE WHEN codigo_linea LIKE '1.1.%' THEN importe ELSE 0 END), 0), 2) AS solvencia_pct
FROM bancos_balance b
JOIN bancos_maestro m ON b.rut_entidad = m.rut_entidad
WHERE m.vigente = true
GROUP BY periodo, rut_entidad, b.nombre_corto
ORDER BY periodo DESC, solvencia_pct DESC;
```

### 3. Composición Carteras Seguros (Último Trimestre)
```sql
WITH latest AS (SELECT MAX(periodo) AS max_p FROM seguros_control_inversiones)
SELECT i.rut_aseguradora, a.nombre_corto, i.tipo_instrumento,
       SUM(i.valor_razonable_m_clp) AS valor_razonable_m_clp
FROM seguros_control_inversiones i
JOIN seguros_maestro a ON i.rut_aseguradora = a.rut_aseguradora
JOIN latest l ON i.periodo = l.max_p
WHERE a.vigente = true
GROUP BY i.rut_aseguradora, a.nombre_corto, i.tipo_instrumento
ORDER BY i.rut_aseguradora, valor_razonable_m_clp DESC;
```

### 4. Evolución UF + TPM (Últimos 12 Meses)
```sql
SELECT u.fecha, u.valor AS uf, t.valor AS tpm
FROM macro_uf u
JOIN macro_tpm t ON u.fecha = t.fecha
WHERE u.fecha >= (SELECT MAX(fecha) FROM macro_uf) - INTERVAL '12 months'
ORDER BY u.fecha;
```

---

## 📥 Exportar Datos

### Opción A: Desde Editor SQL (hasta 1000 filas)
1. Ejecuta tu query en `/consultas`
2. Click **Descargar CSV** o **Descargar JSON**

### Opción B: Parquet Completo (millones de filas)
```bash
# Ejemplo: Balance bancario completo
wget https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile/outputs/bancos/balance_b1_b2/manifest.json
# El manifest lista todos los archivos .parquet particionados por año
```

### Opción C: API Directa (para scripts)
```python
import requests
import pandas as pd

BASE = "https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile/api/v2"

def query(sql, limit=1000):
    r = requests.post(f"{BASE}/query", json={"sql": sql, "limite": limit})
    r.raise_for_status()
    data = r.json()
    return pd.DataFrame(data["datos"], columns=data["columnas"])

# ROE últimos 12 trimestres
df = query("""
    SELECT ... tu query aquí ...
""", limit=5000)
df.to_csv("roe_bancos.csv", index=False)
```

---

## ⚠️ Notas Importantes

| Tema | Detalle |
|------|---------|
| **Moneda** | Montos en CLP originales (sin conversión). Ver `formato_monto_fuente` en cada fila. |
| **Consolidación** | B1 = consolidado global, B2 = individual. R1 = consolidado global. |
| **Códigos de línea** | Usan plan de cuentas CMF 9 dígitos. Ver esquema para glosa completa. |
| **Frescura** | Bancos/AFP: 3×/mes. Seguros/Cooperativas: trimestral. Macro: diario. |
| **Límites API** | 1000 filas/query, 20 req/min burst. Para análisis pesado, descarga Parquet. |

---

## 🔗 Enlaces Directos

- [Catálogo completo (JSON)](/api/v2/catalog)
- [Esquema bancos_balance](/api/v2/schema/bancos_balance)
- [Esquema seguros_control_inversiones](/api/v2/schema/seguros_control_inversiones)
- [Descargas Parquet](/descargas)
- [Editor SQL interactivo](/consultas)

---

## 📞 Soporte

- **Issues**: [GitHub Issues](https://github.com/joaquinignaciomondaca-code/Sistema_de_Informacion_Financiera_de_Chile/issues)
- **Documentación técnica**: [README principal](../README.md)
- **Pipeline de datos**: [INGESTION_PIPELINE.md](../INGESTION_PIPELINE.md)