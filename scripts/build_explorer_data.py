"""Build fast GeoJSON + JSON data bundle for CrimeScope's interactive India Map Explorer.

Reads real NCRB 2021-2024 IPC/BNS/SLL CSVs and local GeoJSON boundaries in data/geo/.
Outputs:
  - analysis/output/explorer/india_states.geojson
  - analysis/output/explorer/index.json
  - analysis/output/explorer/states/<state_slug>.json
"""
from __future__ import annotations

import json
import math
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "ncrb_2021_2024"
GEO_DIR = ROOT / "data" / "geo"
V2_DIR = ROOT / "analysis" / "output" / "v2"
OUT_DIR = ROOT / "analysis" / "output" / "explorer"

STATE_ALIASES = {
    "nct of delhi": "delhi",
    "delhi nct": "delhi",
    "orissa": "odisha",
    "uttaranchal": "uttarakhand",
    "pondicherry": "puducherry",
    "andaman and nicobar": "a n islands",
    "andaman nicobar islands": "a n islands",
    "andaman and nicobar islands": "a n islands",
    "a and n islands": "a n islands",
    "dadra and nagar haveli": "d n haveli and daman diu",
    "daman and diu": "d n haveli and daman diu",
    "dadra and nagar haveli and daman and diu": "d n haveli and daman diu",
    "d and n haveli and daman and diu": "d n haveli and daman diu",
    "jammu and kashmir": "jammu kashmir",
    "telengana": "telangana",
    "west bengal": "west bengal",
}

