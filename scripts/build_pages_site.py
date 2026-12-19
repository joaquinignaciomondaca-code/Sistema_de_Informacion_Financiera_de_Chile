#!/usr/bin/env python3
"""Prepara el artefacto de GitHub Pages sin los Parquet almacenados en Raw."""
from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs"
TARGET = ROOT / ".pages-site"


def ignorar(directorio: str, nombres: list[str]) -> set[str]:
    carpeta = Path(directorio)
    try:
        en_outputs = carpeta.is_relative_to(SOURCE / "outputs")
    except AttributeError:  # Compatibilidad con Python anterior a 3.9
        en_outputs = str(carpeta).startswith(str(SOURCE / "outputs"))
    return {nombre for nombre in nombres if en_outputs and nombre.lower().endswith(".parquet")}


def main() -> int:
    if not SOURCE.is_dir():
        raise SystemExit(f"No existe el sitio fuente: {SOURCE}")
    if TARGET.is_symlink() or TARGET.parent != ROOT:
        raise SystemExit(f"Destino inseguro: {TARGET}")
    if TARGET.exists():
        shutil.rmtree(TARGET)
    shutil.copytree(SOURCE, TARGET, ignore=ignorar)
    parquet = [p for p in TARGET.rglob("*") if p.is_file() and p.suffix.lower() == ".parquet"]
    if parquet:
        raise SystemExit(f"El artefacto contiene Parquet inesperados: {parquet[:5]}")
    archivos = [p for p in TARGET.rglob("*") if p.is_file()]
    peso = sum(p.stat().st_size for p in archivos)
    print(f"Artefacto listo: {peso / 1024**2:.1f} MiB · {len(archivos):,} archivos · 0 Parquet")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
