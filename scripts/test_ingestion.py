#!/usr/bin/env python3
"""Tests for ingestion scripts - validates normalization logic without external deps.

Run with: python3 -m pytest scripts/test_ingestion.py -v
"""
from __future__ import annotations

import json
import sys
import tempfile
from decimal import Decimal
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "scripts"))

# Import sector modules - only functions that actually exist and work without extra deps
from bancos.scripts.extract_cmf_bank_lines import (
    parse_amount,
    importe_normalizado,
    parse_account_model,
)
from bancos.scripts.normalizar_importes import (
    calcular,
    componente,
)

# RUT functions from pipelines/auto/rut.py
sys.path.insert(0, str(RAIZ / "pipelines" / "auto"))
from rut import (
    dv,
    dv_valido,
    cuerpo,
    con_dv,
    con_puntos,
)

# ============================================================
# TESTS: Bancos - CMF amount parsing
# ============================================================

class TestBancosAmountParsing:
    """Tests for CMF amount parsing (decimal comma, 15-digit integer)."""

    def test_parse_amount_decimal_comma(self):
        """Pre-2024-06 format: comma decimal -> returns with .00"""
        assert parse_amount("26458735676131,00") == "26458735676131.00"
        assert parse_amount("12345678901234,00") == "12345678901234.00"
        assert parse_amount("0,00") == "0.00"

    def test_parse_amount_integer_15(self):
        """Post-2024-06 format: 15-digit integer -> returns as-is"""
        assert parse_amount("025258284006864") == "25258284006864"
        assert parse_amount("000000000000001") == "1"
        assert parse_amount("100000000000000") == "100000000000000"

    def test_parse_amount_accepts_various_comma_formats(self):
        """parse_amount accepts comma decimal (not just .00)"""
        assert parse_amount("123,45") == "123.45"
        assert parse_amount("1000,00") == "1000.00"

    def test_parse_amount_accepts_dot_decimal(self):
        """parse_amount also accepts dot decimal (lenient)"""
        assert parse_amount("123.45") == "123.45"

    def test_parse_amount_invalid(self):
        """Invalid formats should raise ValueError"""
        with pytest.raises(ValueError):
            parse_amount("abc")
        with pytest.raises(ValueError):
            parse_amount("")

    def test_importe_normalizado_pre_2024(self):
        """4 amount fields (B1/B2), sum to CLP integer
        
        Note: importe_normalizado expects exactos already parsed by parse_amount
        """
        exactos = ["26458735676131.00", "0.00", "0.00", "0.00"]
        raw = ["26458735676131,00", "0,00", "0,00", "0,00"]
        result = importe_normalizado(exactos, raw)
        assert result["importe_clp"] == 26458735676131
        assert result["formato_monto_fuente"] == "decimal_coma"

    def test_importe_normalizado_post_2024(self):
        """4 amount fields, 15-digit integers"""
        exactos = ["25258284006864", "0", "0", "0"]
        raw = ["025258284006864", "000000000000000", "000000000000000", "000000000000000"]
        result = importe_normalizado(exactos, raw)
        assert result["importe_clp"] == 25258284006864
        assert result["formato_monto_fuente"] == "entero_15"

    def test_importe_normalizado_r1_single(self):
        """R1 has only 1 amount field"""
        exactos = ["1000000000000.00"]
        raw = ["1000000000000,00"]
        result = importe_normalizado(exactos, raw)
        assert result["importe_clp"] == 1000000000000
        assert result["formato_monto_fuente"] == "decimal_coma"

    def test_importe_normalizado_negative(self):
        """Negative amounts (losses) should be preserved"""
        exactos = ["-1000000000000.00", "0.00", "0.00", "0.00"]
        raw = ["-1000000000000,00", "0,00", "0,00", "0,00"]
        result = importe_normalizado(exactos, raw)
        assert result["importe_clp"] == -1000000000000


class TestBancosCalcular:
    """Tests for calcular function (from normalizar_importes)."""

    def test_calcular_sum_four_amounts(self):
        raw = ["26458735676131,00", "0,00", "0,00", "0,00"]
        importe, fraccionarios = calcular(raw)
        assert importe == 26458735676131
        assert fraccionarios == 0

    def test_calcular_single_amount_r1(self):
        raw = ["1000000000000,00"]
        importe, fraccionarios = calcular(raw)
        assert importe == 1000000000000
        assert fraccionarios == 0

    def test_calcular_negative_amounts(self):
        raw = ["-1000000000000,00", "0,00", "0,00", "0,00"]
        importe, fraccionarios = calcular(raw)
        assert importe == -1000000000000
        assert fraccionarios == 0


