from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import duckdb

EXPECTED_TRIPS = 41_155_924


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def load_manifest(source_input: Path) -> dict[str, Any]:
    p = source_input / "input_manifest.json"
    if not p.exists():
        raise FileNotFoundError(f"Input manifest not found: {p}")
    m = json.loads(p.read_text(encoding="utf-8"))
    validation = m.get("independent_gold_validation", {})
    if validation.get("status") != "PASS" or validation.get("checks_passed") != 44 or validation.get("checks_failed") != 0:
        raise RuntimeError("Source input manifest does not carry the required 44/44 PASS Gold evidence.")
    if m.get("expected_trip_count") != EXPECTED_TRIPS:
        raise RuntimeError(f"Source input manifest trip population is unexpected: {m.get('expected_trip_count')}")
    return m


def find_dim_zone(q2_root: Path) -> Path | None:
    files = [p for p in q2_root.rglob("*.parquet") if p.stem.lower() in {"dim_zone", "dim_zones"}]
    if len(files) > 1:
        raise RuntimeError(f"More than one dim_zone Parquet found under Q2 Gold: {files}")
    if files:
        return files[0]
    # Some builds keep the physical file under a nested name; only accept an unambiguous stem match.
    files = [p for p in q2_root.rglob("*.parquet") if "dim_zone" in p.stem.lower()]
    if len(files) == 1:
        return files[0]
    return None


def main() -> int:
    ap = argparse.ArgumentParser(description="Prepare lightweight advanced R Analytics inputs from the existing R Analytics snapshot.")
    ap.add_argument("--project-root", required=True, type=Path)
    ap.add_argument("--source-input", required=True, type=Path)
    ap.add_argument("--output-dir", required=True, type=Path)
    args = ap.parse_args()
    project = args.project_root.resolve()
    source = args.source_input.resolve()
    out = args.output_dir.resolve()
    q2_root = project / "data" / "gold" / "nyc_mobility_services_q2_2024"
    if not source.is_dir():
        raise FileNotFoundError(source)
    source_manifest = load_manifest(source)
    zone_csv = source / "zone_annual.csv"
    if not zone_csv.exists():
        raise FileNotFoundError(zone_csv)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f"Refusing to overwrite non-empty advanced input directory: {out}")
    out.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect(database=":memory:")
    status = "NOT_AVAILABLE"
    reason = "Q2 Gold dim_zone Parquet not found; no labels were inferred."
    mapping: list[tuple[Any, Any, Any]] = []
    dim_file = find_dim_zone(q2_root) if q2_root.exists() else None
    if dim_file:
        desc = con.execute("DESCRIBE SELECT * FROM read_parquet(?)", [str(dim_file)]).fetchall()
        cols = [r[0] for r in desc]
        by_norm = {norm(c): c for c in cols}
        id_candidates = ["zoneid", "locationid", "pulocationid", "pickuplocationid", "location_id", "zone_id"]
        name_candidates = ["zonename", "zone", "name", "locationname"]
        borough_candidates = ["borough", "boroughname"]
        id_col = next((by_norm[norm(c)] for c in id_candidates if norm(c) in by_norm), None)
        name_col = next((by_norm[norm(c)] for c in name_candidates if norm(c) in by_norm), None)
        borough_col = next((by_norm[norm(c)] for c in borough_candidates if norm(c) in by_norm), None)
        if id_col and name_col:
            sel = [f"TRY_CAST({quote_ident(id_col)} AS INTEGER) AS pickup_location_id",
                   f"CAST({quote_ident(name_col)} AS VARCHAR) AS zone_name"]
            sel.append(f"CAST({quote_ident(borough_col)} AS VARCHAR) AS borough" if borough_col else "CAST(NULL AS VARCHAR) AS borough")
            mapping = con.execute(f"SELECT DISTINCT {', '.join(sel)} FROM read_parquet(?) WHERE TRY_CAST({quote_ident(id_col)} AS INTEGER) IS NOT NULL", [str(dim_file)]).fetchall()
            ids = [r[0] for r in mapping]
            if len(ids) != len(set(ids)):
                raise RuntimeError("Q2 dim_zone lookup contains duplicate pickup_location_id values; refusing ambiguous mapping.")
            status = "MATCHED"
            reason = "Mapped by exact location ID using existing Q2 Gold dim_zone; unmatched IDs remain explicit."
        else:
            reason = f"dim_zone located at {dim_file}, but a unique ID and zone-name column could not be identified; available columns={cols}."

    lookup_path = out / "zone_lookup.csv"
    with lookup_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["pickup_location_id", "zone_name", "borough"])
        w.writerows(mapping)
    map_dict = {int(r[0]): (r[1], r[2]) for r in mapping}

    enriched_path = out / "zone_enriched_annual.csv"
    with zone_csv.open("r", newline="", encoding="utf-8-sig") as src, enriched_path.open("w", newline="", encoding="utf-8") as dst:
        reader = csv.DictReader(src)
        base_fields = reader.fieldnames or []
        fields = base_fields + ["zone_name", "borough", "zone_mapping_status"]
        writer = csv.DictWriter(dst, fieldnames=fields)
        writer.writeheader()
        matched_groups = 0
        matched_trips = 0
        for row in reader:
            raw_id = row.get("pickup_location_id")
            try:
                zone_id = int(raw_id) if raw_id not in (None, "", "NULL") else None
            except ValueError:
                zone_id = None
            if zone_id is not None and zone_id in map_dict:
                zname, borough = map_dict[zone_id]
                row["zone_name"] = zname
                row["borough"] = borough
                row["zone_mapping_status"] = "MATCHED"
                matched_groups += 1
                matched_trips += int(float(row.get("trip_count") or 0))
            else:
                row["zone_name"] = ""
                row["borough"] = ""
                row["zone_mapping_status"] = "UNMATCHED" if zone_id is not None and status == "MATCHED" else "NOT_AVAILABLE"
            writer.writerow(row)

    con.close()
    manifest = {
        "phase": "Advanced R Analytics",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_input_dir": str(source),
        "source_run_id": source.name,
        "source_expected_trips": source_manifest.get("expected_trip_count"),
        "gold_validation": source_manifest.get("independent_gold_validation"),
        "q2_dim_zone_path": str(dim_file) if dim_file else None,
        "zone_lookup_status": status,
        "zone_lookup_reason": reason,
        "zone_lookup_rows": len(mapping),
        "matched_zone_groups": matched_groups,
        "matched_trip_count": matched_trips,
        "zone_lookup_sha256": sha256(lookup_path),
        "zone_enriched_sha256": sha256(enriched_path),
        "guardrail": "Q2 dim_zone is a reference lookup only; annual TLC is not joined to Q2 311/NOAA measures. No unmapped labels are invented.",
    }
    manifest_path = out / "zone_lookup_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("=== ADVANCED R ANALYTICS INPUT PREPARATION: PASS ===")
    print(f"Source snapshot: {source}")
    print(f"Q2 dim_zone status: {status}")
    print(f"Zone lookup rows: {len(mapping)}")
    print(f"Matched known zone groups: {matched_groups}")
    print(f"Matched trips: {matched_trips:,}")
    print(f"Mapping note: {reason}")
    print(f"Advanced input folder: {out}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(f"Advanced R Analytics input preparation FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
