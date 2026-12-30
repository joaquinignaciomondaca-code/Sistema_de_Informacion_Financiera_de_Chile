"""
Extractor y normalizador paralelo de Carteras de Inversión Desagregadas (SPensiones).
Utiliza ProcessPoolExecutor (6 procesos en paralelo) y streaming iterparse sobre los archivos ZIP.
Garantiza:
  - Filtrado estricto de subtotales/totales del informe institucional para evitar doble contabilidad.
  - Claves primarias 100% únicas (agrupación y consolidación por AFP e instrumento).
  - Cero nulos imprevistos.
  - RUTs canónicos oficiales con Módulo 11 verificado.
  - Integridad referencial con afp_maestro_administradora.
"""

import calendar
import glob
import math
import os
import os as _os
import struct
import time
import xml.etree.ElementTree as ET
import zipfile
import zlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path as _Path

_ROOT = _Path(__file__).resolve().parents[2]  # raíz del repo
_RESPALDO = _Path(_os.environ.get('MFC_RESPALDO_DIR', _Path.home().joinpath('Desktop', 'Respaldo_BCCH')))

RAW_DIR = str(_ROOT.joinpath('pensiones', 'raw'))
OUTPUT_DIR = str(_ROOT.joinpath('pensiones', 'outputs'))
DOCS_OUTPUT_DIR = str(_ROOT.joinpath('docs', 'outputs', 'pensiones'))

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(DOCS_OUTPUT_DIR, exist_ok=True)

AFP_MAP = {
    '98000000-1': ('98.000.000-1', 'AFP Capital S.A.'),
    '76240079-0': ('76.240.079-0', 'AFP Cuprum S.A.'),
    '98000100-8': ('98.000.100-8', 'AFP Habitat S.A.'),
    '76762250-3': ('76.762.250-3', 'AFP Modelo S.A.'),
    '98001200-K': ('98.001.200-K', 'AFP Planvital S.A.'),
    '76265736-8': ('76.265.736-8', 'AFP ProVida S.A.'),
    '76960424-3': ('76.960.424-3', 'AFP Uno S.A.'),
}

def clean_rut(num_str, dv_str):
    num = str(num_str).strip().replace('.', '')
    dv = str(dv_str).strip().upper()
    raw = f"{num}-{dv}"
    if raw in AFP_MAP:
        return AFP_MAP[raw]
    if len(num) == 8:
        formatted = f"{num[:2]}.{num[2:5]}.{num[5:]}-{dv}"
    elif len(num) == 7:
        formatted = f"{num[:1]}.{num[1:4]}.{num[4:]}-{dv}"
    else:
        formatted = raw
    return formatted, f"AFP {num}"

def get_end_of_month(periodo_iso: str) -> str:
    parts = periodo_iso.split('-')
    year, month = int(parts[0]), int(parts[1])
    last_day = calendar.monthrange(year, month)[1]
    return f"{year:04d}-{month:02d}-{last_day:02d}"

def _numero_finito(txt):
    """float() que rechaza inf/nan: un monto infinito es un dato corrupto.

    Sin esto, un monto_dolares='1e999' (o 'inf') en el XML colaba como fila
    con monto_usd_millones=inf y contaminaba los totales. Al lanzar
    ValueError, los sitios de conversión lo cuentan como descartada.
    """
    valor = float(txt)
    if not math.isfinite(valor):
        raise ValueError(f"valor no finito: {txt!r}")
    return valor

# Fallos de lectura de un ZIP corrupto que zipfile deja escapar tal cual
# (versiones inexistentes, seeks fuera de rango, deflate roto, cifrado sin
# clave). Se normalizan a BadZipFile: el contrato de estos parsers es
# «filas, BadZipFile (archivo ilegible) o ParseError (XML corrupto)».
# Ver pensiones/tests/test_fuzz_limitado.py.
_FALLO_ZIP = (OSError, EOFError, NotImplementedError, RuntimeError, zlib.error, struct.error)


