#!/usr/bin/env python3
"""Prueba el recorrido público mínimo del SDK contra Pages y GitHub Raw."""
from __future__ import annotations

import hashlib
import tempfile

import sif_chile


def main() -> int:
    with sif_chile.connect() as sif:
        tablas = sif.tablas()
        if len(tablas) < 1:
            raise SystemExit("el SDK no encontró tablas en el contrato publicado")
        coincidencias = sif.buscar("IPC")
        if not any(o["id"] == "macro_inflacion_ipc" for o in coincidencias):
            raise SystemExit("la búsqueda del SDK por IPC no encontró macro_inflacion_ipc")
        filas_ipc = sif.sql("SELECT count(*) FROM macro_inflacion_ipc").fetchone()[0]
        if filas_ipc < 1:
            raise SystemExit("la consulta de macro_inflacion_ipc no devolvió filas desde GitHub Raw")
        filas = sif.sql("SELECT count(*) FROM afp_lista_entidades").fetchone()[0]
        if filas < 1:
            raise SystemExit("afp_lista_entidades no devolvió filas desde GitHub Raw")
        partes = sif.particiones("macro_uf")["particiones"]
        if not partes:
            raise SystemExit("macro_uf no declara particiones descargables")
        with tempfile.TemporaryDirectory(prefix="sif-sdk-descarga-") as temporal:
            rutas = sif.descargar("macro_uf", temporal)
            if len(rutas) != len(partes):
                raise SystemExit("la descarga de macro_uf no cubrió todas sus particiones")
            for ruta, parte in zip(rutas, partes):
                digest = hashlib.sha256(ruta.read_bytes()).hexdigest()
                if digest != parte["sha256"]:
                    raise SystemExit(f"hash incorrecto en la descarga de {ruta.name}")
        print(
            f"SDK publicado OK: {len(tablas)} tablas; búsqueda IPC -> macro_inflacion_ipc; "
            f"IPC={filas_ipc}; afp_lista_entidades={filas}; "
            f"macro_uf descargada y hash verificado"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
