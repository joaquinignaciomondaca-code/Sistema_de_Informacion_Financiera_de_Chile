"""Propiedades de GuardiaAST.validar bajo entradas arbitrarias (Hypothesis).

La guardia es la frontera de seguridad del servidor: su contrato duro es
que jamás explota ante texto arbitrario, que rechaza lo vacío y que solo
acepta lecturas sobre las relaciones del contrato. Los ataques concretos
viven en test_guardia.py; aquí se fija el contrato para todo texto.

El número de ejemplos está acotado (120) para que la suite siga rápida:
con 250 ejemplos manuales ya se ejercitó en la Fase 1 sin hallazgos.
"""

from __future__ import annotations

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from servidor.guardia import GuardiaAST


@pytest.fixture(scope="module")
def guardia_prop():
    """Guardia con una sola relación permitida, para las propiedades."""
    guardia = GuardiaAST(relaciones={"bancos_balance"})
    yield guardia
    guardia.cerrar()


@settings(max_examples=120, deadline=None)
@given(st.text(max_size=300))
def test_validar_nunca_explota(guardia_prop, texto):
    """Ante cualquier texto devuelve (bool, str); nunca lanza."""
    ok, motivo = guardia_prop.validar(texto)
    assert isinstance(ok, bool)
    assert isinstance(motivo, str)


@settings(max_examples=120, deadline=None)
@given(st.text(max_size=120).filter(lambda s: not s.strip()))
def test_rechaza_vacio_o_solo_espacios(guardia_prop, texto):
    """Lo vacío (o solo espacios) siempre se rechaza con motivo."""
    ok, motivo = guardia_prop.validar(texto)
    assert not ok
    assert motivo


@settings(max_examples=120, deadline=None)
@given(st.from_regex(r"[A-Za-z_][A-Za-z0-9_]{0,24}", fullmatch=True))
def test_acepta_solo_la_relacion_del_contrato(guardia_prop, identificador):
    """`SELECT * FROM <id>` se acepta si y solo si <id> es la relación."""
    ok, _motivo = guardia_prop.validar(f"SELECT * FROM {identificador}")
    assert ok == (identificador.lower() == "bancos_balance")
