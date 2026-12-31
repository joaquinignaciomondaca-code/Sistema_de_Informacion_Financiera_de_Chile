# Pipeline de Ingesta y Publicación — Runbook

> **Objetivo**: Documentar el proceso end-to-end para que otro mantenedor pueda ejecutar una actualización completa de datos sin conocimiento previo.

---

## 1. Arquitectura General

```
┌─────────────────┐     ┌──────────────────┐     ┌──────────────────┐     ┌─────────────────┐
│ Fuentes Oficiales │────▶│ Scripts Sectoriales │────▶│ build_contrato.py │────▶│ GitHub Pages    │
│ (CMF, BCCh,     │     │ (bancos/, seguros/, │     │ (genera catálogo, │     │ + API Server    │
│  SPensiones)    │     │  pensiones/, etc.)   │     │  esquemas, vistas)│     │ (Docker/Caddy)  │
└─────────────────┘     └──────────────────┘     └──────────────────┘     └─────────────────┘
                              │                           │
                              ▼                           ▼
                        ┌──────────────────┐     ┌──────────────────┐
                        │ data_manifest.json │     │ data_quality.py  │
                        │ (checksums, filas) │     │ (validación QA)  │
                        └──────────────────┘     └──────────────────┘
```

---

## 2. Fuentes y Frecuencia

| Sector | Fuente | Frecuencia | Script Principal | Modo |
|--------|--------|------------|------------------|------|
| Bancos | CMF (TXT B1/B2/R1) | 3×/mes (incremental) | `bancos/scripts/publish_cmf_bank_period.py` | Auto |
| AGF | CMF (IFRS TXT) | 3×/mes (incremental) | `ffmm/scripts/actualizar_eeff.py` | Auto |
| AFP | SPensiones (vcfAFP.php) | 3×/mes (días 10,20,28) | `pensiones/scripts/actualizar_listas.py` | Auto |
| Seguros | CMF (XBRL/TXT) | Trimestral | `seguros/scripts/*.py` | Semi-auto |
| Cooperativas | CMF | Trimestral | `cooperativas/scripts/*.py` | Semi-auto |
| Corredoras | CMF | Trimestral | `corredoras_bolsa/scripts/*.py` | Semi-auto |
| Factoring/Leasing | CMF | Trimestral | `factoring_leasing/scripts/*.py` | Semi-auto |
| FFMM | CMF | Diario/Mensual | `ffmm/scripts/*.py` | Auto |
| FI | CMF | Diario/Mensual | `fi/scripts/*.py` | Auto |
| Fintech | CMF | Mensual | `fintech/scripts/*.py` | Auto |
| Macro | BCCh (API/SDMX) | Diario | `macro/scripts/*.py` | Auto |
| Pensiones (carteras) | SPensiones | Mensual | `pensiones/scripts/*.py` | Auto |

> **Auto** = GitHub Actions programado | **Semi-auto** = Requiere trigger manual o validación humana

---

## 3. Flujo de Actualización Completa

### Paso 1: Actualizar Sector (ej. Bancos)

```bash
# 1. Verificar qué período falta
python3 bancos/scripts/publish_cmf_bank_period.py --check

# 2. Descargar y normalizar período específico
python3 bancos/scripts/publish_cmf_bank_period.py 2026-10

# 3. Verificar que los Parquets se generaron en docs/outputs/bancos/
ls -la docs/outputs/bancos/balance_b1_b2/2026-10/
```

### Paso 2: Regenerar Contrato (después de cualquier cambio en datos)

```bash
# Regenera todo: catalog.json, schemas, partitions, queries, views.sql, openapi.json
python3 scripts/build_contrato.py

# Verifica que no hay drift (exit code 0 = OK)
python3 scripts/build_contrato.py --check
```

### Paso 3: Validar Calidad de Datos

```bash
# Ejecuta todos los checks (PK, nulls, rangos, freshness, FK)
python3 scripts/data_quality.py --check

# Si falla, investigar:
python3 scripts/data_quality.py --table bancos_balance --json
```

### Paso 4: Regenerar Resultados Precalculados

```bash
# Genera los 159 resultados para la web (ficha, gráficos, tablas)
python3 scripts/build_resultados.py
```

### Paso 5: Commit y Push

```bash
git add docs/outputs/ docs/api/v2/ data_manifest.json
git commit -m "chore(data): actualizar bancos 2026-10 + regenerar contrato"
git push origin main
```

> **GitHub Actions** detecta cambios en `docs/outputs/` y `docs/api/v2/` y hace deploy automático a GitHub Pages.

---

## 4. Scripts Clave y Qué Hacen

| Script | Propósito | Cuándo Ejecutar |
|--------|-----------|-----------------|
| `scripts/build_contrato.py` | Genera contrato API v2 (catalog, schemas, views.sql, etc.) | Tras cualquier cambio en datos |
| `scripts/build_resultados.py` | Genera 159 resultados JSON para la web | Tras build_contrato |
| `scripts/data_quality.py` | Valida PK, nulls, rangos, freshness, FK | Tras build_contrato / semanal |
| `scripts/verificar_parquet_manifiesto.py` | Verifica checksums y row counts vs manifest | CI / manual |
| `scripts/auditar_contrato.py` | Auditoría completa del contrato publicado | Release / auditoría |
| `scripts/construir_reproducibilidad.py` | Genera artefactos de reproducibilidad | Release |