DISTRICT_ALIASES = {
    "allahabad": "prayagraj",
    "faizabad": "ayodhya",
    "osmanabad": "dharashiv",
    "aurangabad": "chhatrapati sambhajinagar",
    "ahmednagar": "ahilyanagar",
    "bangalore": "bengaluru",
    "bangalore urban": "bengaluru urban",
    "bangalore rural": "bengaluru rural",
    "mysore": "mysuru",
    "belgaum": "belagavi",
    "gulbarga": "kalaburagi",
    "bijapur": "vijayapura",
    "shimoga": "shivamogga",
    "bellary": "ballari",
    "chikmagalur": "chikkamagaluru",
    "tumkur": "tumakuru",
    "mangalore": "dakshina kannada",
    "gurgaon": "gurugram",
    "mewat": "nuh",
    "hisar": "hissar",
    "ahmadabad": "ahmedabad",
    "baroda": "vadodara",
    "poona": "pune",
    "calcutta": "kolkata",
    "burdwan": "bardhaman",
    "cuddapah": "ysr",
    "kadapa": "ysr",
    "nellore": "spsr nellore",
    "east godavari": "east godavari",
    "west godavari": "west godavari",
    "visakhapatnam": "visakhapatnam",
    "gautam buddh nagar": "gautam buddha nagar",
    "jyotiba phule nagar": "amroha",
    "sant ravidas nagar": "bhadohi",
    "kanpur dehat": "kanpur dehat",
    "kheri": "lakhimpur kheri",
    "siddharth nagar": "siddharthnagar",
    "rae bareli": "raebareli",
    "bara banki": "barabanki",
    "badaun": "budaun",
    "firozpur": "ferozepur",
    "muktsar": "sri muktsar sahib",
    "nawanshahr": "shaheed bhagat singh nagar",
    "ropar": "rupnagar",
    "sahibzada ajit singh nagar": "sas nagar",
    "mohali": "sas nagar",
    "darjiling": "darjeeling",
    "hugli": "hooghly",
    "haora": "howrah",
    "koch bihar": "cooch behar",
    "maldah": "malda",
    "pashchim medinipur": "paschim medinipur",
    "purba medinipur": "purba medinipur",
    "puruliya": "purulia",
    "south 24 parganas": "south 24 parganas",
    "north 24 parganas": "north 24 parganas",
    "balasore": "baleshwar",
    "baudh": "boudh",
    "deogarh": "debagarh",
    "jagatsinghapur": "jagatsinghpur",
    "kendujhar": "keonjhar",
    "khordha": "khurda",
    "nabarangapur": "nabarangpur",
    "subarnapur": "sonepur",
    "anugul": "angul",
    "saraikela kharsawan": "seraikela kharsawan",
    "purbi singhbhum": "east singhbhum",
    "pashchimi singhbhum": "west singhbhum",
    "kodarma": "koderma",
    "pakaur": "pakur",
    "palamu": "palamau",
    "sahebganj": "sahibganj",
    "kaimur bhabua": "kaimur",
    "pashchim champaran": "west champaran",
    "purba champaran": "east champaran",
    "janjgir champa": "janjgir champa",
    "kabirdham": "kabeerdham",
    "dakshin bastar dantewada": "dantewada",
    "uttar bastar kanker": "kanker",
    "east nimar": "khandwa",
    "west nimar": "khargone",
    "narsimhapur": "narsinghpur",
    "ashoknagar": "ashok nagar",
    "chittaurgarh": "chittorgarh",
    "dhaulpur": "dholpur",
    "jalor": "jalore",
    "jhunjhunun": "jhunjhunu",
    "sri ganganagar": "ganganagar",
    "banas kantha": "banaskantha",
    "sabar kantha": "sabarkantha",
    "panch mahals": "panchmahals",
    "dohad": "dahod",
    "kachchh": "kutch",
    "the dangs": "dang",
    "bid": "beed",
    "buldana": "buldhana",
    "gondiya": "gondia",
    "raigarh": "raigad",
    "yavatmal": "yavatmal",
    "kasaragod": "kasargod",
    "pathanamthitta": "pathanamthitta",
    "kaniyakumari": "kanyakumari",
    "thoothukkudi": "thoothukudi",
    "tuticorin": "thoothukudi",
    "tiruchirappalli": "trichy",
    "villupuram": "viluppuram",
    "kancheepuram": "kanchipuram",
    "sivaganga": "sivagangai",
    "rangareddy": "ranga reddy",
    "rangareddi": "ranga reddy",
    "vishakhapatnam": "visakhapatnam",
    "dhuburi": "dhubri",
    "bhabua": "kaimur",
    "nellore": "spsr nellore",
    "andaman islands": "north and middle andaman",
    "mahbubnagar": "mahabubnagar",
    "kamrup metropolitan": "kamrup metro",
    "dima hasao": "dima hasao",
    "marigaon": "morigaon",
    "sibsagar": "sivasagar",
    "karbi anglong": "karbi anglong",
    "ri bhoi": "ribhoi",
    "jaintia hills": "west jaintia hills",
    "north tripura": "north",
    "west tripura": "west",
    "south tripura": "south",
    "east sikkim": "gangtok",
    "south sikkim": "namchi",
    "north sikkim": "mangan",
    "west sikkim": "gyalshing",
    "haridwar": "hardwar",
    "garwal": "pauri garhwal",
    "rudra prayag": "rudraprayag",
    "tehri garhwal": "tehri garhwal",
    "udham singh nagar": "udham singh nagar",
}

CRIME_TOPICS = {
    "murder": [r"\bmurder\b(?!.*attempt)(?!.*total)"],
    "theft": [r"vehicle theft|auto.*theft|other theft|theft\b(?!.*total)"],
    "vehicle_theft": [r"vehicle theft|motor vehicle theft|auto.*theft"],
    "robbery": [r"\brobbery\b"],
    "kidnapping": [r"kidnapping|abduction"],
    "women_child": [r"^offences against women and child\b"],
    "assault_hurt": [r"grievous hurt|voluntarily causing hurt|simple hurt|\bassault\b"],
    "cheating_fraud": [r"\bcheating\b|\bfraud\b|\bforgery\b"],
}


