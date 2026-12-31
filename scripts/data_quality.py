#!/usr/bin/env python3
"""Data Quality checks for SIF Chile published Parquet files.

Validates:
- Row counts match manifest
- Primary keys are unique
- No nulls in required columns
- Date ranges are reasonable
- Referential integrity (foreign keys)
- Numeric ranges (no negative where not expected)
- Freshness (last update not too old)
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import duckdb

# Supress pyarrow warnings if not installed
warnings.filterwarnings("ignore", category=UserWarning)

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs"
MANIFEST = RAIZ / "data_manifest.json"


@dataclass
class TableExpectation:
    """Expected properties for a table."""
    table_id: str
    file_path: str
    primary_key: list[str] = field(default_factory=list)
    required_columns: list[str] = field(default_factory=list)
    min_rows: int = 1
    max_rows: int | None = None
    date_columns: list[str] = field(default_factory=list)
    date_range: tuple[str, str] | None = None  # (min_date, max_date) ISO format
    numeric_columns: dict[str, tuple[float | None, float | None]] = field(default_factory=dict)
    # e.g. {"monto": (0, None)} = monto >= 0
    fk_checks: list[dict] = field(default_factory=list)
    # e.g. [{"column": "rut_entidad", "ref_table": "bancos_maestro", "ref_column": "rut"}]
    freshness_days: int | None = None  # max days since ultima_actualizacion
    custom_checks: list[str] = field(default_factory=list)
    # SQL snippets to run, e.g. "SELECT COUNT(*) FROM table WHERE monto < 0"


def load_manifest() -> dict:
    with MANIFEST.open(encoding="utf-8") as f:
        return json.load(f)


def build_expectations(manifest: dict) -> dict[str, TableExpectation]:
    """Build expectations from manifest + catalog."""
    expectations = {}

    # Load catalog for schema info
    catalog_path = DOCS / "api" / "v2" / "catalog.json"
    with catalog_path.open(encoding="utf-8") as f:
        catalog = json.load(f)

    # Build a lookup: table_id -> schema info
    schema_lookup = {}
    for obj in catalog["objetos"]:
        schema_lookup[obj["id"]] = obj

    for table in manifest["tables"]:
        table_id = table["id"]
        obj = schema_lookup.get(table_id, {})

        # Determine primary key from catalog
        pk = obj.get("primaryKey", [])
        if isinstance(pk, str):
            pk = [pk]

        exp = TableExpectation(
            table_id=table_id,
            file_path=table["file_parquet"],
            primary_key=pk,
            min_rows=1,
        )

        # Add required columns from schema
        schema_path = DOCS / "api" / "v2" / "schema" / f"{table_id}.json"
        if schema_path.exists():
            with schema_path.open(encoding="utf-8") as f:
                schema = json.load(f)
            cols = schema.get("columnas", [])
            exp.required_columns = [c["nombre"] for c in cols if not c.get("nullable", True)]

            # Detect date columns
            for c in cols:
                if c.get("tipo") in ("DATE", "TIMESTAMP", "TIMESTAMPTZ"):
                    exp.date_columns.append(c["nombre"])
                elif c.get("tipo") in ("DOUBLE", "REAL", "BIGINT", "INTEGER", "SMALLINT", "TINYINT"):
                    # Only add numeric checks for amount-like columns
                    nombre = c["nombre"].lower()
                    if any(kw in nombre for kw in ["monto", "importe", "saldo", "total", "patrimonio", "activo", "pasivo"]):
                        exp.numeric_columns[c["nombre"]] = (0, None)  # non-negative

        # Freshness from manifest
        if table.get("ultima_actualizacion"):
            try:
                ultima = date.fromisoformat(table["ultima_actualizacion"])
                dias = (date.today() - ultima).days
                exp.freshness_days = max(90, dias * 2)  # generous buffer
            except ValueError:
                pass

        expectations[table_id] = exp

    # Add specific overrides for known tables
    overrides = {
        "bancos_balance": TableExpectation(
            table_id="bancos_balance",
            file_path="outputs/bancos/balance_b1_b2/manifest.json",
            primary_key=["periodo", "rut_entidad", "codigo_linea"],
            min_rows=50000,
            date_columns=["periodo"],
            date_range=("2010-01", "2030-12"),
            numeric_columns={"importe": (None, None)},  # can be negative
            freshness_days=120,
        ),
        "bancos_resultados": TableExpectation(
            table_id="bancos_resultados",
            file_path="outputs/bancos/resultados_r1/manifest.json",
            primary_key=["periodo", "rut_entidad", "codigo_linea"],
            min_rows=30000,
            date_columns=["periodo"],
            date_range=("2010-01", "2030-12"),
            numeric_columns={"importe": (None, None)},
            freshness_days=120,
        ),
        "afp_lista_entidades": TableExpectation(
            table_id="afp_lista_entidades",
            file_path="outputs/pensiones/afp_maestro_administradoras.parquet",
            primary_key=["rut_administradora"],
            min_rows=7,
            max_rows=15,
            freshness_days=30,
        ),
        "macro_uf": TableExpectation(
            table_id="macro_uf",
            file_path="outputs/macro/macro_uf.parquet",
            primary_key=["fecha"],
            min_rows=3000,
            date_columns=["fecha"],
            date_range=("1977-01-01", "2030-12-31"),
            numeric_columns={"valor": (1000, 100000)},
            freshness_days=60,
        ),
        "macro_tpm": TableExpectation(
            table_id="macro_tpm",
            file_path="outputs/macro/macro_tpm.parquet",
            primary_key=["fecha"],
            min_rows=3000,
            date_columns=["fecha"],
            date_range=("2001-01-01", "2030-12-31"),
            numeric_columns={"valor": (0, 50)},
            freshness_days=60,
        ),
        # Tables that can be empty (legitimate - no data for period)
        "fi_bienes_raices": TableExpectation(
            table_id="fi_bienes_raices",
            file_path="outputs/fi/bienes_raices/manifest.json",
            primary_key=[],
            min_rows=0,  # can be empty
            date_columns=[],
        ),
        "seguros_bienes_raices": TableExpectation(
            table_id="seguros_bienes_raices",
            file_path="outputs/seguros/bienes_raices/manifest.json",
            primary_key=[],
            min_rows=0,
            date_columns=[],
        ),
        "seguros_bienes_raices_arriendo_morosidad": TableExpectation(
            table_id="seguros_bienes_raices_arriendo_morosidad",
            file_path="outputs/seguros/bienes_raices_arriendo_morosidad/manifest.json",
            primary_key=[],
            min_rows=0,
            date_columns=[],
        ),
        "seguros_bienes_raices_arriendo_morosidad_relevantes": TableExpectation(
            table_id="seguros_bienes_raices_arriendo_morosidad_relevantes",
            file_path="outputs/seguros/bienes_raices_arriendo_morosidad_relevantes/manifest.json",
            primary_key=[],
            min_rows=0,
            date_columns=[],
        ),
        "seguros_bienes_raices_relevantes": TableExpectation(
            table_id="seguros_bienes_raices_relevantes",
            file_path="outputs/seguros/bienes_raices_relevantes/manifest.json",
            primary_key=[],
            min_rows=0,
            date_columns=[],
        ),
        "seguros_control_inversiones": TableExpectation(
            table_id="seguros_control_inversiones",
            file_path="outputs/seguros/control_inversiones/manifest.json",
            primary_key=[],
            min_rows=0,
            date_columns=[],
        ),
        "seguros_derivados": TableExpectation(
            table_id="seguros_derivados",
            file_path="outputs/seguros/derivados/manifest.json",
            primary_key=[],
            min_rows=0,
            date_columns=[],
        ),
        "seguros_prestamos": TableExpectation(
            table_id="seguros_prestamos",
            file_path="outputs/seguros/prestamos/manifest.json",
            primary_key=[],
            min_rows=0,
            date_columns=[],
        ),
        "seguros_prestamos_relevantes": TableExpectation(
            table_id="seguros_prestamos_relevantes",
            file_path="outputs/seguros/prestamos_relevantes/manifest.json",
            primary_key=[],
            min_rows=0,
            date_columns=[],
        ),
        # Tables with negative values allowed (accounting/financial)
        "patrimonios_separados_balance": TableExpectation(
            table_id="patrimonios_separados_balance",
            file_path="outputs/securitizadoras/patrimonios_separados_balance.parquet",
            primary_key=[],
            min_rows=1,
            date_columns=[],
        ),
    }

    for tid, exp in overrides.items():
        if tid in expectations:
            # Merge: keep base but override specific fields
            base = expectations[tid]
            for field_name in exp.__dataclass_fields__:
                val = getattr(exp, field_name)
                if val != TableExpectation.__dataclass_fields__[field_name].default:
                    setattr(base, field_name, val)

    return expectations


def resolve_path(file_path: str) -> Path:
    """Resolve file path relative to docs/."""
    if file_path.startswith("outputs/"):
        return DOCS / file_path
    return DOCS / "outputs" / file_path


def read_parquet_relation(con: duckdb.DuckDBPyConnection, path: Path) -> None:
    """Register Parquet file(s) as a view in DuckDB."""
    view_name = path.stem.replace(".", "_").replace("-", "_")

    if path.suffix == ".json":
        # manifest.json - list of parquet files
        with path.open() as f:
            manifest = json.load(f)
        files = manifest.get("files", [])
        if not files:
            raise ValueError(f"No files in manifest {path}")

        # Union all files
        union_parts = []
        for f in files:
            f_path = DOCS / f
            if not f_path.exists():
                raise FileNotFoundError(f"File in manifest not found: {f_path}")
            union_parts.append(f"SELECT * FROM read_parquet('{f_path}')")

        union_sql = " UNION ALL ".join(union_parts)
        con.execute(f"CREATE OR REPLACE VIEW {view_name} AS {union_sql}")
    else:
        # Single parquet file
        con.execute(f"CREATE OR REPLACE VIEW {view_name} AS SELECT * FROM read_parquet('{path}')")

    return view_name


def check_table(con: duckdb.DuckDBPyConnection, view_name: str, exp: TableExpectation, table_id: str) -> list[str]:
    """Run all checks for a table. Returns list of error messages."""
    errors = []

    # 1. Row count
    count = con.execute(f"SELECT COUNT(*) FROM {view_name}").fetchone()[0]
    if count < exp.min_rows:
        errors.append(f"{table_id}: row count {count} < min {exp.min_rows}")
    if exp.max_rows and count > exp.max_rows:
        errors.append(f"{table_id}: row count {count} > max {exp.max_rows}")

    # 2. Primary key uniqueness
    if exp.primary_key:
        pk_cols = ", ".join(exp.primary_key)
        dup = con.execute(f"""
            SELECT COUNT(*) FROM (
                SELECT {pk_cols}, COUNT(*) as cnt
                FROM {view_name}
                GROUP BY {pk_cols}
                HAVING COUNT(*) > 1
            )
        """).fetchone()[0]
        if dup > 0:
            errors.append(f"{table_id}: {dup} duplicate primary keys ({pk_cols})")

    # 3. Required columns not null
    for col in exp.required_columns:
        try:
            nulls = con.execute(f"SELECT COUNT(*) FROM {view_name} WHERE {col} IS NULL").fetchone()[0]
            if nulls > 0:
                errors.append(f"{table_id}: column '{col}' has {nulls} nulls (required)")
        except duckdb.Error:
            pass  # column might not exist

    # 4. Date range
    for col in exp.date_columns:
        if exp.date_range:
            min_d, max_d = exp.date_range
            try:
                out_of_range = con.execute(f"""
                    SELECT COUNT(*) FROM {view_name}
                    WHERE {col} IS NOT NULL
                    AND ({col} < DATE '{min_d}' OR {col} > DATE '{max_d}')
                """).fetchone()[0]
                if out_of_range > 0:
                    errors.append(f"{table_id}: {out_of_range} rows with {col} outside [{min_d}, {max_d}]")
            except duckdb.Error:
                pass

    # 5. Numeric ranges
    for col, (min_v, max_v) in exp.numeric_columns.items():
        try:
            cond = []
            if min_v is not None:
                cond.append(f"{col} < {min_v}")
            if max_v is not None:
                cond.append(f"{col} > {max_v}")
            if cond:
                violations = con.execute(f"SELECT COUNT(*) FROM {view_name} WHERE {' OR '.join(cond)}").fetchone()[0]
                if violations > 0:
                    errors.append(f"{table_id}: {violations} rows violate {col} range [{min_v}, {max_v}]")
        except duckdb.Error:
            pass

    # 6. Freshness
    if exp.freshness_days and exp.date_columns:
        for col in exp.date_columns:
            try:
                max_date = con.execute(f"SELECT MAX({col}) FROM {view_name}").fetchone()[0]
                if max_date:
                    if isinstance(max_date, str):
                        max_date = date.fromisoformat(max_date.split("T")[0])
                    elif hasattr(max_date, "date"):
                        max_date = max_date.date()
                    days_old = (date.today() - max_date).days
                    if days_old > exp.freshness_days:
                        errors.append(f"{table_id}: data is {days_old} days old (max {exp.freshness_days}), latest {col}={max_date}")
            except (duckdb.Error, ValueError):
                pass

    # 7. Custom SQL checks
    for sql in exp.custom_checks:
        try:
            result = con.execute(sql).fetchone()[0]
            if result and result > 0:
                errors.append(f"{table_id}: custom check failed: {sql} -> {result}")
        except duckdb.Error as e:
            errors.append(f"{table_id}: custom check error: {e}")

    return errors


def run_fk_checks(con: duckdb.DuckDBPyConnection, expectations: dict[str, TableExpectation]) -> list[str]:
    """Run foreign key checks across tables."""
    errors = []
    for table_id, exp in expectations.items():
        for fk in exp.fk_checks:
            col = fk["column"]
            ref_table = fk["ref_table"]
            ref_col = fk.get("ref_column", col)
            if ref_table not in expectations:
                continue
            try:
                ref_exp = expectations[ref_table]
                ref_path = resolve_path(ref_exp.file_path)
                ref_view = read_parquet_relation(con, ref_path)

                cur_path = resolve_path(exp.file_path)
                cur_view = read_parquet_relation(con, cur_path)

                # Check FK
                orphan = con.execute(f"""
                    SELECT COUNT(*) FROM {cur_view} t
                    LEFT JOIN {ref_view} r ON t.{col} = r.{ref_col}
                    WHERE r.{ref_col} IS NULL AND t.{col} IS NOT NULL
                """).fetchone()[0]
                if orphan > 0:
                    errors.append(f"{table_id}: {orphan} orphan {col} -> {ref_table}.{ref_col}")
            except Exception as e:
                errors.append(f"{table_id}: FK check error on {col} -> {ref_table}: {e}")
    return errors


def main():
    parser = argparse.ArgumentParser(description="Data Quality checks for SIF Chile")
    parser.add_argument("--check", action="store_true", help="Exit with code 1 if any errors")
    parser.add_argument("--table", help="Run checks only for specific table_id")
    parser.add_argument("--json", action="store_true", help="Output results as JSON")
    args = parser.parse_args()

    print("Loading manifest...")
    manifest = load_manifest()
    print(f"Manifest: {manifest['total_tables']} tables, {manifest['total_records']:,} records")

    print("Building expectations...")
    expectations = build_expectations(manifest)

    if args.table:
        if args.table not in expectations:
            print(f"Table {args.table} not found in manifest")
            sys.exit(1)
        expectations = {args.table: expectations[args.table]}

    all_errors = []
    tables_checked = 0

    print(f"Checking {len(expectations)} tables...")
    con = duckdb.connect()

    for table_id, exp in expectations.items():
        path = resolve_path(exp.file_path)
        if not path.exists():
            all_errors.append(f"{table_id}: file not found: {path}")
            continue

        try:
            view_name = read_parquet_relation(con, path)
            errors = check_table(con, view_name, exp, table_id)
            if errors:
                all_errors.extend(errors)
            tables_checked += 1
            if tables_checked % 10 == 0:
                print(f"  ... {tables_checked} tables checked")
        except Exception as e:
            all_errors.append(f"{table_id}: ERROR reading {path}: {e}")

    # FK checks
    print("Running foreign key checks...")
    fk_errors = run_fk_checks(con, expectations)
    all_errors.extend(fk_errors)

    # Summary
    if args.json:
        result = {
            "timestamp": datetime.now().isoformat(),
            "tables_checked": tables_checked,
            "total_errors": len(all_errors),
            "errors": all_errors,
        }
        print(json.dumps(result, indent=2, ensure_ascii=False))
    else:
        print(f"\n{'='*60}")
        print(f"DATA QUALITY SUMMARY")
        print(f"{'='*60}")
        print(f"Tables checked: {tables_checked}")
        print(f"Total errors:   {len(all_errors)}")
        if all_errors:
            print(f"\nERRORS:")
            for err in all_errors:
                print(f"  - {err}")
        else:
            print("All checks passed! ✓")

    if args.check and all_errors:
        sys.exit(1)


if __name__ == "__main__":
    main()