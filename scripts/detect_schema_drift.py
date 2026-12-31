#!/usr/bin/env python3
"""Schema Drift Detector for SIF Chile data sources.

Compares current source headers/columns against registered contracts.
Creates GitHub Issue if drift detected.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any

import requests

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs"
CONTRACTS = RAIZ / "scripts" / "contracts"  # expected schemas per source

# Source definitions: where to fetch sample/headers
SOURCES = {
    "cmf_bancos_b1": {
        "url": "https://www.cmfchile.cl/institucional/estadisticas/estadisticas_bancos.php",
        "description": "CMF Bancos - Balances B1/B2 (TXT)",
        "parser": "txt_fixed_width",
        "expected_file": CONTRACTS / "cmf_bancos_b1_columns.json",
    },
    "cmf_bancos_r1": {
        "url": "https://www.cmfchile.cl/institucional/estadisticas/estadisticas_bancos.php",
        "description": "CMF Bancos - Resultados R1 (TXT)",
        "parser": "txt_fixed_width",
        "expected_file": CONTRACTS / "cmf_bancos_r1_columns.json",
    },
    "cmf_seguro_xbrl": {
        "url": "https://www.cmfchile.cl/institucional/estadisticas/estadisticas_seguros.php",
        "description": "CMF Seguros - XBRL Taxonomy",
        "parser": "xbrl_taxonomy",
        "expected_file": CONTRACTS / "cmf_seguro_xbrl_columns.json",
    },
    "cmf_agf_ifrs": {
        "url": "https://www.cmfchile.cl/institucional/estadisticas/estadisticas_ifrs.php",
        "description": "CMF AGF - IFRS Estados Financieros (TXT)",
        "parser": "txt_fixed_width",
        "expected_file": CONTRACTS / "cmf_agf_ifrs_columns.json",
    },
    "bcentral_sdmxs": {
        "url": "https://si3.bcentral.cl/SieteRestWS/SieteRestWS.ashx",
        "description": "Banco Central - Series Macroeconómicas (SDMX/JSON)",
        "parser": "sdmx_json",
        "expected_file": CONTRACTS / "bcentral_sdmxs_columns.json",
    },
    "spensiones_vcf": {
        "url": "https://www.spensiones.cl/apps/valorCuotaFondo/vcfAFP.php",
        "description": "SPensiones - Valor Cuota AFP (CSV/HTML)",
        "parser": "html_table",
        "expected_file": CONTRACTS / "spensiones_vcf_columns.json",
    },
}


def load_expected_columns(path: Path) -> list[str]:
    """Load expected column names from contract file."""
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    return data.get("columns", [])


def save_contract(path: Path, columns: list[str], source_key: str):
    """Save/update contract file with current columns."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "source": source_key,
        "updated_at": datetime.now().isoformat(),
        "columns": columns,
        "column_count": len(columns),
    }
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"  📝 Contract updated: {path}")


def fetch_cmf_txt_sample(url: str) -> list[str]:
    """Fetch CMF TXT and extract column headers from first line."""
    # CMF publishes TXT with fixed-width columns, first line has headers
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    lines = resp.text.splitlines()
    if not lines:
        return []
    # CMF format: first line has column names separated by spaces/tabs
    first = lines[0].strip()
    # Try to split by multiple spaces or tabs
    cols = [c for c in first.split() if c]
    return cols


def fetch_html_table_columns(url: str) -> list[str]:
    """Fetch HTML page and extract table headers."""
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    # Simple extraction - look for <th> tags
    import re
    th_matches = re.findall(r"<th[^>]*>(.*?)</th>", resp.text, re.IGNORECASE | re.DOTALL)
    cols = []
    for m in th_matches:
        clean = re.sub(r"<[^>]+>", "", m).strip()
        if clean:
            cols.append(clean)
    return cols


