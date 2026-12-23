"""Compuerta por monto y relectura de los últimos cierres, común a los flujos incrementales.

Por qué existe
--------------
Los publicadores leían cada cierre una sola vez y lo daban por bueno si traía el 90 % de las
**entidades** del anterior. Seguros 2026-10 se publicó sin Penta Vida, EuroAmerica y BNP Cardif:
estaba el 92 % de las compañías de vida, pero faltaba el 14 % de las inversiones, y como el mes ya
figuraba publicado nadie volvió a leerlo cuando la CMF completó el archivo.

Son dos defensas:

  * `evaluar()` compara **montos**. Rechaza una versión nueva si el total cae más de lo que ha
    caído nunca un mes completo, o si desaparece una entidad relevante y el total baja con ella.
    Que una entidad desaparezca y el total se mantenga es una fusión o un traspaso de cartera: la
    historia de seguros tiene más de diez, de hasta 12 % del sector, y ninguna debe detenerse.
  * `cierres_a_releer()` dice qué cierres publicados volver a leer. La versión releída se compara
    con la **publicada** del mismo cierre, no con el mes anterior: solo reemplaza si no pierde nada.

Los umbrales se fijaron con la historia publicada a 2026-12; `test_control_monto.py` los vuelve a
medir contra los Parquet del repositorio.
"""
from __future__ import annotations

import os
from typing import Iterable, Mapping

import pyarrow.parquet as pq

# Una entidad «relevante» pesa al menos esto en el total de referencia.
PARTICIPACION_MIN = 0.005
# Fracción del monto de los ausentes que debe faltar en el total para no atribuirlo a una fusión.
FALTANTE_NO_ABSORBIDO = 0.5


def sumar(filas: Iterable[Mapping], entidad: str, monto: str) -> dict[str, float]:
    """Suma `monto` por `entidad`. Las filas sin monto dejan a la entidad presente, con cero."""
    total: dict[str, float] = {}
    for f in filas:
        clave = f.get(entidad)
        if clave is None or clave == "":
            continue
        v = f.get(monto)
        v = 0.0 if v is None or v != v else float(v)
        total[str(clave)] = total.get(str(clave), 0.0) + v
    return total


def publicado(ruta, periodo: str, entidad: str, monto: str, extra: Iterable[str] = ()) -> list[dict]:
    """Filas (solo las columnas pedidas) de un cierre ya publicado; vacío si no existe."""
    if not ruta.exists():
        return []
    return pq.read_table(ruta, columns=[entidad, monto, *extra],
                         filters=[("periodo", "=", periodo)]).to_pylist()


def evaluar(referencia: Mapping[str, float], nuevo: Mapping[str, float], caida_max: float | None,
            participacion_min: float = PARTICIPACION_MIN) -> list[str]:
    """Motivos para no publicar `nuevo`; lista vacía si está completo respecto de `referencia`.

    `caida_max=None` desactiva la regla del total (carteras que oscilan mucho por sí solas) y deja
    solo la de entidades ausentes.
    """
    base, total = sum(referencia.values()), sum(nuevo.values())
    if base <= 0:
        return []
    caida = 1 - total / base
    ausentes = sorted(((m / base, e) for e, m in referencia.items()
                       if e not in nuevo and m / base >= participacion_min), reverse=True)
    detalle = ", ".join(f"{e} ({p:.1%})" for p, e in ausentes[:6])
    problemas = []
    if caida_max is not None and caida > caida_max:
        problemas.append(f"el total cae {caida:.1%} (máximo {caida_max:.0%})"
                         + (f"; faltan {detalle}" if ausentes else ""))
    elif ausentes and caida >= FALTANTE_NO_ABSORBIDO * sum(p for p, _ in ausentes):
        problemas.append(f"faltan {detalle} y el total baja {caida:.1%}: nadie absorbió esos montos")
    return problemas


def cierres_a_releer(periodos: Mapping[str, Mapping], n: int, exige_sal: bool = False) -> list[str]:
    """Los últimos `n` cierres publicados, del más antiguo al más nuevo.

    Con `exige_sal` se saltan los que no llevan `seudonimos_con_sal`: releer uno solo de ellos
    cambiaría sus seudónimos y lo dejaría sin enlazar con los demás. Esos esperan la rotación, que
    los rehace juntos.
    """
    if n <= 0:
        return []
    ultimos = sorted(periodos)[-n:]
    if exige_sal:
        ultimos = [p for p in ultimos if (periodos[p] or {}).get("seudonimos_con_sal")]
    return ultimos


def aviso(nivel: str, titulo: str, texto: str) -> None:
    """Lo mismo en consola y, en Actions, como anotación visible en el resumen."""
    print(f"{titulo}: {texto}")
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::{nivel} title={titulo}::" + texto.replace("%", "%25").replace("\n", "%0A")[:1500])