def norm_key(s: str) -> str:
    s = str(s or "").strip().lower()
    s = s.replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def state_slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(s or "").strip().lower()).strip("_")


def canon_state(s: str) -> str:
    n = norm_key(s)
    return STATE_ALIASES.get(n, n)


def canon_dist(s: str) -> str:
    n = norm_key(s)
    n = re.sub(r"\b(district|dist|rural|urban)\b$", "", n).strip()
    return DISTRICT_ALIASES.get(n, n)


def classify_unit(district_name: str) -> str:
    d = str(district_name or "").strip().lower()
    if any(k in d for k in ("total district", "total city", "total state", "grand total", "all india", "total (")):
        return "aggregate"
    if d in ("total", "state total", "ut total"):
        return "aggregate"
    if re.search(r"\brailway|\bgrp\b|\bg\.r\.p\b", d):
        return "railway"
    if re.search(r"\bcommissionerate|\bcp\b$|\bcity\b|\bpolice comm|\bmetro\b", d):
        return "city_police"
    if re.search(r"\bcid\b|\bcriminal inv|\bcyber\b|\bcrime branch|\beow\b|\bvigilance|\bspecial cell|\bstf\b|\banti corruption", d):
        return "other_police_unit"
    return "administrative_district"


def is_total_col(col: str) -> bool:
    return bool(re.search(r"\btotal\b|\bgrand total\b", col.lower()))


def find_official_total(cols: list[str]) -> str | None:
    for c in cols:
        if "total cognizable" in c.lower():
            return c
    totals = [c for c in cols if is_total_col(c)]
    return totals[-1] if totals else None


def plain_crime_label(col: str) -> tuple[str, str, str]:
    """Return (section, readable_name, raw_legal_detail)."""
    parts = [p.strip() for p in col.split("|")]
    section = parts[0] if len(parts) > 1 else "Other IPC/BNS Crimes"
    leaf = parts[-1]
    legal_parts = re.findall(r"\([^)]*\)", leaf)
    legal = " ".join(legal_parts).strip()
    readable = re.sub(r"\([^)]*\)", "", leaf)
    readable = re.sub(r"^[a-f]\)\s*", "", readable, flags=re.IGNORECASE)
    readable = re.sub(r"\s+", " ", readable).strip(" )(-,")
    if len(readable) > 52:
        readable = readable[:51].rstrip() + "…"
    return section, readable or leaf, legal


def load_aligned(family: str, year: int) -> tuple[pd.DataFrame, list[str]]:
    df_raw = pd.read_csv(RAW_DIR / f"{family}_{year}.csv", dtype=str, keep_default_na=False)
    meta_cols = [c for c in ["year", "law_family", "state_name", "district_name", "sl_no", "source_table_id", "source_row"] if c in df_raw.columns]
    raw_crime = [c for c in df_raw.columns if c not in meta_cols]
    gen = [c for c in raw_crime if re.fullmatch(r"col_\d+", c)]
    named = [c for c in raw_crime if not re.fullmatch(r"col_\d+", c)]
    if gen and named and len(gen) == len(named):
        gen_s = sorted(gen, key=lambda c: int(c.split("_")[1]))
        merged = {m: df_raw[m].copy() for m in meta_cols}
        for n_col, g_col in zip(named, gen_s):
            merged[n_col] = df_raw[n_col].replace("", np.nan).combine_first(df_raw[g_col].replace("", np.nan)).fillna("")
        df_raw = pd.DataFrame(merged)

    crime_cols = [c for c in df_raw.columns if c not in meta_cols]
    out = df_raw[meta_cols].copy()
    for c in crime_cols:
        s = df_raw[c].astype(str).str.strip().replace({"": np.nan, "-": np.nan, "--": np.nan, "NA": np.nan, "NR": np.nan, "nil": "0", "NIL": "0"})
        s = s.str.replace(",", "", regex=False)
        out[c] = pd.to_numeric(s, errors="coerce")

    out["unit_type"] = out["district_name"].apply(classify_unit)
    out = out[out["unit_type"] == "administrative_district"].copy()
    out["state_canon"] = out["state_name"].apply(canon_state)
    out["dist_canon"] = out["district_name"].apply(canon_dist)
    out["geo_key"] = out["state_canon"] + "|" + out["dist_canon"]
    out = out.drop_duplicates(subset=["geo_key"], keep="first").reset_index(drop=True)
    return out, crime_cols