---

## 5. Estructura de Salidas (docs/outputs/)

```
docs/outputs/
├── bancos/
│   ├── balance_b1_b2/           # Particionado por año (manifest.json + N .parquet)
│   ├── resultados_r1/           # Particionado por año
│   ├── bancos_maestro.parquet   # Catálogo entidades
│   └── ...
├── seguros/
│   ├── acciones/                # Particionado por año
│   ├── renta_fija/              # Particionado por año
│   ├── aseguradoras.parquet     # Catálogo
│   └── ...
├── macro/
│   ├── macro_uf.parquet         # Serie completa
│   ├── macro_tpm.parquet
│   └── ...
├── pensiones/
│   ├── afp_maestro_administradoras.parquet
│   └── ...
└── ... (otros sectores)
```

**Particionado**: Tablas grandes (balance, resultados, carteras) se particionan por año/mes en subcarpetas con `manifest.json` que lista los archivos.

---

## 6. GitHub Actions Relevantes

| Workflow | Trigger | Qué Hace |
|----------|---------|----------|
| `build_contrato.yml` | Push a `docs/outputs/**` | Ejecuta `build_contrato.py` + `build_resultados.py` + deploy |
| `data_quality.yml` | Semanal (lunes 03:00 UTC) | Ejecuta `data_quality.py --check`, crea issue si falla |
| `verificar_parquet.yml` | Push a `docs/outputs/**` | Verifica manifiesto vs archivos reales |
| `auditar_contrato.yml` | Manual / release tag | Auditoría completa |

---

## 7. Troubleshooting Común

### "Row count mismatch" en data_quality
```bash
# 1. Verificar qué cambió
python3 scripts/data_quality.py --table bancos_balance --json

# 2. Comparar con manifest
python3 scripts/verificar_parquet_manifiesto.py --table bancos_balance

# 3. Si es legítimo (ej. nueva entidad), actualizar min_rows en data_quality.py overrides
```

### "Primary key duplicates"
```bash
# Encontrar duplicados
duckdb -c "
  SELECT periodo, rut_entidad, codigo_linea, COUNT(*)
  FROM read_parquet('docs/outputs/bancos/balance_b1_b2/2026.parquet')
  GROUP BY 1,2,3 HAVING COUNT(*) > 1
"
```

### "Data freshness exceeded"
```bash
# Ver última actualización en manifest
grep -A2 '"id": "bancos_balance"' data_manifest.json

# Si la fuente no ha publicado, aumentar freshness_days en data_quality.py
```

### Manifest.json desactualizado
```bash
# Regenerar manifest (se ejecuta al final de cada script de publicación)
python3 scripts/verificar_parquet_manifiesto.py --rebuild
```

---

## 8. Añadir Nuevo Sector / Tabla

1. **Crear script de ingesta** en `nuevo_sector/scripts/`
   - Descarga → Normaliza → Escribe Parquet en `docs/outputs/nuevo_sector/`
   - Actualiza `data_manifest.json` (row count, checksum, última_actualizacion)

2. **Registrar en catálogo** (`scripts/build_contrato.py` → `pipelines/api/fuentes.py`)

3. **Añadir expectativas** en `scripts/data_quality.py` (overrides)

4. **Añadir vistas SQL** en `pipelines/api/vistas.py`

5. **Testear localmente**:
   ```bash
   python3 scripts/build_contrato.py
   python3 scripts/data_quality.py --check
   ```

6. **Documentar** en este archivo (sección 2 y 7)

---

## 9. Rollback / Hotfix

Si un deploy rompe producción:

```bash
# 1. Revertir commit problemático
git revert <commit-hash>
git push origin main

# 2. GitHub Actions re-deploya automáticamente la versión anterior

# 3. Investigar y fixear en rama aparte
git checkout -b hotfix/descripcion
# ... fix ...
git push origin hotfix/descripcion
# PR → review → merge → auto-deploy
```

---

## 10. Contactos y Escalación

| Rol | Contacto |
|-----|----------|
| Maintainer principal | @joaquinignaciomondaca-code |
| Issues de datos | GitHub Issues (label `data-quality`) |
| Cambios de formato CMF/BCCh | Revisar `archive/notas/` para precedentes |

---

## 11. Checklist de Release Mensual

- [ ] Ejecutar `python3 scripts/data_quality.py --check` (sin errores)
- [ ] Verificar `python3 scripts/build_contrato.py --check` (sin drift)
- [ ] Confirmar que `data_manifest.json` tiene fechas recientes
- [ ] Revisar GitHub Actions: todos verdes
- [ ] Verificar sitio: https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile/
- [ ] Verificar API: https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile/api/v2/health
- [ ] Tag de release: `git tag -a v2026.XX -m "Release YYYY-MM" && git push origin v2026.XX`