class TestRUTNormalization:
    """Tests for RUT normalization and validation (from pipelines/auto/rut.py)."""

    def test_dv_calculation(self):
        """Official modulo 11 DV algorithm"""
        assert dv("97004000") == "5"
        assert dv("98000100") == "8"  # Real DV for this RUT
        assert dv("76265736") == "8"
        assert dv("76240079") == "0"
        assert dv("76762250") == "3"

    def test_dv_valido_valid(self):
        assert dv_valido("97004000-5") is True
        assert dv_valido("97.004.000-5") is True
        assert dv_valido("98000100-8") is True  # Real DV is 8
        assert dv_valido("76265736-8") is True

    def test_dv_valido_invalid(self):
        assert dv_valido("97004000-6") is False
        assert dv_valido("98000100-5") is False
        assert dv_valido("12345678-9") is False

    def test_cuerpo_extraction(self):
        """Extract body from various formats"""
        assert cuerpo("97.004.000-5") == "97004000"
        assert cuerpo("97004000-5") == "97004000"
        assert cuerpo("97004000") == "97004000"
        assert cuerpo("98000100-8") == "98000100"

    def test_con_dv_format(self):
        """Format as body-DV"""
        assert con_dv("97004000") == "97004000-5"
        assert con_dv("97004000-5") == "97004000-5"
        assert con_dv("97.004.000-5") == "97004000-5"
        assert con_dv("98000100") == "98000100-8"  # Real DV is 8

    def test_con_puntos_format(self):
        """Format with thousand separators"""
        assert con_puntos("97004000") == "97.004.000-5"
        assert con_puntos("97004000-5") == "97.004.000-5"
        # RUNs (<6 digits) stay without dots
        assert con_puntos("12345") == "12345-5"  # 5 digits, no dots

    def test_rut_idempotent(self):
        """Normalization is idempotent"""
        assert con_dv(con_dv("97004000")) == con_dv("97004000")
        assert con_puntos(con_puntos("97004000")) == con_puntos("97004000")


class TestBancosParseAccountModel:
    """Tests for CMF account model parsing."""

    def test_parse_model_basic(self):
        text = "CUENTA\tRUBRO\tLINEA\tITEM\tGLOSA\n101010101\t1\t1\t1\tCaja"
        result = parse_account_model(text, "test.txt")
        assert "101010101" in result
        # Keys are lowercase with specific names
        assert result["101010101"]["glosa_cuenta"] == "Caja"

    def test_parse_model_multiple_rows(self):
        text = "CUENTA\tRUBRO\tLINEA\tITEM\tGLOSA\n101010101\t1\t1\t1\tCaja\n102010101\t1\t2\t1\tBanco Central"
        result = parse_account_model(text, "test.txt")
        assert len(result) == 2
        assert result["102010101"]["glosa_cuenta"] == "Banco Central"

    def test_parse_model_empty_raises(self):
        with pytest.raises(RuntimeError):
            parse_account_model("", "empty.txt")

    def test_parse_model_missing_headers_raises(self):
        text = "CUENTA\tRUBRO\n101010101\t1"
        with pytest.raises(RuntimeError):
            parse_account_model(text, "test.txt")


# ============================================================
# TESTS: Bancos Calcular (from normalizar_importes)
# ============================================================

class TestBancosCalcular:
    """Tests for calcular function (from normalizar_importes)."""

    def test_calcular_sum_four_amounts(self):
        raw = ["26458735676131,00", "0,00", "0,00", "0,00"]
        importe, fraccionarios = calcular(raw)
        assert importe == 26458735676131
        assert fraccionarios == 0

    def test_calcular_single_amount_r1(self):
        raw = ["1000000000000,00"]
        importe, fraccionarios = calcular(raw)
        assert importe == 1000000000000
        assert fraccionarios == 0

    def test_calcular_negative_amounts(self):
        raw = ["-1000000000000,00", "0,00", "0,00", "0,00"]
        importe, fraccionarios = calcular(raw)
        assert importe == -1000000000000
        assert fraccionarios == 0


# ============================================================
# TESTS: Integration - Full pipeline sample
# ============================================================

class TestPipelineIntegration:
    """Integration tests using real sample data."""

    @pytest.fixture
    def sample_bancos_b1_line(self):
        """Realistic B1 line from CMF"""
        return {
            "periodo": "2026-07",
            "rut_entidad": "98000100",
            "codigo_linea": "101010101",
            "monto_1": "26458735676131,00",  # CLP
            "monto_2": "0,00",
            "monto_3": "0,00",
            "monto_4": "0,00",
        }

    def test_b1_line_normalization(self, sample_bancos_b1_line):
        """Full normalization of a B1 line
        
        Flow: raw -> parse_amount -> importe_normalizado
        """
        raw_montos = [
            sample_bancos_b1_line["monto_1"],
            sample_bancos_b1_line["monto_2"],
            sample_bancos_b1_line["monto_3"],
            sample_bancos_b1_line["monto_4"],
        ]
        # First parse each amount
        exactos = [parse_amount(m) for m in raw_montos]
        result = importe_normalizado(exactos, raw_montos)
        assert result["importe_clp"] == 26458735676131
        assert result["formato_monto_fuente"] == "decimal_coma"

    def test_rut_consistency_across_sources(self):
        """RUT format should be consistent across CMF and SPensiones"""
        from rut import cuerpo
        # From CMF (format A with dots)
        rut_cmf = "97.004.000-5"
        # From SPensiones (format B without dots)
        rut_sp = "97004000-5"
        # Both should normalize to same body
        assert cuerpo(rut_cmf) == cuerpo(rut_sp)

    def test_amount_sign_preservation(self):
        """Negative amounts (losses) should be preserved"""
        loss_raw = ["-1000000000000,00", "0,00", "0,00", "0,00"]
        loss_exactos = [parse_amount(m) for m in loss_raw]
        result = importe_normalizado(loss_exactos, loss_raw)
        assert result["importe_clp"] == -1000000000000

    def test_rut_format_roundtrip(self):
        """RUT format roundtrip: A -> C -> B -> A"""
        from rut import con_puntos, cuerpo, con_dv
        original = "97.004.000-5"
        body = cuerpo(original)  # C
        b_format = con_dv(body)  # B
        a_format = con_puntos(body)  # A
        assert cuerpo(original) == cuerpo(b_format) == cuerpo(a_format)


# ============================================================
# Run as script
# ============================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])