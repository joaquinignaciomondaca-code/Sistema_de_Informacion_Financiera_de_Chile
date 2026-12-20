"""IDs históricos que siguen siendo rutas válidas de resultados.

Los archivos alias sirven el resultado actual con el ID anterior y señalan su
ID canónico. El índice mantiene las consultas canónicas y publica este mapa.
"""

ALIAS_IDS_RESULTADOS: dict[str, str] = {
    "acciones-en-seguros-4057a4": "acciones-y-cuotas-de-fondos-en-seguros-4057a4",
    "acciones-con-mayor-inversion-ultimo-mes-m-3ccad2": (
        "acciones-y-cuotas-de-fondos-con-mayor-inversion--3ccad2"
    ),
    "evolucion-de-la-inversion-en-acciones-por-sector-e3ef3e": (
        "evolucion-de-acciones-y-cuotas-de-fondos-por-sec-e3ef3e"
    ),
}
