#!/usr/bin/env python3
"""Prueba el recorrido público mínimo del SDK contra Pages y GitHub Raw."""
from __future__ import annotations

import sif_chile


def main() -> int:
    with sif_chile.connect() as sif:
        tablas = sif.tablas()
        if len(tablas) < 1:
            raise SystemExit("el SDK no encontró tablas en el contrato publicado")
        filas = sif.sql("SELECT count(*) FROM afp_lista_entidades").fetchone()[0]
        if filas < 1:
            raise SystemExit("afp_lista_entidades no devolvió filas desde GitHub Raw")
        print(f"SDK publicado OK: {len(tablas)} tablas; afp_lista_entidades={filas} filas")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
