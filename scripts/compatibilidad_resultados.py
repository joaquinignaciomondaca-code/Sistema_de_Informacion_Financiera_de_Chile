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
    "cartera-nacional-por-tipo-de-instrumento-ultimo--2f4342": (
        "cartera-nacional-por-tipo-de-instrumento-ultimo--7f6daf"
    ),
    "fondos-mutuos-cartera-nacional-por-tipo-2f4342": (
        "fondos-mutuos-posiciones-por-tipo-sin-sumar-valo-449882"
    ),
    "cartera-nacional-por-tipo-de-instrumento-ultimo--9f57f6": (
        "cartera-nacional-por-tipo-de-instrumento-y-moned-af06e3"
    ),
    "fondos-de-inversion-cartera-nacional-por-tipo-ul-8e14eb": (
        "fondos-de-inversion-cartera-nacional-por-tipo-y--5736e9"
    ),
    "mayores-emisores-nacionales-ultimo-mes-4fa894": (
        "emisores-presentes-en-mas-fondos-nacionales-ulti-7e7cfd"
    ),
}