def fetch_sdmx_columns(url: str) -> list[str]:
    """Fetch SDMX-JSON and extract dimension/attribute names."""
    resp = requests.get(url, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    # SDMX structure varies; extract key names from structure
    cols = []
    if "structure" in data:
        for dim in data["structure"].get("dimensions", {}).get("observation", []):
            cols.append(dim.get("id", ""))
        for attr in data["structure"].get("attributes", {}).get("observation", []):
            cols.append(attr.get("id", ""))
    return [c for c in cols if c]


def get_current_columns(source_key: str, source_def: dict) -> list[str]:
    """Fetch current columns from source based on parser type."""
    parser = source_def["parser"]
    url = source_def["url"]

    try:
        if parser == "txt_fixed_width":
            return fetch_cmf_txt_sample(url)
        elif parser == "html_table":
            return fetch_html_table_columns(url)
        elif parser == "sdmx_json":
            return fetch_sdmx_columns(url)
        elif parser == "xbrl_taxonomy":
            # XBRL is complex; for now return empty to force manual contract
            print(f"  ⚠️  XBRL taxonomy parsing not implemented for {source_key}")
            return []
        else:
            print(f"  ❌ Unknown parser: {parser}")
            return []
    except Exception as e:
        print(f"  ❌ Error fetching {source_key}: {e}")
        return []


def compare_columns(expected: list[str], actual: list[str]) -> dict[str, Any]:
    """Compare expected vs actual columns."""
    expected_set = set(expected)
    actual_set = set(actual)

    added = sorted(actual_set - expected_set)
    removed = sorted(expected_set - actual_set)
    unchanged = sorted(expected_set & actual_set)

    # Also detect renames (heuristic: similar names)
    renamed = []
    for rem in removed:
        for add in added:
            if similar(rem, add):
                renamed.append({"from": rem, "to": add})
                added.remove(add)
                removed.remove(rem)
                break

    return {
        "added": added,
        "removed": removed,
        "renamed": renamed,
        "unchanged": unchanged,
        "has_drift": len(added) > 0 or len(removed) > 0 or len(renamed) > 0,
    }


def similar(a: str, b: str, threshold: float = 0.8) -> bool:
    """Simple similarity check (Jaccard on bigrams)."""
    def bigrams(s: str) -> set[str]:
        s = s.lower().replace("_", " ").replace("-", " ")
        return {s[i:i+2] for i in range(len(s)-1)}
    sa, sb = bigrams(a), bigrams(b)
    if not sa or not sb:
        return False
    return len(sa & sb) / len(sa | sb) >= threshold


def create_github_issue(source_key: str, diff: dict, source_def: dict) -> bool:
    """Create GitHub Issue via gh CLI if drift detected."""
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("  ⚠️  GITHUB_TOKEN not set, skipping issue creation")
        return False

    title = f"🔴 Schema Drift Detected: {source_def['description']}"
    body = f"""## Schema Drift Alert

**Source**: {source_def['description']} (`{source_key}`)
**Detected**: {datetime.now().isoformat()}
**URL**: {source_def['url']}

### Changes

"""

    if diff["added"]:
        body += f"**➕ Added columns ({len(diff['added'])})**:\n"
        for c in diff["added"]:
            body += f"- `{c}`\n"
        body += "\n"

    if diff["removed"]:
        body += f"**➖ Removed columns ({len(diff['removed'])})**:\n"
        for c in diff["removed"]:
            body += f"- `{c}`\n"
        body += "\n"

    if diff["renamed"]:
        body += f"**🔄 Renamed columns ({len(diff['renamed'])})**:\n"
        for r in diff["renamed"]:
            body += f"- `{r['from']}` → `{r['to']}`\n"
        body += "\n"

    body += f"""
### Action Required

1. Review the changes above
2. Update ingestion scripts if needed (`{source_key}` sector scripts)
3. Update contract: `scripts/contracts/{source_key}_columns.json`
4. Re-run pipeline: `make update-{source_key.replace('_', '-')}`
5. Close this issue after fix

### Current Contract
```json
{{
  "source": "{source_key}",
  "columns": {json.dumps(sorted(list(set(diff['unchanged'] + diff['removed']))), indent=2)}
}}
```

---
*Automated by `scripts/detect_schema_drift.py` via GitHub Actions*
"""

    try:
        # Use gh CLI
        result = subprocess.run([
            "gh", "issue", "create",
            "--title", title,
            "--body", body,
            "--label", "schema-drift,automated,data-quality"
        ], capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            print(f"  ✅ GitHub Issue created: {result.stdout.strip()}")
            return True
        else:
            print(f"  ❌ Failed to create issue: {result.stderr}")
            return False
    except FileNotFoundError:
        print("  ⚠️  gh CLI not installed, skipping issue creation")
        return False
    except Exception as e:
        print(f"  ❌ Error creating issue: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Schema Drift Detector for SIF Chile sources")
    parser.add_argument("--source", help="Check specific source only")
    parser.add_argument("--update-contracts", action="store_true", help="Update contract files with current columns")
    parser.add_argument("--create-issues", action="store_true", help="Create GitHub Issues for drift")
    parser.add_argument("--list", action="store_true", help="List configured sources")
    args = parser.parse_args()

    if args.list:
        print("Configured sources:")
        for key, defn in SOURCES.items():
            print(f"  - {key}: {defn['description']}")
        return

    sources_to_check = {args.source: SOURCES[args.source]} if args.source else SOURCES

    any_drift = False

    for source_key, source_def in sources_to_check.items():
        print(f"\n🔍 Checking {source_key}: {source_def['description']}")

        expected = load_expected_columns(source_def["expected_file"])
        if not expected:
            print(f"  ⚠️  No contract file found: {source_def['expected_file']}")
            print(f"     Run with --update-contracts to create initial contract")
            continue

        actual = get_current_columns(source_key, source_def)
        if not actual:
            print(f"  ⚠️  Could not fetch current columns")
            continue

        print(f"  Expected: {len(expected)} columns")
        print(f"  Actual:   {len(actual)} columns")

        diff = compare_columns(expected, actual)

        if diff["has_drift"]:
            any_drift = True
            print(f"  🔴 DRIFT DETECTED!")
            print(f"    ➕ Added: {len(diff['added'])}")
            print(f"    ➖ Removed: {len(diff['removed'])}")
            print(f"    🔄 Renamed: {len(diff['renamed'])}")

            if diff["added"]:
                for c in diff["added"][:5]:
                    print(f"      + {c}")
                if len(diff["added"]) > 5:
                    print(f"      ... and {len(diff['added']) - 5} more")

            if diff["removed"]:
                for c in diff["removed"][:5]:
                    print(f"      - {c}")
                if len(diff["removed"]) > 5:
                    print(f"      ... and {len(diff['removed']) - 5} more")

            if args.update_contracts:
                save_contract(source_def["expected_file"], actual, source_key)

            if args.create_issues:
                create_github_issue(source_key, diff, source_def)
        else:
            print(f"  ✅ No drift detected")

    if any_drift and not args.update_contracts:
        print(f"\n⚠️  Drift detected in one or more sources")
        print(f"   Run with --update-contracts to update contracts")
        print(f"   Run with --create-issues to create GitHub Issues")
        sys.exit(1)
    elif not any_drift:
        print(f"\n✅ All sources match their contracts")


if __name__ == "__main__":
    main()