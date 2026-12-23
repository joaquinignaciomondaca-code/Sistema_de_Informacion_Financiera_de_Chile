#!/usr/bin/env python3
"""Aplica la sal secreta a los seudónimos `EMI-` y `BIEN-` que se publicaron sin ella.

Un seudónimo sin sal se revierte probando RUT: el espacio es de unos diez millones. Este script
rota toda la serie publicada de una vez, sin red: `privacidad.salar()` parte del seudónimo sin sal,
que es lo que está en el Parquet. No cambia ninguna otra columna, ni el orden, ni la cantidad de
filas, y lo comprueba archivo por archivo antes de escribir.

Cada cierre rotado queda con `seudonimos_con_sal: true` en el manifiesto del sector. Esa marca hace
la rotación idempotente y habilita la relectura del cierre (`pipelines/auto/control_monto.py`).
Los manifiestos se escriben al final: si algo falla a medio camino hay que descartar los cambios
del árbol de trabajo (`git checkout -- docs/outputs`) y repetir, nunca continuar encima.

    SIF_PRIV_SALT=… python scripts/rotar_seudonimos.py            # informa
    SIF_PRIV_SALT=… python scripts/rotar_seudonimos.py --apply    # escribe
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

from pipelines.auto import estable, privacidad  # noqa: E402

SALIDAS = RAIZ / "docs" / "outputs"
# sector: [(tabla, columna, prefijo)]
OBJETIVOS = {
    "fi": [("cartera_nacional", "rut_emisor", "EMI-")],
    "seguros": [("bienes_raices", "property_id", "BIEN-"),
                ("bienes_raices_relevantes", "property_id", "BIEN-"),
                ("bienes_raices_arriendo", "property_id", "BIEN-")],
}


def rotar_tabla(tabla: pa.Table, columna: str, prefijo: str, sal: str, ya_rotados: set[str]) -> tuple[pa.Table, int]:
    """(tabla con `columna` rotada, filas cambiadas). Lanza ValueError si el resultado no es fiel."""
    antes = tabla.column(columna).to_pylist()
    periodos = tabla.column("periodo").to_pylist()
    cambia = [isinstance(v, str) and v.startswith(prefijo) and p not in ya_rotados
              for v, p in zip(antes, periodos)]
    mapa = {v: privacidad.salar(v, sal) for v, c in zip(antes, cambia) if c}
    # Dos seudónimos distintos no pueden terminar siendo el mismo: juntaría a dos personas.
    if len(set(mapa.values())) != len(mapa) or set(mapa.values()) & set(antes):
        raise ValueError(f"{columna}: la rotación produce identificadores repetidos")
    despues = [mapa[v] if c else v for v, c in zip(antes, cambia)]
    i = tabla.column_names.index(columna)
    nueva = tabla.set_column(i, tabla.schema.field(i), pa.array(despues, type=tabla.schema.field(i).type))
    if nueva.schema != tabla.schema or nueva.drop_columns([columna]) != tabla.drop_columns([columna]):
        raise ValueError(f"{columna}: cambió algo más que los seudónimos")
    return nueva, sum(cambia)


def rotar_sector(sector: str, sal: str, apply: bool) -> int:
    ruta_control = SALIDAS / sector / "manifest.json"
    control = json.loads(ruta_control.read_text(encoding="utf-8"))
    ya_rotados = {p for p, m in control["periodos"].items() if m.get("seudonimos_con_sal")}
    pendientes = len(control["periodos"]) - len(ya_rotados)
    total = 0
    for nombre, columna, prefijo in OBJETIVOS[sector]:
        for ruta in sorted((SALIDAS / sector / nombre).glob("*.parquet")):
            tabla = pq.read_table(ruta)
            if columna not in tabla.column_names or not tabla.num_rows:
                continue
            nueva, cambiadas = rotar_tabla(tabla, columna, prefijo, sal, ya_rotados)
            total += cambiadas
            if not cambiadas or not apply:
                continue
            tmp = ruta.with_suffix(".tmp")
            pq.write_table(nueva, tmp, compression="zstd", compression_level=9)
            if pq.read_table(tmp) != nueva:
                raise ValueError(f"{ruta}: el Parquet escrito no coincide con lo calculado")
            os.replace(tmp, ruta)
    if apply and pendientes:
        for meta in control["periodos"].values():
            meta["seudonimos_con_sal"] = True
        estable.escribir_json(ruta_control, control)
    print(f"{sector}: {total:,} filas {'rotadas' if apply else 'por rotar'}; "
          f"{pendientes} cierres sin marca de {len(control['periodos'])}")
    return total


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--apply", action="store_true", help="escribe los Parquet y los manifiestos")
    a = ap.parse_args(argv)
    sal = privacidad.sal_privada()
    if len(sal) < 16:
        ap.error("SIF_PRIV_SALT falta o tiene menos de 16 caracteres: con una sal adivinable la rotación no protege")
    for sector in OBJETIVOS:
        rotar_sector(sector, sal, a.apply)
    return 0


if __name__ == "__main__":
    sys.exit(main())