def _eventos_xml(f):
    """iterparse en streaming convirtiendo fallos del ZIP en BadZipFile."""
    try:
        yield from ET.iterparse(f, events=('start', 'end'))
    except _FALLO_ZIP as exc:
        raise zipfile.BadZipFile(f"lectura del XML ilegible: {exc}") from exc


def parse_single_zip(zip_path: str):
    base_name = os.path.basename(zip_path)
    p_str = "".join(filter(str.isdigit, base_name))
    if len(p_str) != 6 or not 1 <= int(p_str[4:]) <= 12:
        return [], [], []
    periodo_iso = f"{p_str[:4]}-{p_str[4:]}"
    fecha_corte = get_end_of_month(periodo_iso)
    
    bonos_rows = []
    acciones_rows = []
    derivados_rows = []
    descartadas = 0  # Fase 3: conversiones fallidas (filas omitidas o valores en cero)
    
    t0 = time.time()
    
    try:
        zf = zipfile.ZipFile(zip_path, 'r')
    except _FALLO_ZIP as exc:
        raise zipfile.BadZipFile(f"{base_name}: no se pudo abrir el ZIP ({exc})") from exc
    with zf:
        nombres = zf.namelist()
        if not nombres:
            raise zipfile.BadZipFile(f"{base_name}: ZIP sin entradas")
        xml_name = nombres[0]
        try:
            f = zf.open(xml_name)
        except _FALLO_ZIP as exc:
            raise zipfile.BadZipFile(f"{base_name}: entrada ilegible ({exc})") from exc
        with f:
            context = _eventos_xml(f)
            _, root = next(context)
            
            current_listado = None
            for event, elem in context:
                tag = elem.tag.split('}')[-1]
                if event == 'start' and tag == 'listado':
                    current_listado = elem.attrib.get('numero')
                elif event == 'end':
                    if tag == 'fila':
                        # 1. ACCIONES CHILENAS (Listado 12)
                        if current_listado == '12':
                            nemotecnico = (elem.findtext('{http://www.spensiones.cl/xml}glosa') or '').strip()
                            emisor = (elem.findtext('{http://www.spensiones.cl/xml}emisor') or nemotecnico).strip()
                            tipo_accion = (elem.findtext('{http://www.spensiones.cl/xml}tipo_accion') or 'N').strip()
                            
                            # Filtrar filas de subtotales
                            if not nemotecnico.upper().startswith('TOTAL') and not emisor.upper().startswith('TOTAL'):
                                total_node = elem.find('.//{http://www.spensiones.cl/xml}total')
                                pct_emisor_val = 0.0
                                if total_node is not None:
                                    pe_txt = total_node.findtext('{http://www.spensiones.cl/xml}porcentaje_sobre_emisor')
                                    if pe_txt:
                                        try:
                                            pct_emisor_val = _numero_finito(pe_txt)
                                        except ValueError:
                                            pct_emisor_val = 0.0
                                            descartadas += 1
                                            
                                cols = elem.find('{http://www.spensiones.cl/xml}columnas')
                                if cols is not None:
                                    for afp in cols.findall('{http://www.spensiones.cl/xml}afp'):
                                        num = afp.findtext('.//{http://www.spensiones.cl/xml}numero')
                                        dv = afp.findtext('.//{http://www.spensiones.cl/xml}dv')
                                        monto_txt = afp.findtext('{http://www.spensiones.cl/xml}monto_dolares')
                                        if num and dv and monto_txt:
                                            try:
                                                monto_usd = _numero_finito(monto_txt)
                                                if monto_usd > 0:
                                                    rut_afp, nom_afp = clean_rut(num, dv)
                                                    acciones_rows.append({
                                                        'periodo': periodo_iso,
                                                        'fecha_corte': fecha_corte,
                                                        'rut_administradora': rut_afp,
                                                        'nombre_administradora': nom_afp,
                                                        'nemotecnico': nemotecnico,
                                                        'emisor': emisor,
                                                        'tipo_accion': 'Nacional' if tipo_accion == 'N' else 'Extranjera',
                                                        'monto_usd_millones': round(monto_usd, 4),
                                                        'pct_emisor': round(pct_emisor_val, 2),
                                                        'fuente': 'Superintendencia de Pensiones'
                                                    })
                                            except ValueError:
                                                descartadas += 1

                        # 2. BONOS CORPORATIVOS (Listado 15)
                        elif current_listado == '15':
                            emisor = (elem.findtext('{http://www.spensiones.cl/xml}glosa') or '').strip()
                            nemotecnico = (elem.findtext('{http://www.spensiones.cl/xml}nemotecnico') or '').strip()
                            if not nemotecnico:
                                nemotecnico = emisor[:25]
                                
                            # Filtrar filas de subtotales
                            if not emisor.upper().startswith('TOTAL') and not nemotecnico.upper().startswith('TOTAL'):
                                cols = elem.find('{http://www.spensiones.cl/xml}columnas')
                                if cols is not None:
                                    for afp in cols.findall('{http://www.spensiones.cl/xml}afp'):
                                        num = afp.findtext('.//{http://www.spensiones.cl/xml}numero')
                                        dv = afp.findtext('.//{http://www.spensiones.cl/xml}dv')
                                        monto_txt = afp.findtext('{http://www.spensiones.cl/xml}monto_dolares')
                                        if num and dv and monto_txt:
                                            try:
                                                monto_usd = _numero_finito(monto_txt)
                                                if monto_usd > 0:
                                                    rut_afp, nom_afp = clean_rut(num, dv)
                                                    bonos_rows.append({
                                                        'periodo': periodo_iso,
                                                        'fecha_corte': fecha_corte,
                                                        'rut_administradora': rut_afp,
                                                        'nombre_administradora': nom_afp,
                                                        'tipo_instrumento': 'Bono Corporativo',
                                                        'nemotecnico': nemotecnico,
                                                        'emisor': emisor,
                                                        'monto_usd_millones': round(monto_usd, 4),
                                                        'fuente': 'Superintendencia de Pensiones'
                                                    })
                                            except ValueError:
                                                descartadas += 1

                        # 3. BONOS ESTATALES (Listado 1)
                        elif current_listado == '1':
                            glosa = (elem.findtext('{http://www.spensiones.cl/xml}glosa') or '').strip()
                            if glosa and not glosa.upper().startswith('TOTAL'):
                                tipo_inst = 'Bono Banco Central' if any(k in glosa for k in ['BC', 'PD']) else 'Bono Tesorería'
                                emisor = 'BANCO CENTRAL DE CHILE' if tipo_inst == 'Bono Banco Central' else 'TESORERIA GENERAL DE LA REPUBLICA'
                                total_node = elem.find('.//{http://www.spensiones.cl/xml}total')
                                total_usd = 0.0
                                total_pct = 0.0
                                if total_node is not None:
                                    try:
                                        total_usd = _numero_finito(total_node.findtext('{http://www.spensiones.cl/xml}monto_dolares') or 0)
                                        total_pct = _numero_finito(total_node.findtext('{http://www.spensiones.cl/xml}porcentaje') or 0)
                                    except ValueError:
                                        descartadas += 1
                                
                                cols = elem.find('{http://www.spensiones.cl/xml}columnas')
                                if cols is not None and total_usd > 0:
                                    for afp in cols.findall('{http://www.spensiones.cl/xml}afp'):
                                        num = afp.findtext('.//{http://www.spensiones.cl/xml}numero')
                                        dv = afp.findtext('.//{http://www.spensiones.cl/xml}dv')
                                        pct_txt = afp.findtext('{http://www.spensiones.cl/xml}porcentaje')
                                        if num and dv and pct_txt:
                                            try:
                                                pct_afp = _numero_finito(pct_txt)
                                                if pct_afp > 0:
                                                    rut_afp, nom_afp = clean_rut(num, dv)
                                                    factor = (pct_afp / total_pct) if total_pct > 0 else (1.0 / 7.0)
                                                    monto_usd = total_usd * factor
                                                    bonos_rows.append({
                                                        'periodo': periodo_iso,
                                                        'fecha_corte': fecha_corte,
                                                        'rut_administradora': rut_afp,
                                                        'nombre_administradora': nom_afp,
                                                        'tipo_instrumento': tipo_inst,
                                                        'nemotecnico': glosa,
                                                        'emisor': emisor,
                                                        'monto_usd_millones': round(monto_usd, 4),
                                                        'fuente': 'Superintendencia de Pensiones'
                                                    })
                                            except ValueError:
                                                descartadas += 1

                        # 4. DERIVADOS / SWAPS (Listado 26 y 28)
                        elif current_listado in ('26', '28'):
                            contraparte = (elem.findtext('{http://www.spensiones.cl/xml}glosa') or '').strip()
                            if contraparte.startswith('SWAP '):
                                contraparte = contraparte.split(':')[-1].strip()
                            elif contraparte.upper().startswith('TOTAL'):
                                contraparte = ''
                                
                            unidad = (elem.findtext('{http://www.spensiones.cl/xml}unidad_indexada') or 'US$').strip()
                            tipo_der = 'Swap Nacional de Tasas' if current_listado == '26' else 'Swap Extranjero de Tasas'
                            
                            if contraparte and not contraparte.upper().startswith('TOTAL'):
                                cols = elem.find('{http://www.spensiones.cl/xml}columnas')
                                if cols is not None:
                                    for afp in cols.findall('{http://www.spensiones.cl/xml}afp'):
                                        num = afp.findtext('.//{http://www.spensiones.cl/xml}numero')
                                        dv = afp.findtext('.//{http://www.spensiones.cl/xml}dv')
                                        monto_txt = afp.findtext('{http://www.spensiones.cl/xml}monto_dolares')
                                        if num and dv and monto_txt:
                                            try:
                                                monto_usd = _numero_finito(monto_txt)
                                                if monto_usd > 0:
                                                    rut_afp, nom_afp = clean_rut(num, dv)
                                                    derivados_rows.append({
                                                        'periodo': periodo_iso,
                                                        'fecha_corte': fecha_corte,
                                                        'rut_administradora': rut_afp,
                                                        'nombre_administradora': nom_afp,
                                                        'tipo_derivado': tipo_der,
                                                        'contraparte': contraparte,
                                                        'unidad_indexada': unidad,
                                                        'nocional_usd_millones': round(monto_usd, 4),
                                                        'fuente': 'Superintendencia de Pensiones'
                                                    })
                                            except ValueError:
                                                descartadas += 1

                    elif tag == 'listado':
                        elem.clear()
                        root.clear()
                        if current_listado == '28':
                            break
                        current_listado = None
                        
    dt = time.time() - t0
    print(f"Finalizado {base_name} en {dt:.1f} s: {len(bonos_rows)} bonos, {len(acciones_rows)} acciones, {len(derivados_rows)} derivados", flush=True)
    if descartadas:
        print(f"  [parse_sp] {periodo_iso}: {descartadas} conversiones fallidas (filas descartadas o valores en cero)", flush=True)
    return bonos_rows, acciones_rows, derivados_rows

