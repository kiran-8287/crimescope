"""Download verified 2021-2024 NCRB district-wise IPC/BNS and SLL tables.

Fetches from reclaimchennai/NCRB GitHub repository using its live tables_index.csv.
Handles both per-state fragments (2021, 2023, 2024) and merged multi-state tables (2022).
Never fabricates data and never replaces missing/blank values with zero.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = ROOT / "data" / "ncrb_2021_2024"
INDEX_URL = "https://raw.githubusercontent.com/reclaimchennai/NCRB/main/data/tables_index.csv"
RAW_BASE = "https://raw.githubusercontent.com/reclaimchennai/NCRB/main/"

FAMILIES = {
    "ipc": {
        "2021": ("cii/2021/1_16730065601districtwiseipccrimes2021_t", "IPC"),
        "2022": ("cii/2022/1_1-districtwiseipccrimes2022_t", "IPC"),
        "2023": ("cii/2023/1_1districtwiseipccrimes20231_t", "IPC"),
        "2024": ("cii/2024/1_1districtwiseipccrimes2024_t", "BNS"),
    },
    "sll": {
        "2021": ("cii/2021/2_16730066142districtwisesllcrimes2021_t", "SLL"),
        "2022": ("cii/2022/2_2-districtwisesllcrimes2022_t", "SLL"),
        "2023": ("cii/2023/2_2districtwisesllcrimes2023_t", "SLL"),
        "2024": ("cii/2024/2_2districtwisesllcrimes2024_t", "SLL"),
    },
}


def fetch_bytes(url: str, attempts: int = 3) -> bytes:
    last = None
    for i in range(attempts):
        try:
            req = Request(url, headers={"User-Agent": "CrimeScope/2.0"})
            with urlopen(req, timeout=45) as resp:
                return resp.read()
        except Exception as exc:
            last = exc
    raise last  # type: ignore[misc]


def clean_state(section: str, fallback_title: str) -> str:
    s = (section or "").strip()
    m = re.match(r"^State(?:/UT)?:\s*(.+?)\s*#?$", s, flags=re.IGNORECASE)
    if m:
        return m.group(1).strip()
    t = (fallback_title or "").strip()
    m2 = re.match(r"^State(?:/UT)?:\s*(.+?)\s*#?$", t, flags=re.IGNORECASE)
    if m2:
        return m2.group(1).strip()
    return s or t


def is_column_index_row(row: list[str]) -> bool:
    """Detect NCRB column-number header rows like ['', '1', '2', '3', ...]."""
    non_empty = [c.strip() for c in row if c.strip() != ""]
    if len(non_empty) < 3:
        return False
    return all(re.fullmatch(r"\d+", c) for c in non_empty[: min(10, len(non_empty))])


def parse_fragment(raw: bytes, year: int, law_family: str, table_id: str, title: str, url: str):
    text = raw.decode("utf-8-sig", errors="replace")
    reader = list(csv.reader(io.StringIO(text)))
    if not reader:
        return [], [], {}

    header = [h.strip() for h in reader[0]]
    # Identify metadata columns vs crime category columns
    meta_cols = {}
    crime_cols: list[tuple[int, str]] = []
    for idx, h in enumerate(header):
        hl = h.lower()
        if idx == 0 and hl == "section":
            meta_cols["section"] = idx
        elif hl in ("sl_no", "sl. no.", "sl no", "s.no", "s no"):
            meta_cols["sl_no"] = idx
        elif "district" in hl and "total" not in hl and "district" not in meta_cols:
            meta_cols["district"] = idx
        elif hl in ("state/ut/district", "state/district", "state/ut"):
            meta_cols["district"] = idx
        else:
            if h:
                crime_cols.append((idx, h))

    if "district" not in meta_cols:
        # Fallback: first non-section, non-sl_no column
        for idx, h in enumerate(header):
            if idx != meta_cols.get("section") and idx != meta_cols.get("sl_no"):
                meta_cols["district"] = idx
                crime_cols = [(i, c) for i, c in crime_cols if i != idx]
                break

    sec_idx = meta_cols.get("section")
    dist_idx = meta_cols["district"]
    sl_idx = meta_cols.get("sl_no")

    records = []
    current_state = clean_state("", title)
    if current_state.lower().startswith("districtwise"):
        current_state = "Andhra Pradesh" if table_id.endswith("_t1") else ""

    for r_i, row in enumerate(reader[1:], start=2):
        if not row or all(c.strip() == "" for c in row):
            continue
        if is_column_index_row(row):
            continue
        sec_val = row[sec_idx].strip() if sec_idx is not None and sec_idx < len(row) else ""
        if sec_val:
            st = clean_state(sec_val, title)
            if st and not st.lower().startswith("districtwise"):
                current_state = st
        dist = row[dist_idx].strip() if dist_idx < len(row) else ""
        if not dist:
            continue
        # Skip repeated header rows
        if dist.lower() in ("district", "state/ut/district", "state/district", "districts"):
            continue

        sl = row[sl_idx].strip() if sl_idx is not None and sl_idx < len(row) else ""
        rec = {
            "year": year,
            "law_family": law_family,
            "state_name": current_state,
            "district_name": dist,
            "sl_no": sl,
            "source_table_id": table_id,
            "source_row": r_i,
        }
        for c_idx, c_name in crime_cols:
            val = row[c_idx].strip() if c_idx < len(row) else ""
            # Keep blanks/missing markers untouched (empty string -> NaN in pandas)
            rec[c_name] = val
        records.append(rec)

    meta = {
        "table_id": table_id,
        "title": title,
        "url": url,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw),
        "rows_parsed": len(records),
        "n_crime_cols": len(crime_cols),
    }
    return records, [c for _, c in crime_cols], meta


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("Fetching tables_index.csv ...")
    idx_raw = fetch_bytes(INDEX_URL)
    rows = list(csv.DictReader(io.StringIO(idx_raw.decode("utf-8-sig"))))
    print(f"Loaded index: {len(rows)} tables.")

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "index_url": INDEX_URL,
        "datasets": {},
    }

    for family_key, year_map in FAMILIES.items():
        for year_str, (prefix, law_label) in year_map.items():
            year = int(year_str)
            matches = [r for r in rows if r.get("table_id", "").startswith(prefix)]
            matches.sort(key=lambda r: int(r["table_id"].rsplit("_t", 1)[1]) if r["table_id"].rsplit("_t", 1)[1].isdigit() else 999)
            print(f"[{family_key.upper()} {year} / {law_label}] {len(matches)} fragments")

            all_records: list[dict] = []
            all_cols: list[str] = []
            seen_cols: set[str] = set()
            frag_meta: list[dict] = []

            def _dl(r: dict):
                url = RAW_BASE + r["csv"].lstrip("/")
                raw = fetch_bytes(url)
                return parse_fragment(raw, year, law_label, r["table_id"], r.get("title", ""), url)

            with ThreadPoolExecutor(max_workers=8) as ex:
                futs = [ex.submit(_dl, r) for r in matches]
                for fut in as_completed(futs):
                    recs, cols, meta = fut.result()
                    all_records.extend(recs)
                    for c in cols:
                        if c not in seen_cols:
                            seen_cols.add(c)
                            all_cols.append(c)
                    frag_meta.append(meta)

            # Deterministic sort
            all_records.sort(key=lambda x: (x["state_name"], x["district_name"], x["source_table_id"], x["source_row"]))
            out_path = OUT_DIR / f"{family_key}_{year}.csv"
            base_fields = ["year", "law_family", "state_name", "district_name", "sl_no", "source_table_id", "source_row"]
            fieldnames = base_fields + all_cols
            with out_path.open("w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=fieldnames)
                w.writeheader()
                for rec in all_records:
                    w.writerow(rec)

            file_hash = hashlib.sha256(out_path.read_bytes()).hexdigest()
            print(f"  -> saved {out_path.name}: {len(all_records)} rows, {len(all_cols)} crime cols, sha256={file_hash[:12]}")
            manifest["datasets"][f"{family_key}_{year}"] = {
                "path": str(out_path.relative_to(ROOT)),
                "law_family": law_label,
                "year": year,
                "rows": len(all_records),
                "crime_columns": len(all_cols),
                "sha256": file_hash,
                "fragments": sorted(frag_meta, key=lambda m: m["table_id"]),
            }

    manifest_path = OUT_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Done. Manifest written to {manifest_path}")


if __name__ == "__main__":
    main()