def round_coords(obj: Any, prec: int = 3) -> Any:
    if isinstance(obj, list):
        if len(obj) >= 2 and isinstance(obj[0], (int, float)) and isinstance(obj[1], (int, float)):
            return [round(float(obj[0]), prec), round(float(obj[1]), prec)]
        return [round_coords(x, prec) for x in obj]
    return obj


def _rdp(pts: list, eps: float) -> list:
    """Iterative Ramer-Douglas-Peucker simplification preserving sharp corners & curves."""
    if len(pts) <= 4:
        return pts
    eps2 = eps * eps
    keep = [False] * len(pts)
    keep[0] = True
    keep[-1] = True
    stack = [(0, len(pts) - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        x1, y1 = pts[i][0], pts[i][1]
        x2, y2 = pts[j][0], pts[j][1]
        dx, dy = x2 - x1, y2 - y1
        len2 = dx * dx + dy * dy
        max_d2 = -1.0
        idx = -1
        for k in range(i + 1, j):
            px, py = pts[k][0], pts[k][1]
            if len2 == 0.0:
                d2 = (px - x1) ** 2 + (py - y1) ** 2
            else:
                t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / len2))
                proj_x = x1 + t * dx
                proj_y = y1 + t * dy
                d2 = (px - proj_x) ** 2 + (py - proj_y) ** 2
            if d2 > max_d2:
                max_d2 = d2
                idx = k
        if max_d2 > eps2 and idx != -1:
            keep[idx] = True
            stack.append((i, idx))
            stack.append((idx, j))
    out = [p for p, k in zip(pts, keep) if k]
    return out if len(out) >= 4 else pts


def simplify_ring(ring: list, eps: float = 0.01) -> list:
    if len(ring) <= 12:
        return ring
    simplified = _rdp(ring, eps)
    if simplified[-1] != simplified[0]:
        simplified.append(simplified[0])
    return simplified if len(simplified) >= 4 else ring