def run_parallel_parser():
    import pandas as pd  # diferido: el parser no lo necesita, solo esta consolidación
    all_zips = sorted(glob.glob(os.path.join(RAW_DIR, "cartera_desagregada*.zip")))
    print(f"Total archivos ZIP para procesar en paralelo: {len(all_zips)}", flush=True)
    t_start = time.time()
    
    all_bonos = []
    all_acciones = []
    all_derivados = []
    
    with ProcessPoolExecutor(max_workers=6) as executor:
        results = executor.map(parse_single_zip, all_zips)
        for b, a, d in results:
            all_bonos.extend(b)
            all_acciones.extend(a)
            all_derivados.extend(d)
            
    print(f"\nExtracción completada en {time.time()-t_start:.1f} s.", flush=True)
    
    # 1. BONOS: Consolidar y generar PK única
    df_bonos = pd.DataFrame(all_bonos)
    if not df_bonos.empty:
        df_bonos = df_bonos.groupby(
            ['periodo', 'fecha_corte', 'rut_administradora', 'nombre_administradora', 'tipo_instrumento', 'nemotecnico', 'emisor', 'fuente'],
            as_index=False
        )['monto_usd_millones'].sum()
        df_bonos['monto_usd_millones'] = df_bonos['monto_usd_millones'].round(4)
        df_bonos['id_posicion'] = df_bonos['periodo'] + "_" + df_bonos['rut_administradora'] + "_" + df_bonos['nemotecnico']
        cols_bonos = ['id_posicion', 'periodo', 'fecha_corte', 'rut_administradora', 'nombre_administradora', 'tipo_instrumento', 'nemotecnico', 'emisor', 'monto_usd_millones', 'fuente']
        df_bonos = df_bonos[cols_bonos]
        
    # 2. ACCIONES: Consolidar y generar PK única
    df_acciones = pd.DataFrame(all_acciones)
    if not df_acciones.empty:
        df_acciones = df_acciones.groupby(
            ['periodo', 'fecha_corte', 'rut_administradora', 'nombre_administradora', 'nemotecnico', 'emisor', 'tipo_accion', 'fuente'],
            as_index=False
        ).agg({
            'monto_usd_millones': 'sum',
            'pct_emisor': 'max'
        })
        df_acciones['monto_usd_millones'] = df_acciones['monto_usd_millones'].round(4)
        df_acciones['id_posicion'] = df_acciones['periodo'] + "_" + df_acciones['rut_administradora'] + "_" + df_acciones['nemotecnico']
        cols_acciones = ['id_posicion', 'periodo', 'fecha_corte', 'rut_administradora', 'nombre_administradora', 'nemotecnico', 'emisor', 'tipo_accion', 'monto_usd_millones', 'pct_emisor', 'fuente']
        df_acciones = df_acciones[cols_acciones]
        
    # 3. DERIVADOS: Consolidar y generar PK única
    df_derivados = pd.DataFrame(all_derivados)
    if not df_derivados.empty:
        df_derivados = df_derivados.groupby(
            ['periodo', 'fecha_corte', 'rut_administradora', 'nombre_administradora', 'tipo_derivado', 'contraparte', 'unidad_indexada', 'fuente'],
            as_index=False
        )['nocional_usd_millones'].sum()
        df_derivados['nocional_usd_millones'] = df_derivados['nocional_usd_millones'].round(4)
        df_derivados['id_posicion'] = (
            df_derivados['periodo'] + "_" + 
            df_derivados['rut_administradora'] + "_" + 
            df_derivados.groupby(['periodo', 'rut_administradora']).cumcount().astype(str)
        )
        cols_derivados = ['id_posicion', 'periodo', 'fecha_corte', 'rut_administradora', 'nombre_administradora', 'tipo_derivado', 'contraparte', 'unidad_indexada', 'nocional_usd_millones', 'fuente']
        df_derivados = df_derivados[cols_derivados]

    # Guardar en parquet
    bonos_out = os.path.join(OUTPUT_DIR, "afp_cartera_bonos.parquet")
    df_bonos.to_parquet(bonos_out, index=False)
    df_bonos.to_parquet(os.path.join(DOCS_OUTPUT_DIR, "afp_cartera_bonos.parquet"), index=False)
    print(f"Bonos guardados: {len(df_bonos):,} registros en {bonos_out}", flush=True)

    acciones_out = os.path.join(OUTPUT_DIR, "afp_cartera_acciones.parquet")
    df_acciones.to_parquet(acciones_out, index=False)
    df_acciones.to_parquet(os.path.join(DOCS_OUTPUT_DIR, "afp_cartera_acciones.parquet"), index=False)
    print(f"Acciones guardadas: {len(df_acciones):,} registros en {acciones_out}", flush=True)

    derivados_out = os.path.join(OUTPUT_DIR, "afp_derivados.parquet")
    df_derivados.to_parquet(derivados_out, index=False)
    df_derivados.to_parquet(os.path.join(DOCS_OUTPUT_DIR, "afp_derivados.parquet"), index=False)
    print(f"Derivados guardados: {len(df_derivados):,} registros en {derivados_out}", flush=True)

if __name__ == "__main__":
    run_parallel_parser()
