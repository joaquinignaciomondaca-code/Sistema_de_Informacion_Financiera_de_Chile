// GENERADO por scripts/build_estado_claves.py — no editar a mano.
// Fuente: docs/api/claves.csv, medido sobre todas las filas publicadas.
// data_release: 2026-12-18.005f349d43d6
window.ESTADO_CLAVES = {
 "generado": "2026-12-19",
 "data_release": "2026-12-18.005f349d43d6",
 "como_se_genera": "python3 scripts/build_estado_claves.py",
 "resumen": {
  "objetos": 90,
  "verificadas": 48,
  "propuestas": 15,
  "sin_clave": 22,
  "sin_datos": 5,
  "sin_verificar": 0,
  "con_repetidas": 22,
  "filas_repetidas": 234239
 },
 "objetos": {
  "afp_lista_entidades": {
   "estado": "ok",
   "filas": 7,
   "distintas": 7,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "rut_administradora"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: rut_administradora — única sobre 7 filas."
  },
  "agf_balance": {
   "estado": "propuesta",
   "filas": 71423,
   "distintas": 71423,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "valor",
    "razon_social",
    "cuenta",
    "rut",
    "rut_dv",
    "periodo"
   ],
   "declarada": false,
   "tipo_clave": "identifica",
   "texto": "Clave propuesta: 6 columnas, única sobre 71.423 filas. No estaba declarada: se midió sobre los datos publicados."
  },
  "agf_lista_entidades": {
   "estado": "ok",
   "filas": 72,
   "distintas": 72,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "rut"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: rut — única sobre 72 filas."
  },
  "agf_resultados": {
   "estado": "propuesta",
   "filas": 58216,
   "distintas": 58216,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "valor",
    "valor_no_numerico",
    "cuenta",
    "razon_social",
    "rut",
    "rut_dv",
    "periodo",
    "orden"
   ],
   "declarada": false,
   "tipo_clave": "identifica",
   "texto": "Clave propuesta: 8 columnas, única sobre 58.216 filas. No estaba declarada: se midió sobre los datos publicados."
  },
  "bancos_balance": {
   "estado": "ok",
   "filas": 749460,
   "distintas": 749460,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "periodo",
    "codigo_institucion",
    "codigo_cuenta",
    "modelo_cmf"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: periodo + codigo_institucion + codigo_cuenta + modelo_cmf — única sobre 749.460 filas."
  },
  "bancos_lista_entidades": {
   "estado": "ok",
   "filas": 41,
   "distintas": 41,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "codigo_institucion"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: codigo_institucion — única sobre 41 filas."
  },
  "bancos_resultados": {
   "estado": "ok",
   "filas": 1285534,
   "distintas": 1285534,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "periodo",
    "codigo_institucion",
    "codigo_cuenta",
    "modelo_cmf"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: periodo + codigo_institucion + codigo_cuenta + modelo_cmf — única sobre 1.285.534 filas."
  },
  "ccaf_balance": {
   "estado": "propuesta",
   "filas": 8043,
   "distintas": 8043,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "valor",
    "cuenta",
    "periodo",
    "orden",
    "rut"
   ],
   "declarada": false,
   "tipo_clave": "identifica",
   "texto": "Clave propuesta: 5 columnas, única sobre 8.043 filas. No estaba declarada: se midió sobre los datos publicados."
  },
  "ccaf_lista_entidades": {
   "estado": "ok",
   "filas": 6,
   "distintas": 6,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "rut"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: rut — única sobre 6 filas."
  },
  "ccaf_resultados": {
   "estado": "propuesta",
   "filas": 5506,
   "distintas": 5506,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "valor",
    "periodo",
    "cuenta",
    "orden",
    "rut"
   ],
   "declarada": false,
   "tipo_clave": "identifica",
   "texto": "Clave propuesta: 5 columnas, única sobre 5.506 filas. No estaba declarada: se midió sobre los datos publicados."
  },
  "cooperativas_lista_entidades": {
   "estado": "ok",
   "filas": 7,
   "distintas": 7,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "rut"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: rut — única sobre 7 filas."
  },
  "corredoras_bolsa_balance": {
   "estado": "ok",
   "filas": 109305,
   "distintas": 109305,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "periodo",
    "rut",
    "codigo_fecu"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: periodo + rut + codigo_fecu — única sobre 109.305 filas."
  },
  "corredoras_bolsa_lista_entidades": {
   "estado": "ok",
   "filas": 120,
   "distintas": 120,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "rut"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: rut — única sobre 120 filas."
  },
  "corredoras_bolsa_lista_entidades_registro": {
   "estado": "ok",
   "filas": 120,
   "distintas": 120,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "rut"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: rut — única sobre 120 filas."
  },
  "corredoras_bolsa_resultados": {
   "estado": "ok",
   "filas": 78683,
   "distintas": 78683,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "periodo",
    "rut",
    "codigo_fecu"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: periodo + rut + codigo_fecu — única sobre 78.683 filas."
  },
  "factoring_leasing_balance": {
   "estado": "propuesta",
   "filas": 30718,
   "distintas": 30718,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "valor_archivo",
    "valor_texto_original",
    "cuenta",
    "periodo",
    "fuente_archivo",
    "orden",
    "nombre_reportado"
   ],
   "declarada": false,
   "tipo_clave": "identifica",
   "texto": "Clave propuesta: 7 columnas, única sobre 30.718 filas. No estaba declarada: se midió sobre los datos publicados."
  },
  "factoring_leasing_lista_entidades": {
   "estado": "ok",
   "filas": 32,
   "distintas": 32,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "rut"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: rut — única sobre 32 filas."
  },
  "factoring_leasing_resultados": {
   "estado": "propuesta",
   "filas": 22908,
   "distintas": 22908,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "valor_texto_original",
    "valor_archivo",
    "cuenta",
    "periodo",
    "fuente_archivo",
    "nombre_reportado",
    "rut",
    "nombre_catalogo",
    "rut_dv",
    "orden"
   ],
   "declarada": false,
   "tipo_clave": "identifica",
   "texto": "Clave propuesta: 10 columnas, única sobre 22.908 filas. No estaba declarada: se midió sobre los datos publicados."
  },
  "ffmm_balance": {
   "estado": "ok",
   "filas": 126256,
   "distintas": 126256,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "periodo",
    "run_fondo",
    "codigo_cuenta"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: periodo + run_fondo + codigo_cuenta — única sobre 126.256 filas."
  },
  "ffmm_cartera_extranjera": {
   "estado": "sin_clave",
   "filas": 1463678,
   "distintas": 1448226,
   "sobrantes": 15452,
   "pct_repetidas": 1.0557,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 15.452 filas idénticas (1,1 % de 1.463.678). No sumes sin agrupar. En 2026, sumar `base_tasa_dias` sin agrupar sobreestima 14,9 %.",
   "ejemplo": {
    "columna": "base_tasa_dias",
    "con_repetidas": 1268435,
    "sin_repetidas": 1104275,
    "pct": 14.87,
    "periodo": "2026"
   }
  },
  "ffmm_cartera_nacional": {
   "estado": "sin_clave",
   "filas": 1619411,
   "distintas": 1455870,
   "sobrantes": 163541,
   "pct_repetidas": 10.0988,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 163.541 filas idénticas (10,1 % de 1.619.411). No sumes sin agrupar. En 2026-10, sumar `valorizacion_miles_mf` sin agrupar sobreestima 9,7 %.",
   "ejemplo": {
    "columna": "valorizacion_miles_mf",
    "con_repetidas": 82836083940,
    "sin_repetidas": 75532123060,
    "pct": 9.67,
    "periodo": "2026-10"
   }
  },
  "ffmm_futuros": {
   "estado": "sin_clave",
   "filas": 283592,
   "distintas": 269595,
   "sobrantes": 13997,
   "pct_repetidas": 4.9356,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 13.997 filas idénticas (4,9 % de 283.592). No sumes sin agrupar. En 2026, sumar `monto_comprometido_miles_mf` sin agrupar sobreestima 4,2 %.",
   "ejemplo": {
    "columna": "monto_comprometido_miles_mf",
    "con_repetidas": 86283745780,
    "sin_repetidas": 82807131263,
    "pct": 4.2,
    "periodo": "2026"
   }
  },
  "ffmm_lista_entidades": {
   "estado": "ok",
   "filas": 1336,
   "distintas": 1336,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "run_fondo"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: run_fondo — única sobre 1.336 filas."
  },
  "ffmm_opciones": {
   "estado": "sin_clave",
   "filas": 5372,
   "distintas": 5298,
   "sobrantes": 74,
   "pct_repetidas": 1.3775,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 74 filas idénticas (1,4 % de 5.372). No sumes sin agrupar."
  },
  "ffmm_resultados": {
   "estado": "ok",
   "filas": 149929,
   "distintas": 149929,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "periodo",
    "run_fondo",
    "codigo_cuenta"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: periodo + run_fondo + codigo_cuenta — única sobre 149.929 filas."
  },
  "fi_balance": {
   "estado": "ok",
   "filas": 1032990,
   "distintas": 1032990,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "periodo",
    "run_fondo",
    "contexto",
    "codigo_cuenta"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: periodo + run_fondo + contexto + codigo_cuenta — única sobre 1.032.990 filas."
  },
  "fi_bienes_raices": {
   "estado": "sin_datos",
   "filas": 0,
   "distintas": 0,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [],
   "declarada": false,
   "texto": "Sin filas publicadas: no hay clave que verificar."
  },
  "fi_cartera_extranjera": {
   "estado": "sin_clave",
   "filas": 79000,
   "distintas": 78147,
   "sobrantes": 853,
   "pct_repetidas": 1.0797,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 853 filas idénticas (1,1 % de 79.000). No sumes sin agrupar. En 2026, sumar `base_tasa_dias` sin agrupar sobreestima 2,3 %.",
   "ejemplo": {
    "columna": "base_tasa_dias",
    "con_repetidas": 746293,
    "sin_repetidas": 729373,
    "pct": 2.32,
    "periodo": "2026"
   }
  },
  "fi_cartera_nacional": {
   "estado": "sin_clave",
   "filas": 978995,
   "distintas": 967436,
   "sobrantes": 11559,
   "pct_repetidas": 1.1807,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 11.559 filas idénticas (1,2 % de 978.995). No sumes sin agrupar. En 2026-09, sumar `valorizacion_miles_mf` sin agrupar sobreestima 1,1 %.",
   "ejemplo": {
    "columna": "valorizacion_miles_mf",
    "con_repetidas": 18565242167,
    "sin_repetidas": 18354910919,
    "pct": 1.15,
    "periodo": "2026-09"
   }
  },
  "fi_futuros": {
   "estado": "sin_clave",
   "filas": 14044,
   "distintas": 14035,
   "sobrantes": 9,
   "pct_repetidas": 0.0641,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 9 filas idénticas (0,064 % de 14.044). No sumes sin agrupar."
  },
  "fi_lista_entidades": {
   "estado": "ok",
   "filas": 1709,
   "distintas": 1709,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "run_fondo"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: run_fondo — única sobre 1.709 filas."
  },
  "fi_metodo_participacion": {
   "estado": "propuesta",
   "filas": 10496,
   "distintas": 10496,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "pct_activo_fondo",
    "valor_cierre_miles_mf",
    "patrimonio_emisor_miles_mf",
    "cantidad_unidades",
    "nombre_emisor",
    "rut_emisor",
    "pct_capital_emisor",
    "run_fondo",
    "provision_deterioro_miles_mf",
    "plusvalia_miles_mf",
    "isin",
    "periodo"
   ],
   "declarada": false,
   "tipo_clave": "identifica",
   "texto": "Clave propuesta: 12 columnas, única sobre 10.496 filas. No estaba declarada: se midió sobre los datos publicados."
  },
  "fi_opciones": {
   "estado": "propuesta",
   "filas": 312,
   "distintas": 312,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "valor_mercado_unitario_prima",
    "inversion_primas_miles_mf",
    "valorizacion_precio_ejercicio_miles_mf",
    "precio_ejercicio"
   ],
   "declarada": false,
   "tipo_clave": "medidas",
   "texto": "Clave propuesta: 4 columnas, única sobre 312 filas. No estaba declarada: se midió sobre los datos publicados. Compuesta sobre todo por importes: sirve para deduplicar, no identifica una posición."
  },
  "fi_pactos": {
   "estado": "sin_clave",
   "filas": 1757,
   "distintas": 1745,
   "sobrantes": 12,
   "pct_repetidas": 0.683,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 12 filas idénticas (0,7 % de 1.757). No sumes sin agrupar."
  },
  "fi_resultados": {
   "estado": "ok",
   "filas": 1229970,
   "distintas": 1229970,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "periodo",
    "run_fondo",
    "contexto",
    "codigo_cuenta"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: periodo + run_fondo + contexto + codigo_cuenta — única sobre 1.229.970 filas."
  },
  "fintech_rpsf_lista_entidades": {
   "estado": "ok",
   "filas": 271,
   "distintas": 271,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "rut"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: rut — única sobre 271 filas."
  },
  "macro_cobre": {
   "estado": "ok",
   "filas": 3302,
   "distintas": 3302,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 3.302 filas."
  },
  "macro_curva_bonos_pesos": {
   "estado": "ok",
   "filas": 3211,
   "distintas": 3211,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 3.211 filas."
  },
  "macro_curva_bonos_uf": {
   "estado": "ok",
   "filas": 3214,
   "distintas": 3214,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 3.214 filas."
  },
  "macro_deuda_publica_pct_pib": {
   "estado": "ok",
   "filas": 51,
   "distintas": 51,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 51 filas."
  },
  "macro_dolar_observado": {
   "estado": "ok",
   "filas": 3229,
   "distintas": 3229,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 3.229 filas."
  },
  "macro_euro_observado": {
   "estado": "ok",
   "filas": 3229,
   "distintas": 3229,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 3.229 filas."
  },
  "macro_expectativas_inflacion": {
   "estado": "ok",
   "filas": 156,
   "distintas": 156,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 156 filas."
  },
  "macro_expectativas_operadores": {
   "estado": "ok",
   "filas": 240,
   "distintas": 240,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 240 filas."
  },
  "macro_expectativas_tpm": {
   "estado": "ok",
   "filas": 156,
   "distintas": 156,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 156 filas."
  },
  "macro_imacec": {
   "estado": "ok",
   "filas": 154,
   "distintas": 154,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 154 filas."
  },
  "macro_inflacion_implicita": {
   "estado": "ok",
   "filas": 3115,
   "distintas": 3115,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 3.115 filas."
  },
  "macro_inflacion_ipc": {
   "estado": "ok",
   "filas": 155,
   "distintas": 155,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 155 filas."
  },
  "macro_mercado_laboral": {
   "estado": "ok",
   "filas": 154,
   "distintas": 154,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 154 filas."
  },
  "macro_metales_preciosos": {
   "estado": "ok",
   "filas": 3229,
   "distintas": 3229,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 3.229 filas."
  },
  "macro_pib_trimestral": {
   "estado": "ok",
   "filas": 51,
   "distintas": 51,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 51 filas."
  },
  "macro_reservas_internacionales": {
   "estado": "ok",
   "filas": 155,
   "distintas": 155,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 155 filas."
  },
  "macro_series_catalogo": {
   "estado": "ok",
   "filas": 51,
   "distintas": 51,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "clave"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: clave — única sobre 51 filas."
  },
  "macro_swaps_camara": {
   "estado": "ok",
   "filas": 3243,
   "distintas": 3243,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 3.243 filas."
  },
  "macro_tasa_referencia_fed": {
   "estado": "ok",
   "filas": 3368,
   "distintas": 3368,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 3.368 filas."
  },
  "macro_tasas_corto_plazo": {
   "estado": "ok",
   "filas": 3230,
   "distintas": 3230,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 3.230 filas."
  },
  "macro_tipo_cambio_multilateral": {
   "estado": "ok",
   "filas": 3229,
   "distintas": 3229,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 3.229 filas."
  },
  "macro_tipo_cambio_real": {
   "estado": "ok",
   "filas": 154,
   "distintas": 154,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 154 filas."
  },
  "macro_uf": {
   "estado": "ok",
   "filas": 4735,
   "distintas": 4735,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 4.735 filas."
  },
  "macro_utm": {
   "estado": "ok",
   "filas": 156,
   "distintas": 156,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "fecha"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: fecha — única sobre 156 filas."
  },
  "patrimonios_separados_balance": {
   "estado": "ok",
   "filas": 7962,
   "distintas": 7962,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "archivo",
    "codigo_patrimonio",
    "periodo",
    "orden_en_balance",
    "cuenta"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: archivo + codigo_patrimonio + periodo + orden_en_balance + cuenta — única sobre 7.962 filas."
  },
  "patrimonios_separados_lista_entidades": {
   "estado": "ok",
   "filas": 19,
   "distintas": 19,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "numero_inscripcion"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: numero_inscripcion — única sobre 19 filas."
  },
  "securitizadoras_balance": {
   "estado": "propuesta",
   "filas": 13679,
   "distintas": 13679,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "valor",
    "cuenta",
    "periodo",
    "orden",
    "razon_social",
    "rut",
    "rut_dv",
    "tipo_balance"
   ],
   "declarada": false,
   "tipo_clave": "identifica",
   "texto": "Clave propuesta: 8 columnas, única sobre 13.679 filas. No estaba declarada: se midió sobre los datos publicados."
  },
  "securitizadoras_lista_entidades": {
   "estado": "ok",
   "filas": 16,
   "distintas": 16,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "rut"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: rut — única sobre 16 filas."
  },
  "securitizadoras_resultados": {
   "estado": "propuesta",
   "filas": 12290,
   "distintas": 12290,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "valor",
    "valor_no_numerico",
    "cuenta",
    "periodo",
    "orden",
    "razon_social",
    "rut",
    "rut_dv",
    "estado_financiero",
    "repeticion",
    "tipo_balance"
   ],
   "declarada": false,
   "tipo_clave": "identifica",
   "texto": "Clave propuesta: 11 columnas, única sobre 12.290 filas. No estaba declarada: se midió sobre los datos publicados."
  },
  "seguros_acciones": {
   "estado": "sin_clave",
   "filas": 110762,
   "distintas": 110758,
   "sobrantes": 4,
   "pct_repetidas": 0.0036,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 4 filas idénticas (0,004 % de 110.762). No sumes sin agrupar."
  },
  "seguros_acciones_relevantes": {
   "estado": "sin_clave",
   "filas": 110762,
   "distintas": 110758,
   "sobrantes": 4,
   "pct_repetidas": 0.0036,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 4 filas idénticas (0,004 % de 110.762). No sumes sin agrupar."
  },
  "seguros_bienes_raices": {
   "estado": "sin_clave",
   "filas": 822193,
   "distintas": 822028,
   "sobrantes": 165,
   "pct_repetidas": 0.0201,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 165 filas idénticas (0,020 % de 822.193). No sumes sin agrupar."
  },
  "seguros_bienes_raices_arriendo_morosidad": {
   "estado": "sin_datos",
   "filas": 0,
   "distintas": 0,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [],
   "declarada": false,
   "texto": "Sin filas publicadas: no hay clave que verificar."
  },
  "seguros_bienes_raices_arriendo_morosidad_relevantes": {
   "estado": "sin_datos",
   "filas": 0,
   "distintas": 0,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [],
   "declarada": false,
   "texto": "Sin filas publicadas: no hay clave que verificar."
  },
  "seguros_bienes_raices_relevantes": {
   "estado": "sin_clave",
   "filas": 822193,
   "distintas": 822026,
   "sobrantes": 167,
   "pct_repetidas": 0.0203,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 167 filas idénticas (0,020 % de 822.193). No sumes sin agrupar."
  },
  "seguros_control_inversiones": {
   "estado": "sin_clave",
   "filas": 113132,
   "distintas": 113108,
   "sobrantes": 24,
   "pct_repetidas": 0.0212,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 24 filas idénticas (0,021 % de 113.132). No sumes sin agrupar."
  },
  "seguros_derivados": {
   "estado": "sin_clave",
   "filas": 382502,
   "distintas": 381731,
   "sobrantes": 771,
   "pct_repetidas": 0.2016,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 771 filas idénticas (0,2 % de 382.502). No sumes sin agrupar."
  },
  "seguros_derivados_relevantes": {
   "estado": "sin_clave",
   "filas": 382502,
   "distintas": 370573,
   "sobrantes": 11929,
   "pct_repetidas": 3.1187,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 11.929 filas idénticas (3,1 % de 382.502). No sumes sin agrupar."
  },
  "seguros_extranjeros": {
   "estado": "sin_clave",
   "filas": 481487,
   "distintas": 480872,
   "sobrantes": 615,
   "pct_repetidas": 0.1277,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 615 filas idénticas (0,1 % de 481.487). No sumes sin agrupar."
  },
  "seguros_extranjeros_relevantes": {
   "estado": "sin_clave",
   "filas": 481215,
   "distintas": 473573,
   "sobrantes": 7642,
   "pct_repetidas": 1.5881,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 7.642 filas idénticas (1,6 % de 481.215). No sumes sin agrupar. En 2026, sumar `deterioro_m_clp` sin agrupar sobreestima 10,0 %.",
   "ejemplo": {
    "columna": "deterioro_m_clp",
    "con_repetidas": 824417000,
    "sin_repetidas": 749668055,
    "pct": 9.97,
    "periodo": "2026"
   }
  },
  "seguros_flujos_activos_elegibles": {
   "estado": "propuesta",
   "filas": 4691,
   "distintas": 4691,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "tramo_1_uf",
    "tramo_2_uf",
    "tramo_3_uf",
    "tramo_4_uf",
    "tramo_5_uf",
    "tramo_6_uf",
    "tramo_7_uf",
    "tramo_8_uf",
    "tramo_9_uf",
    "tramo_10_uf",
    "tipo_instrumento",
    "periodo"
   ],
   "declarada": false,
   "tipo_clave": "medidas",
   "texto": "Clave propuesta: 12 columnas, única sobre 4.691 filas. No estaba declarada: se midió sobre los datos publicados. Compuesta sobre todo por importes: sirve para deduplicar, no identifica una posición."
  },
  "seguros_fondos_mutuos": {
   "estado": "sin_clave",
   "filas": 101715,
   "distintas": 101709,
   "sobrantes": 6,
   "pct_repetidas": 0.0059,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 6 filas idénticas (0,006 % de 101.715). No sumes sin agrupar."
  },
  "seguros_garantias_derivados": {
   "estado": "sin_clave",
   "filas": 7032,
   "distintas": 7029,
   "sobrantes": 3,
   "pct_repetidas": 0.0427,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 3 filas idénticas (0,043 % de 7.032). No sumes sin agrupar."
  },
  "seguros_lista_entidades": {
   "estado": "ok",
   "filas": 86,
   "distintas": 86,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "sector",
    "rut_aseguradora"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: sector + rut_aseguradora — única sobre 86 filas."
  },
  "seguros_otras_inversiones": {
   "estado": "sin_clave",
   "filas": 46223,
   "distintas": 45947,
   "sobrantes": 276,
   "pct_repetidas": 0.5971,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 276 filas idénticas (0,6 % de 46.223). No sumes sin agrupar."
  },
  "seguros_pactos": {
   "estado": "sin_clave",
   "filas": 11795,
   "distintas": 11703,
   "sobrantes": 92,
   "pct_repetidas": 0.78,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 92 filas idénticas (0,8 % de 11.795). No sumes sin agrupar."
  },
  "seguros_prestamos": {
   "estado": "sin_datos",
   "filas": 0,
   "distintas": 0,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [],
   "declarada": false,
   "texto": "Sin filas publicadas: no hay clave que verificar."
  },
  "seguros_prestamos_relevantes": {
   "estado": "sin_datos",
   "filas": 0,
   "distintas": 0,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [],
   "declarada": false,
   "texto": "Sin filas publicadas: no hay clave que verificar."
  },
  "seguros_registros_tipo6": {
   "estado": "propuesta",
   "filas": 70,
   "distintas": 70,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "archivo_origen"
   ],
   "declarada": false,
   "tipo_clave": "identifica",
   "texto": "Clave propuesta: 1 columnas, única sobre 70 filas. No estaba declarada: se midió sobre los datos publicados."
  },
  "seguros_renta_fija": {
   "estado": "propuesta",
   "filas": 2517407,
   "distintas": 2517407,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "costo_amortizado_clp",
    "costo_amortizado_um",
    "valor_razonable_clp",
    "saldo_insoluto_deuda_um",
    "valor_nominal_vigente",
    "deterioro_clp",
    "deuda_garantia_informacion",
    "valor_final_m_clp",
    "valor_comercial_m_clp",
    "saldo_insoluto_deuda_m_clp",
    "valor_compra_clp",
    "porcentaje_valor_par",
    "item_operacion",
    "folio_operacion",
    "periodo"
   ],
   "declarada": false,
   "tipo_clave": "medidas",
   "texto": "Clave propuesta: 15 columnas, única sobre 2.517.407 filas. No estaba declarada: se midió sobre los datos publicados. Compuesta sobre todo por importes: sirve para deduplicar, no identifica una posición."
  },
  "seguros_renta_fija_relevante": {
   "estado": "propuesta",
   "filas": 2517407,
   "distintas": 2517407,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "costo_amortizado_clp",
    "valor_razonable_clp",
    "valor_nominal_vigente",
    "deterioro_clp",
    "valor_final_m_clp",
    "nemotecnico",
    "folio_operacion",
    "serie",
    "fecha_compra",
    "fecha_vencimiento",
    "item_operacion",
    "nombre_aseguradora",
    "periodo"
   ],
   "declarada": false,
   "tipo_clave": "identifica",
   "texto": "Clave propuesta: 13 columnas, única sobre 2.517.407 filas. No estaba declarada: se midió sobre los datos publicados."
  },
  "seguros_tablas_desarrollo": {
   "estado": "sin_clave",
   "filas": 2438111,
   "distintas": 2431067,
   "sobrantes": 7044,
   "pct_repetidas": 0.2889,
   "columnas": [],
   "declarada": false,
   "texto": "Sin clave: publica 7.044 filas idénticas (0,3 % de 2.438.111). No sumes sin agrupar."
  },
  "seguros_tablas_descriptores": {
   "estado": "propuesta",
   "filas": 10694,
   "distintas": 10694,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "codigo_nemotecnico",
    "fecha_emision",
    "tasa_descto",
    "tasa_emision",
    "fecha_opcion",
    "nro_flujos",
    "rut_del_emisor",
    "periodo",
    "nombre_aseguradora"
   ],
   "declarada": false,
   "tipo_clave": "identifica",
   "texto": "Clave propuesta: 9 columnas, única sobre 10.694 filas. No estaba declarada: se midió sobre los datos publicados."
  },
  "sistemas_pago_lista_entidades": {
   "estado": "ok",
   "filas": 19,
   "distintas": 19,
   "sobrantes": 0,
   "pct_repetidas": 0.0,
   "columnas": [
    "rut"
   ],
   "declarada": true,
   "tipo_clave": "identifica",
   "texto": "Clave verificada: rut — única sobre 19 filas."
  }
 }
};