def simplify_geom(geom: dict, prec: int = 3, eps: float = 0.012) -> dict:
    gtype = geom.get("type")
    coords = geom.get("coordinates", [])

    def _simp_poly(rings):
        res = []
        for ring in rings:
            sr = simplify_ring(ring, eps=eps)
            res.append(round_coords(sr, prec))
        return res

    if gtype == "Polygon":
        return {"type": "Polygon", "coordinates": _simp_poly(coords)}
    if gtype == "MultiPolygon":
        return {"type": "MultiPolygon", "coordinates": [_simp_poly(poly) for poly in coords]}
    return geom


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "states").mkdir(parents=True, exist_ok=True)

    print("Loading NCRB 2021-2024 aligned datasets...")
    ipc = {}
    sll = {}
    for yr in (2021, 2022, 2023, 2024):
        ipc[yr] = load_aligned("ipc", yr)
        sll[yr] = load_aligned("sll", yr)
        print(f"  {yr}: IPC/BNS={len(ipc[yr][0])}, SLL={len(sll[yr][0])} admin districts")

    # Load cluster assignments from v2 clustering
    cluster_map: dict[str, str] = {}
    cl_path = V2_DIR / "clustering.json"
    if cl_path.is_file():
        cl_json = json.loads(cl_path.read_text(encoding="utf-8"))
        for a in cl_json.get("assignments", []):
            key = f"{canon_state(a['state'])}|{canon_dist(a['district_name'])}"
            cluster_map[key] = a["kmeans_cluster"]

    # Build annual totals lookup per geo_key
    annual_by_key: dict[str, dict[str, float | None]] = defaultdict(dict)
    meta_by_key: dict[str, dict[str, str]] = {}

    for yr in (2021, 2022, 2023, 2024):
        df, cols = ipc[yr]
        tc = find_official_total(cols)
        tag = f"bns_{yr}" if yr == 2024 else f"ipc_{yr}"
        for _, r in df.iterrows():
            gk = r["geo_key"]
            annual_by_key[gk][tag] = float(r[tc]) if tc and pd.notna(r[tc]) else None
            if yr == 2024 or gk not in meta_by_key:
                meta_by_key[gk] = {
                    "state_name": r["state_name"],
                    "district_name": r["district_name"],
                    "state_canon": r["state_canon"],
                    "dist_canon": r["dist_canon"],
                    "state_slug": state_slug(r["state_name"]),
                }
        dfs, colss = sll[yr]
        tcs = find_official_total(colss)
        for _, r in dfs.iterrows():
            gk = r["geo_key"]
            annual_by_key[gk][f"sll_{yr}"] = float(r[tcs]) if tcs and pd.notna(r[tcs]) else None

    # Focus on 2024 BNS administrative districts as primary universe
    df24, cols24 = ipc[2024]
    leaf24 = [c for c in cols24 if not is_total_col(c)]
    tot24 = find_official_total(cols24)

    # Precompute national leaf medians for unusual high-category checks
    nat_medians = {c: float(df24[c].median()) for c in leaf24}

    # Compute normalized log1p matrix for "Similar Crime-Mix Districts" (cosine similarity)
    X_mat = np.log1p(np.maximum(df24[leaf24].fillna(0.0).values.astype(float), 0.0))
    norms = np.linalg.norm(X_mat, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    X_unit = X_mat / norms
    sim_mat = X_unit @ X_unit.T
    np.fill_diagonal(sim_mat, -1.0)

    # Compute topic-level totals per 2024 district
    topic_cols: dict[str, list[str]] = {}
    for topic, pats in CRIME_TOPICS.items():
        if topic == "women_child":
            # Use official section subtotal if available to avoid double-counting
            sub = [c for c in cols24 if "a. offences against woman and child" in c.lower()]
            topic_cols[topic] = sub if sub else [c for c in leaf24 if c.lower().startswith("offences against women and child")]
        else:
            matched = [c for c in leaf24 if any(re.search(p, c, flags=re.IGNORECASE) for p in pats)]
            topic_cols[topic] = matched

    # Group 2024 districts by state for ranking & medians
    state_groups = defaultdict(list)
    for idx, r in df24.iterrows():
        state_groups[r["state_name"]].append((idx, r))

    # Build district index records & per-state detail files
    districts_index: list[dict[str, Any]] = []
    states_index_map: dict[str, dict[str, Any]] = {}
    district_to_peers: dict[str, list[dict[str, Any]]] = {}

    # Index of geo_key -> df24 row
    row_meta_24 = df24[["geo_key", "state_name", "district_name"]].to_dict("records")
    for i in range(len(df24)):
        top_idx = np.argsort(sim_mat[i])[::-1][:5]
        gk = row_meta_24[i]["geo_key"]
        district_to_peers[gk] = [
            {
                "geo_key": row_meta_24[j]["geo_key"],
                "district": row_meta_24[j]["district_name"],
                "state": row_meta_24[j]["state_name"],
                "state_slug": state_slug(row_meta_24[j]["state_name"]),
                "similarity": round(float(sim_mat[i, j]), 3),
            }
            for j in top_idx
        ]

    state_slug_to_districts: dict[str, dict[str, Any]] = defaultdict(dict)

    for st_name, items in sorted(state_groups.items()):
        slug = state_slug(st_name)
        vals_24 = [float(r[tot24]) for _, r in items if tot24 and pd.notna(r[tot24])]
        st_med = float(np.median(vals_24)) if vals_24 else 0.0
        st_total = float(np.sum(vals_24)) if vals_24 else 0.0

        # Rank descending by 2024 BNS total
        sorted_items = sorted(items, key=lambda pair: float(pair[1][tot24]) if tot24 and pd.notna(pair[1][tot24]) else -1.0, reverse=True)
        rank_map = {pair[1]["geo_key"]: rank for rank, pair in enumerate(sorted_items, start=1)}

        st_topic_totals = {t: 0.0 for t in CRIME_TOPICS}
        st_sll_24 = 0.0
        st_ipc_21 = 0.0
        st_ipc_22 = 0.0
        st_ipc_23 = 0.0

        for idx, r in sorted_items:
            gk = r["geo_key"]
            ann = annual_by_key[gk]
            bns_val = float(r[tot24]) if tot24 and pd.notna(r[tot24]) else 0.0
            sll_val = float(ann.get("sll_2024") or 0.0)
            i21 = ann.get("ipc_2021")
            i22 = ann.get("ipc_2022")
            i23 = ann.get("ipc_2023")
            st_sll_24 += sll_val
            if i21 is not None: st_ipc_21 += i21
            if i22 is not None: st_ipc_22 += i22
            if i23 is not None: st_ipc_23 += i23

            chg = None
            trend = "New / Unmatched"
            if i21 is not None and i23 is not None and i21 > 0:
                chg = round(100.0 * (i23 - i21) / i21, 1)
                trend = "Rising" if chg > 5 else ("Falling" if chg < -5 else "Stable")

            topics_val: dict[str, float] = {}
            for topic, tcols in topic_cols.items():
                tv = float(sum(float(r[c]) for c in tcols if pd.notna(r[c])))
                topics_val[topic] = tv
                st_topic_totals[topic] += tv

            ratio_med = round(bns_val / st_med, 2) if st_med > 0 else None

            # Top categories & major section breakdown for lazy-loaded detail JSON
            cat_rows = []
            sec_totals: dict[str, float] = defaultdict(float)
            unusual = []
            for c in leaf24:
                v = float(r[c]) if pd.notna(r[c]) else 0.0
                sec, readable, legal = plain_crime_label(c)
                sec_totals[sec] += v
                if v > 0:
                    cat_rows.append({"name": readable, "section": sec, "legal": legal, "value": int(v)})
                    med_nat = nat_medians[c]
                    if med_nat >= 5 and v >= 3.0 * med_nat and v >= 20:
                        unusual.append({
                            "name": readable,
                            "value": int(v),
                            "national_median": round(med_nat, 1),
                            "ratio": round(v / med_nat, 1),
                        })

            cat_rows.sort(key=lambda x: x["value"], reverse=True)
            unusual.sort(key=lambda x: x["ratio"], reverse=True)

            rec = {
                "geo_key": gk,
                "state": st_name,
                "state_slug": slug,
                "district": r["district_name"],
                "bns_2024": int(bns_val),
                "ipc_2021": int(i21) if i21 is not None else None,
                "ipc_2022": int(i22) if i22 is not None else None,
                "ipc_2023": int(i23) if i23 is not None else None,
                "sll_2021": int(ann["sll_2021"]) if ann.get("sll_2021") is not None else None,
                "sll_2022": int(ann["sll_2022"]) if ann.get("sll_2022") is not None else None,
                "sll_2023": int(ann["sll_2023"]) if ann.get("sll_2023") is not None else None,
                "sll_2024": int(sll_val),
                "change_21_23_pct": chg,
                "trend_badge": trend,
                "state_rank": rank_map[gk],
                "state_district_count": len(items),
                "state_median": round(st_med, 1),
                "ratio_to_median": ratio_med,
                "cluster": cluster_map.get(gk, "Unassigned"),
                "topics": {k: int(v) for k, v in topics_val.items()},
                "top_category": cat_rows[0]["name"] if cat_rows else "—",
                "has_polygon": False,
            }
            districts_index.append(rec)
            state_slug_to_districts[slug][gk] = {
                **rec,
                "top_categories": cat_rows[:18],
                "sections": [
                    {"section": s, "value": int(v)}
                    for s, v in sorted(sec_totals.items(), key=lambda x: x[1], reverse=True)
                    if v > 0
                ],
                "unusual_high": unusual[:6],
                "peers": district_to_peers.get(gk, []),
            }

        states_index_map[slug] = {
            "state": st_name,
            "state_slug": slug,
            "state_canon": canon_state(st_name),
            "n_districts": len(items),
            "bns_2024": int(st_total),
            "sll_2024": int(st_sll_24),
            "ipc_2021": int(st_ipc_21),
            "ipc_2022": int(st_ipc_22),
            "ipc_2023": int(st_ipc_23),
            "median_district": round(st_med, 1),
            "highest_district": sorted_items[0][1]["district_name"] if sorted_items else "—",
            "lowest_district": sorted_items[-1][1]["district_name"] if sorted_items else "—",
            "topics": {k: int(v) for k, v in st_topic_totals.items()},
            "top_districts": [
                {"geo_key": r["geo_key"], "district": r["district_name"], "value": int(r[tot24]) if pd.notna(r[tot24]) else 0}
                for _, r in sorted_items[:10]
            ],
        }

    # --- Process States GeoJSON (37 modern LGD states/UTs including Ladakh) ---
    print("Matching India States GeoJSON (modern 37-state LGD)...")
    st_raw = json.loads((GEO_DIR / "india_states_v2.geojson").read_text(encoding="utf-8"))
    st_by_canon = {v["state_canon"]: v for v in states_index_map.values()}
    matched_states = 0
    out_state_feats = []
    for f in st_raw.get("features", []):
        props = f.get("properties", {})
        raw_name = props.get("STNAME_SH") or props.get("STNAME") or props.get("NAME_1") or props.get("ST_NM") or props.get("state") or props.get("name") or ""
        cs = canon_state(raw_name)
        match = st_by_canon.get(cs)
        if match:
            matched_states += 1
        out_state_feats.append({
            "type": "Feature",
            "properties": {
                "name": match["state"] if match else raw_name.title(),
                "state_slug": match["state_slug"] if match else state_slug(raw_name),
                "matched": bool(match),
            },
            "geometry": simplify_geom(f["geometry"], prec=4, eps=0.003),
        })
    (OUT_DIR / "india_states.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": out_state_feats}, separators=(",", ":")),
        encoding="utf-8",
    )
    print(f"  States matched: {matched_states}/{len(out_state_feats)}")

    # --- Process Districts GeoJSON (820 modern LGD districts, ultra-sharp eps=0.0005 ≈ 50m) ---
    print("Matching India Districts GeoJSON (modern 820-district LGD)...")
    geo_out = OUT_DIR / "geo"
    geo_out.mkdir(parents=True, exist_ok=True)
    # Remove any old per-state geojson files before regenerating
    for old_f in geo_out.glob("*.geojson"):
        old_f.unlink()

    dt_raw = json.loads((GEO_DIR / "india_districts_v2.geojson").read_text(encoding="utf-8"))
    dist_by_key = {d["geo_key"]: d for d in districts_index}
    by_state_canon = defaultdict(list)
    for d in districts_index:
        by_state_canon[canon_state(d["state"])].append((canon_dist(d["district"]), d))

    matched_polys = 0
    matched_keys = set()
    by_slug_feats: dict[str, list[dict]] = defaultdict(list)
    for f in dt_raw.get("features", []):
        props = f.get("properties", {})
        s_raw = (props.get("state") or props.get("NAME_1") or props.get("ST_NM") or "").strip()
        d_raw = (props.get("district") or props.get("NAME_2") or props.get("DISTRICT") or props.get("dtname") or "").strip()
        cs = canon_state(s_raw)
        cd = canon_dist(d_raw)
        gk = f"{cs}|{cd}"
        rec = dist_by_key.get(gk)
        if not rec:
            cd_words = tuple(sorted(cd.split()))
            cands = list(by_state_canon.get(cs, []))
            for nd, candidate in cands:
                if nd and cd and (nd == cd or tuple(sorted(nd.split())) == cd_words):
                    rec = candidate
                    break
            if not rec:
                for nd, candidate in cands:
                    if nd and cd and len(cd) >= 4 and (cd in nd or nd in cd):
                        rec = candidate
                        break
        if rec:
            matched_polys += 1
            matched_keys.add(rec["geo_key"])
            rec["has_polygon"] = True
            if rec["geo_key"] in state_slug_to_districts[rec["state_slug"]]:
                state_slug_to_districts[rec["state_slug"]][rec["geo_key"]]["has_polygon"] = True

        # Always keep the polygon inside its parent state's GeoJSON so NO district is missing!
        st_match = st_by_canon.get(cs)
        target_slug = rec["state_slug"] if rec else (st_match["state_slug"] if st_match else state_slug(s_raw))
        # Only emit polygons that belong to a state represented in the explorer index.
        # Unmatched source features can otherwise create unrequestable files such as
        # `.geojson` or compound aliases that have no corresponding state page.
        if target_slug not in state_slug_to_districts:
            continue
        display_state = rec["state"] if rec else (st_match["state"] if st_match else s_raw.title())
        display_dist = rec["district"] if rec else d_raw.title()

        by_slug_feats[target_slug].append({
            "type": "Feature",
            "properties": {
                "district": display_dist,
                "state": display_state,
                "state_slug": target_slug,
                "geo_key": rec["geo_key"] if rec else None,
                "matched": bool(rec),
            },
            "geometry": simplify_geom(f["geometry"], prec=4, eps=0.0005),
        })

    # Write razor-sharp per-state district GeoJSON files for lazy loading on zoom-in
    for slug, feats in by_slug_feats.items():
        (geo_out / f"{slug}.geojson").write_text(
            json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")),
            encoding="utf-8",
        )
    print(f"  Wrote {len(by_slug_feats)} ultra-sharp per-state GeoJSON files in {geo_out}")
    print(f"  District polygons drawn: {len(dt_raw.get('features', []))} | Matched to NCRB: {matched_polys} | NCRB districts with polygon: {len(matched_keys)}/{len(districts_index)}")

    # Write per-state lazy detail JSON files
    for slug, dist_map in state_slug_to_districts.items():
        (OUT_DIR / "states" / f"{slug}.json").write_text(
            json.dumps(dist_map, separators=(",", ":")),
            encoding="utf-8",
        )

    # Write main lightweight index.json
    index_payload = {
        "total_states": len(states_index_map),
        "total_districts": len(districts_index),
        "polygon_matched_districts": len(matched_keys),
        "polygon_total_features": len(dt_raw.get("features", [])),
        "states": sorted(states_index_map.values(), key=lambda x: x["bns_2024"], reverse=True),
        "districts": districts_index,
        "topic_labels": {
            "total": "Total Recorded Crimes",
            "women_child": "Women & Child Offences",
            "theft": "Theft (All Types)",
            "vehicle_theft": "Vehicle / Auto Theft",
            "murder": "Murder",
            "robbery": "Robbery",
            "kidnapping": "Kidnapping & Abduction",
            "assault_hurt": "Assault / Hurt",
            "cheating_fraud": "Cheating & Fraud",
        },
    }
    (OUT_DIR / "index.json").write_text(json.dumps(index_payload, separators=(",", ":")), encoding="utf-8")
    print(f"Done! Explorer bundle written to {OUT_DIR}")


if __name__ == "__main__":
    main()
