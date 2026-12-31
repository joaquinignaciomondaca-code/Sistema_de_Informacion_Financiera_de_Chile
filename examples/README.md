# Ejemplos de Análisis — SIF Chile

Notebooks listos para usar que demuestran el valor analítico de los datos publicados.

## 📓 Notebooks Disponibles

| Notebook | Descripción | Fuentes |
|----------|-------------|---------|
| [`analisis_bancos_roe.ipynb`](analisis_bancos_roe.ipynb) | ROE trimestral, solvencia, evolución temporal de bancos | `bancos_balance`, `bancos_resultados`, `bancos_maestro` |
| [`analisis_seguros_inversiones.ipynb`](analisis_seguros_inversiones.ipynb) | Composición de carteras, concentración (HHI), evolución temporal | `seguros_control_inversiones`, `seguros_maestro` |

## 🚀 Ejecución Rápida

### Opción A: GitHub Codespaces (recomendado)
1. Click en **Code** → **Codespaces** → **Create codespace on main**
2. Abre el `.ipynb` → **Run All**

### Opción B: Local (Jupyter)
```bash
# Instalar dependencias
pip install jupyter requests pandas matplotlib seaborn

# Ejecutar
jupyter notebook examples/analisis_bancos_roe.ipynb
```

### Opción C: VS Code
1. Instala extensión **Jupyter**
2. Abre el `.ipynb` → **Run All**

## 🔧 Configuración de API

Los notebooks usan la API pública por defecto:
```python
BASE_URL = "https://joaquinignaciomondaca-code.github.io/Sistema_de_Informacion_Financiera_de_Chile/api/v2"
```

Si tienes tu propia instancia (API server local):
```python
BASE_URL = "http://localhost:8000/v2"  # o tu dominio
```

> **Nota**: La API pública tiene rate limiting (20 req/min burst, 60 req/min sostenido). Para análisis intensivos, usa tu propia instancia.

## 📊 Qué Puedes Hacer

- **Consultas SQL arbitrarias** vía `/v2/query` (solo lectura, 1000 filas máx)
- **Descubrir esquemas** en `/v2/schema/{tabla_id}`
- **Listar tablas disponibles** en `/v2/catalog`
- **Descargar Parquets completos** desde `https://.../outputs/{sector}/...`

## 💡 Ideas para Extender

- [ ] Análisis de AFP: Rentabilidad por fondo/multifondo
- [ ] Macro: Curva de bonos, tipo de cambio, UF/UTM
- [ ] Cooperativas: Solvencia, mora, cobertura
- [ ] FFMM: Flujos, rentabilidad por categoría
- [ ] Corredoras: Comisiones, custodia, márgenes

## 🤝 Contribuir

1. Crea tu notebook en `examples/`
2. Usa `query()` helper consistente
3. Incluye visualizaciones claras
4. Documenta la fuente (`/api/v2/catalog`)
5. PR → review → merge