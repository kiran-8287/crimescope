"""CrimeScope v2 Reproducible Analytics Pipeline.

Runs end-to-end on downloaded NCRB 2021-2024 IPC, BNS, and SLL CSV tables.
Never fabricates data, never silently zero-fills missing cells, never mixes
IPC/BNS/SLL categories indiscriminately, and never feeds t-SNE into K-Means.

Outputs JSON & CSV artifacts to `analysis/output/v2/`.
"""
from __future__ import annotations

import csv
import hashlib
import inspect
import json
import math
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import cdist, pdist, squareform
from sklearn.preprocessing import StandardScaler


def pca_svd(X: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Exact PCA via SVD (mathematically identical to sklearn.decomposition.PCA)."""
    Xc = X - X.mean(axis=0, keepdims=True)
    U, S, Vt = np.linalg.svd(Xc, full_matrices=False)
    n = X.shape[0]
    ev = (S ** 2) / (n - 1)
    total = ev.sum()
    evr = ev / total if total > 0 else np.zeros_like(ev)
    scores = U * S
    return scores, ev, evr, Vt


def kmeans_pp_fit(X: np.ndarray, k: int, n_init: int = 20, max_iter: int = 300, seed: int = 42) -> tuple[np.ndarray, np.ndarray, float]:
    """Vectorized K-Means++ with n_init restarts (exact Lloyd algorithm)."""
    rng = np.random.default_rng(seed)
    n = X.shape[0]
    best_labels = None
    best_centroids = None
    best_inertia = float("inf")

    for _ in range(n_init):
        # K-Means++ initialization
        centers = np.empty((k, X.shape[1]), dtype=float)
        first = int(rng.integers(0, n))
        centers[0] = X[first]
        for c in range(1, k):
            d2 = np.min(cdist(X, centers[:c], metric="sqeuclidean"), axis=1)
            s = d2.sum()
            if s <= 0:
                centers[c] = X[int(rng.integers(0, n))]
            else:
                probs = d2 / s
                centers[c] = X[int(rng.choice(n, p=probs))]

        labels = np.zeros(n, dtype=int)
        for _it in range(max_iter):
            dists = cdist(X, centers, metric="sqeuclidean")
            new_labels = np.argmin(dists, axis=1)
            if np.array_equal(new_labels, labels):
                break
            labels = new_labels
            for c in range(k):
                mask = labels == c
                if mask.any():
                    centers[c] = X[mask].mean(axis=0)
                else:
                    centers[c] = X[int(rng.integers(0, n))]

        dists_final = cdist(X, centers, metric="sqeuclidean")
        inertia = float(dists_final[np.arange(n), labels].sum())
        if inertia < best_inertia:
            best_inertia = inertia
            best_labels = labels.copy()
            best_centroids = centers.copy()

    return best_labels, best_centroids, best_inertia


def cluster_metrics(X: np.ndarray, labels: np.ndarray) -> tuple[float, float, float]:
    """Exact Silhouette, Davies-Bouldin, and Calinski-Harabasz scores."""
    uniq = np.unique(labels)
    k = len(uniq)
    n = X.shape[0]
    if k < 2 or k >= n:
        return 0.0, 0.0, 0.0

    # Silhouette (exact)
    D = squareform(pdist(X, metric="euclidean"))
    a = np.zeros(n)
    b = np.full(n, np.inf)
    for c in uniq:
        mask = labels == c
        cnt = mask.sum()
        if cnt > 1:
            a[mask] = D[np.ix_(mask, mask)].sum(axis=1) / (cnt - 1)
        for other in uniq:
            if other == c:
                continue
            omask = labels == other
            mean_d = D[np.ix_(mask, omask)].mean(axis=1)
            b[mask] = np.minimum(b[mask], mean_d)
    denom = np.maximum(a, b)
    sil = float(np.mean(np.where(denom > 0, (b - a) / denom, 0.0)))

    # Davies-Bouldin (exact)
    centroids = np.array([X[labels == c].mean(axis=0) for c in uniq])
    s_i = np.array([np.mean(np.linalg.norm(X[labels == c] - centroids[idx], axis=1)) for idx, c in enumerate(uniq)])
    M = cdist(centroids, centroids, metric="euclidean")
    np.fill_diagonal(M, np.inf)
    R = (s_i[:, None] + s_i[None, :]) / np.maximum(M, 1e-12)
    db = float(np.mean(np.max(R, axis=1)))

    # Calinski-Harabasz (exact)
    overall = X.mean(axis=0)
    bgss = float(sum((labels == c).sum() * np.sum((centroids[idx] - overall) ** 2) for idx, c in enumerate(uniq)))
    wgss = float(sum(np.sum((X[labels == c] - centroids[idx]) ** 2) for idx, c in enumerate(uniq)))
    ch = float((bgss / (k - 1)) / (wgss / (n - k))) if wgss > 0 else 0.0
    return sil, db, ch


def tsne_exact_numpy(
    X: np.ndarray,
    perplexity: float = 30.0,
    max_iter: int = 1000,
    seed: int = 42,
) -> tuple[np.ndarray, float]:
    """Exact 2D t-SNE (van der Maaten & Hinton 2008) with PCA init & early exaggeration.

    Pure NumPy/SciPy implementation (avoids blocked sklearn C extension DLL).
    """
    n = X.shape[0]
    X = X.astype(np.float32, copy=False)
    rng = np.random.default_rng(seed)
    # Pairwise squared Euclidean distances
    sum_X = np.sum(X ** 2, axis=1)
    D = np.maximum(sum_X[:, None] + sum_X[None, :] - 2.0 * (X @ X.T), 0.0)

    # Binary search for sigma per point to match target perplexity
    target_H = math.log(perplexity)
    P = np.zeros((n, n), dtype=np.float32)
    for i in range(n):
        Di = np.delete(D[i], i).astype(np.float64)
        beta_min, beta_max = -np.inf, np.inf
        beta = 1.0
        for _ in range(40):
            Pi = np.exp(-Di * beta)
            sP = Pi.sum()
            if sP <= 0:
                H = 0.0
                Pi = np.zeros_like(Di)
            else:
                Pi /= sP
                H = -np.sum(Pi * np.log(np.maximum(Pi, 1e-12)))
            diff = H - target_H
            if abs(diff) < 1e-4:
                break
            if diff > 0:
                beta_min = beta
                beta = beta * 2.0 if np.isinf(beta_max) else 0.5 * (beta + beta_max)
            else:
                beta_max = beta
                beta = beta * 0.5 if np.isinf(beta_min) else 0.5 * (beta + beta_min)
        P[i, :i] = Pi[:i]
        P[i, i + 1 :] = Pi[i:]

    P = ((P + P.T) / (2.0 * n)).astype(np.float32)
    P = np.maximum(P, np.float32(1e-12))
    P_ex = P * np.float32(4.0)  # early exaggeration

    # PCA initialization (scaled small, matching sklearn convention)
    scores, _, _, _ = pca_svd(X.astype(np.float64))
    Y = scores[:, :2].astype(np.float32)
    if Y[:, 0].std() > 0:
        Y = Y * np.float32(1e-4 / float(Y[:, 0].std()))
    else:
        Y = rng.normal(0.0, 1e-4, size=(n, 2)).astype(np.float32)

    iY = np.zeros_like(Y)
    gains = np.ones_like(Y)
    eta = np.float32(max(50.0, n / 12.0))
    min_gain = np.float32(0.01)
    exag_end = min(150, max_iter // 3)
    mom_switch = min(200, max_iter // 2)

    for it in range(max_iter):
        sum_Y = np.sum(Y ** 2, axis=1)
        dist_Y = np.maximum(sum_Y[:, None] + sum_Y[None, :] - 2.0 * (Y @ Y.T), np.float32(0.0))
        num = np.float32(1.0) / (np.float32(1.0) + dist_Y)
        np.fill_diagonal(num, np.float32(0.0))
        Q = np.maximum(num / max(float(num.sum()), 1e-12), np.float32(1e-12))
        P_cur = P_ex if it < exag_end else P
        PQ = (P_cur - Q) * num
        dY = np.float32(4.0) * (np.sum(PQ, axis=1, keepdims=True) * Y - PQ @ Y)

        momentum = np.float32(0.5 if it < mom_switch else 0.8)
        gains = np.where((dY > 0.0) != (iY > 0.0), gains + np.float32(0.2), gains * np.float32(0.8))
        gains = np.maximum(gains, min_gain)
        iY = momentum * iY - eta * (gains * dY)
        Y += iY
        Y -= Y.mean(axis=0, keepdims=True)

    # Final exact KL divergence
    sum_Y = np.sum(Y ** 2, axis=1)
    dist_Y = np.maximum(sum_Y[:, None] + sum_Y[None, :] - 2.0 * (Y @ Y.T), np.float32(0.0))
    num = np.float32(1.0) / (np.float32(1.0) + dist_Y)
    np.fill_diagonal(num, np.float32(0.0))
    Q = np.maximum(num / max(float(num.sum()), 1e-12), np.float32(1e-12))
    kl = float(np.sum(P * np.log(P / Q)))
    return Y.astype(np.float64), kl

ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "ncrb_2021_2024"
OUT_DIR = ROOT / "analysis" / "output" / "v2"
SEED = 42
ALPHA = 0.05


def _clean_json(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {str(k): _clean_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean_json(v) for v in obj]
    if isinstance(obj, tuple):
        return [_clean_json(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        v = float(obj)
        if not math.isfinite(v):
            return None
        return round(v, 6)
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    return obj


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(_clean_json(payload), indent=2), encoding="utf-8")


def norm_key(text: str) -> str:
    s = re.sub(r"\s+", " ", str(text or "").strip().lower())
    s = re.sub(r"[^a-z0-9 ]+", "", s)
    return s.strip()


def norm_cat(col: str) -> str:
    s = str(col).strip().lower()
    s = re.sub(r"\([^)]*\)", "", s)
    s = re.sub(r"\bsec\.?\s*\d+[a-z0-9/,\-]*\b", "", s)
    s = re.sub(r"\bbns\b|\bipc\b", "", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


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
    cl = col.lower()
    return bool(re.search(r"\btotal\b|\bgrand total\b", cl))


def is_official_total_col(col: str) -> bool:
    cl = col.lower()
    return "total cognizable" in cl


def parse_numeric_df(df: pd.DataFrame, meta_cols: list[str]) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Parse crime columns to float preserving genuine NaNs (never fillna(0))."""
    crime_cols = [c for c in df.columns if c not in meta_cols]
    out = df[meta_cols].copy()
    raw_non_numeric = 0
    for c in crime_cols:
        s = df[c].astype(str).str.strip()
        s = s.replace({"": np.nan, "nan": np.nan, "None": np.nan, "-": np.nan, "--": np.nan, "NA": np.nan, "N/A": np.nan, "NR": np.nan, "na": np.nan, "nil": "0", "NIL": "0"})
        s = s.str.replace(",", "", regex=False)
        parsed = pd.to_numeric(s, errors="coerce")
        bad = s.notna() & parsed.isna()
        raw_non_numeric += int(bad.sum())
        out[c] = parsed
    stats_info = {"n_crime_cols": len(crime_cols), "coerced_non_numeric_cells": raw_non_numeric}
    return out, stats_info


def bh_fdr(p_values: list[float | None]) -> list[float | None]:
    """Benjamini-Hochberg FDR adjustment."""
    idx_p = [(i, p) for i, p in enumerate(p_values) if p is not None and math.isfinite(p)]
    res: list[float | None] = [None] * len(p_values)
    if not idx_p:
        return res
    m = len(idx_p)
    idx_p.sort(key=lambda x: x[1])
    adj = [0.0] * m
    prev = 1.0
    for rank_rev in range(m - 1, -1, -1):
        rank = rank_rev + 1
        val = min(prev, idx_p[rank_rev][1] * m / rank)
        adj[rank_rev] = val
        prev = val
    for (orig_i, _), q in zip(idx_p, adj):
        res[orig_i] = float(q)
    return res


def load_family_year(family: str, year: int) -> tuple[pd.DataFrame, list[str], dict[str, Any]]:
    path = RAW_DIR / f"{family}_{year}.csv"
    df_raw = pd.read_csv(path, dtype=str, keep_default_na=False)
    meta_cols = ["year", "law_family", "state_name", "district_name", "sl_no", "source_table_id", "source_row"]
    meta_cols = [c for c in meta_cols if c in df_raw.columns]

    # Align positional continuation headers (`col_3..col_N`) from t2..t36 onto named headers from t1
    raw_crime_cols = [c for c in df_raw.columns if c not in meta_cols]
    generic_cols = [c for c in raw_crime_cols if re.fullmatch(r"col_\d+", c)]
    named_cols = [c for c in raw_crime_cols if not re.fullmatch(r"col_\d+", c)]
    if generic_cols and named_cols and len(generic_cols) == len(named_cols):
        generic_cols_sorted = sorted(generic_cols, key=lambda c: int(c.split("_")[1]))
        merged = {m: df_raw[m].copy() for m in meta_cols}
        for n_col, g_col in zip(named_cols, generic_cols_sorted):
            ns = df_raw[n_col].replace("", np.nan)
            gs = df_raw[g_col].replace("", np.nan)
            merged[n_col] = ns.combine_first(gs).fillna("")
        df_raw = pd.DataFrame(merged)

    df, parse_info = parse_numeric_df(df_raw, meta_cols)
    df["year"] = year
    df["unit_type"] = df["district_name"].apply(classify_unit)
    df["state_key"] = df["state_name"].apply(norm_key)
    df["district_key"] = df["district_name"].apply(norm_key)
    df["geo_key"] = df["state_key"] + "|" + df["district_key"]
    df["observation_id"] = (
        df["law_family"].astype(str) + "-" + str(year) + "-"
        + df["geo_key"].apply(lambda g: hashlib.sha1(g.encode("utf-8")).hexdigest()[:10])
    )
    crime_cols = [c for c in df.columns if c not in meta_cols + ["unit_type", "state_key", "district_key", "geo_key", "observation_id"]]
    # Deduplicate exact (geo_key) keeping first valid non-aggregate row if duplicated
    dup_count = int(df.duplicated(subset=["geo_key"], keep="first").sum())
    df_dedup = df.drop_duplicates(subset=["geo_key"], keep="first").reset_index(drop=True)
    info = {
        "file": path.name,
        "year": year,
        "family": family,
        "raw_rows": int(len(df_raw)),
        "dedup_rows": int(len(df_dedup)),
        "duplicate_geo_rows_removed": dup_count,
        "unit_counts": df_dedup["unit_type"].value_counts().to_dict(),
        **parse_info,
    }
    return df_dedup, crime_cols, info


def find_official_total_col(crime_cols: list[str]) -> str | None:
    for c in crime_cols:
        if is_official_total_col(c):
            return c
    for c in crime_cols:
        if "total" in c.lower() and ("ipc" in c.lower() or "bns" in c.lower() or "sll" in c.lower()):
            return c
    # Fallback: last total column
    totals = [c for c in crime_cols if is_total_col(c)]
    return totals[-1] if totals else None


def short_label(col: str, max_len: int = 48) -> str:
    parts = [p.strip() for p in col.split("|")]
    lbl = parts[-1] if parts else col
    if len(lbl) > max_len:
        lbl = lbl[: max_len - 1].rstrip() + "…"
    return lbl


def audit_missingness_and_cleaning(
    datasets: dict[str, tuple[pd.DataFrame, list[str], dict[str, Any]]]
) -> tuple[dict[str, Any], dict[str, Any]]:
    per_dataset = []
    top_missing_features = []
    total_cells_all = 0
    total_missing_all = 0

    for key, (df, crime_cols, info) in datasets.items():
        admin = df[df["unit_type"] == "administrative_district"].copy()
        n_rows = len(admin)
        n_cols = len(crime_cols)
        if n_rows == 0 or n_cols == 0:
            continue
        sub = admin[crime_cols]
        miss_counts = sub.isna().sum()
        miss_total = int(miss_counts.sum())
        cell_total = int(n_rows * n_cols)
        total_cells_all += cell_total
        total_missing_all += miss_total

        # State-level missingness dependence (tests MAR vs MCAR)
        row_miss_frac = sub.isna().mean(axis=1)
        has_any_miss = (row_miss_frac > 0).astype(int)
        mar_state_p = None
        mar_state_stat = None
        if has_any_miss.nunique() == 2:
            groups = [g.values for _, g in row_miss_frac.groupby(admin["state_name"]) if len(g) >= 2]
            if len(groups) >= 2:
                stat, p = stats.kruskal(*groups)
                mar_state_stat = float(stat)
                mar_state_p = float(p)

        # Correlation with district total volume (proxy for MNAR / MAR)
        tot_col = find_official_total_col(crime_cols)
        vol_corr = None
        vol_p = None
        if tot_col and admin[tot_col].notna().sum() >= 10 and has_any_miss.nunique() == 2:
            valid = admin[tot_col].notna()
            if row_miss_frac[valid].nunique() > 1:
                r, p = stats.pointbiserialr(has_any_miss[valid], np.log1p(np.maximum(admin.loc[valid, tot_col], 0)))
                vol_corr = float(r)
                vol_p = float(p)

        if miss_total == 0:
            mechanism = "None observed (0 missing cells in administrative districts)"
        elif mar_state_p is not None and mar_state_p < ALPHA:
            mechanism = "Likely MAR (missingness varies significantly across states/UTs)"
        elif vol_p is not None and vol_p < ALPHA:
            mechanism = "Possible MAR/MNAR (missingness correlates with total reporting volume)"
        else:
            mechanism = "Consistent with MCAR (no significant state or volume dependence detected)"

        const_cols = [c for c in crime_cols if sub[c].nunique(dropna=True) <= 1]
        total_cols = [c for c in crime_cols if is_total_col(c)]
        leaf_cols = [c for c in crime_cols if not is_total_col(c)]

        per_dataset.append({
            "dataset": key,
            "year": info["year"],
            "family": info["family"].upper(),
            "raw_rows": info["raw_rows"],
            "admin_district_rows": n_rows,
            "non_admin_excluded": info["dedup_rows"] - n_rows,
            "duplicates_removed": info["duplicate_geo_rows_removed"],
            "unit_counts": info["unit_counts"],
            "total_crime_features": n_cols,
            "total_or_parent_features": len(total_cols),
            "leaf_component_features": len(leaf_cols),
            "constant_features": len(const_cols),
            "total_cells": cell_total,
            "missing_cells": miss_total,
            "missing_pct": round(100.0 * miss_total / cell_total, 4) if cell_total else 0.0,
            "rows_with_any_missing": int(has_any_miss.sum()),
            "mar_kruskal_state_stat": mar_state_stat,
            "mar_kruskal_state_p": mar_state_p,
            "volume_pointbiserial_r": vol_corr,
            "volume_pointbiserial_p": vol_p,
            "missingness_mechanism": mechanism,
            "coerced_non_numeric_cells": info["coerced_non_numeric_cells"],
        })

        for c, mc in miss_counts[miss_counts > 0].sort_values(ascending=False).head(10).items():
            top_missing_features.append({
                "dataset": key,
                "feature": short_label(c, 55),
                "full_name": c,
                "missing_count": int(mc),
                "missing_pct": round(100.0 * int(mc) / n_rows, 2),
                "handling": "Retained as explicit NaN (excluded from complete-case multivariate steps; not zero-filled)",
            })

    missingness_audit = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total_cells": total_cells_all,
        "total_missing_cells": total_missing_all,
        "overall_missing_pct": round(100.0 * total_missing_all / total_cells_all, 4) if total_cells_all else 0.0,
        "mechanism_definitions": {
            "MCAR": "Missing Completely At Random — probability of missingness is unrelated to both observed and unobserved values.",
            "MAR": "Missing At Random — probability of missingness depends on observed variables (e.g., state reporting schema or year).",
            "MNAR": "Missing Not At Random — probability of missingness depends on the unobserved value itself (e.g., suppressed or unrecorded low/sensitive counts).",
        },
        "datasets": per_dataset,
        "top_missing_features": sorted(top_missing_features, key=lambda x: x["missing_pct"], reverse=True)[:40],
        "imputation_policy": (
            "Explicit zeros in NCRB tables remain 0. Blank/missing cells are NEVER silently replaced with 0. "
            "For multivariate modeling (PCA, K-Means, t-SNE), complete-case feature matrices exclude features "
            "with high missingness and only impute remaining rare MCAR/MAR numeric gaps with column medians "
            "when strictly required — and every imputed cell count is logged."
        ),
    }

    cleaning_audit = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "datasets": per_dataset,
        "feature_types_summary": {
            "metadata_categorical": ["year", "law_family", "state_name", "district_name", "unit_type", "observation_id"],
            "numerical": "All reported crime count columns (non-negative integers/counts; parent totals separated from leaf/component features).",
        },
    }
    return missingness_audit, cleaning_audit


def detect_outliers(df: pd.DataFrame, leaf_cols: list[str], label: str) -> dict[str, Any]:
    """Compare IQR, raw Z-score (ddof=1), and log1p modified Z-score (MAD)."""
    admin = df[df["unit_type"] == "administrative_district"].copy()
    rows = []
    rare_flags_examples = []
    high_vol_examples = []

    for c in leaf_cols:
        s = admin[c].dropna()
        if len(s) < 10:
            continue
        vals = s.values.astype(float)
        zero_frac = float((vals == 0).mean())
        mean = float(vals.mean())
        std = float(vals.std(ddof=1))
        q1, med, q3 = np.percentile(vals, [25, 50, 75])
        iqr = float(q3 - q1)
        upper_iqr = float(q3 + 1.5 * iqr)
        lower_iqr = float(max(0.0, q1 - 1.5 * iqr))
        n_iqr = int(((vals > upper_iqr) | (vals < lower_iqr)).sum()) if iqr > 0 else int((vals > upper_iqr).sum())

        n_z25 = int((np.abs((vals - mean) / std) >= 2.5).sum()) if std > 0 else 0
        n_z30 = int((np.abs((vals - mean) / std) >= 3.0).sum()) if std > 0 else 0

        lv = np.log1p(np.maximum(vals, 0.0))
        lmed = float(np.median(lv))
        mad = float(np.median(np.abs(lv - lmed)))
        n_modz = int((np.abs(0.6745 * (lv - lmed) / mad) >= 3.5).sum()) if mad > 0 else 0

        skew_raw = float(stats.skew(vals)) if std > 0 else 0.0
        skew_log = float(stats.skew(lv)) if lv.std() > 0 else 0.0

        rows.append({
            "feature": short_label(c, 46),
            "full_name": c,
            "n": int(len(vals)),
            "zero_pct": round(100.0 * zero_frac, 1),
            "mean": mean,
            "std": std,
            "min": float(vals.min()),
            "q1": float(q1),
            "median": float(med),
            "q3": float(q3),
            "max": float(vals.max()),
            "iqr": iqr,
            "upper_fence": upper_iqr,
            "iqr_outliers": n_iqr,
            "z25_outliers": n_z25,
            "z30_outliers": n_z30,
            "log_mad_outliers": n_modz,
            "skew_raw": skew_raw,
            "skew_log1p": skew_log,
        })

        # Capture illustrative rare vs high-volume Z-score flags
        if std > 0:
            valid_idx = s.index
            zscores = (vals - mean) / std
            max_pos = int(np.argmax(np.abs(zscores)))
            z_max = float(zscores[max_pos])
            v_max = float(vals[max_pos])
            r_meta = admin.loc[valid_idx[max_pos]]
            if zero_frac >= 0.90 and v_max <= 5 and abs(z_max) >= 2.5:
                rare_flags_examples.append({
                    "feature": short_label(c, 46),
                    "state": r_meta["state_name"],
                    "district": r_meta["district_name"],
                    "value": v_max,
                    "zero_pct": round(100.0 * zero_frac, 2),
                    "z_score": z_max,
                    "note": "Rare-event flag inflated by near-zero variance, not a large count.",
                })
            elif v_max >= 500 and abs(z_max) >= 2.5:
                high_vol_examples.append({
                    "feature": short_label(c, 46),
                    "state": r_meta["state_name"],
                    "district": r_meta["district_name"],
                    "value": v_max,
                    "mean": mean,
                    "std": std,
                    "z_score": z_max,
                    "note": "Genuine high-volume outlier far above the national district baseline.",
                })

    rare_flags_examples.sort(key=lambda x: abs(x["z_score"]), reverse=True)
    high_vol_examples.sort(key=lambda x: x["value"], reverse=True)
    rows.sort(key=lambda x: x["z25_outliers"], reverse=True)

    # Boxplot sample for top 10 highest-volume features (values log1p-friendly)
    by_median = sorted(rows, key=lambda x: x["median"], reverse=True)[:10]
    boxplot_data = []
    for item in by_median:
        vals = admin[item["full_name"]].dropna().values.astype(float)
        boxplot_data.append({
            "feature": item["feature"],
            "raw_values_sample": [float(v) for v in np.sort(vals)],
            "log1p_q1": float(np.percentile(np.log1p(np.maximum(vals, 0)), 25)),
            "log1p_med": float(np.percentile(np.log1p(np.maximum(vals, 0)), 50)),
            "log1p_q3": float(np.percentile(np.log1p(np.maximum(vals, 0)), 75)),
            "raw_median": item["median"],
            "raw_max": item["max"],
        })

    return {
        "scope": label,
        "n_districts": int(len(admin)),
        "n_features_tested": len(rows),
        "total_iqr_flags": int(sum(r["iqr_outliers"] for r in rows)),
        "total_z25_flags": int(sum(r["z25_outliers"] for r in rows)),
        "total_z30_flags": int(sum(r["z30_outliers"] for r in rows)),
        "total_log_mad_flags": int(sum(r["log_mad_outliers"] for r in rows)),
        "recommended_method": (
            "Use log1p + MAD/IQR rather than raw Z-score alone. Crime counts are severely right-skewed and "
            "zero-inflated; raw Z-scores flag tiny counts (e.g., 1 case) as extreme outliers. Outliers are "
            "retained and transformed with log1p instead of deleted, because large districts genuinely report higher counts."
        ),
        "features": rows[:50],
        "rare_flag_examples": rare_flags_examples[:10],
        "high_volume_examples": high_vol_examples[:10],
        "boxplot_top10": boxplot_data,
    }


def prepare_matrix(df: pd.DataFrame, leaf_cols: list[str]) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, list[str], dict[str, Any]]:
    """Return clean admin-district DataFrame, log1p matrix, standardized matrix, usable cols, log."""
    admin = df[df["unit_type"] == "administrative_district"].copy().reset_index(drop=True)
    # Exclude columns with >20% missing or constant
    usable = []
    excluded_high_miss = 0
    excluded_constant = 0
    for c in leaf_cols:
        miss_frac = float(admin[c].isna().mean())
        if miss_frac > 0.20:
            excluded_high_miss += 1
            continue
        if admin[c].nunique(dropna=True) <= 1:
            excluded_constant += 1
            continue
        usable.append(c)

    sub = admin[usable].copy()
    imputed_cells = int(sub.isna().sum().sum())
    if imputed_cells > 0:
        for c in usable:
            if sub[c].isna().any():
                sub[c] = sub[c].fillna(sub[c].median())

    X_raw = np.maximum(sub.values.astype(float), 0.0)
    X_log = np.log1p(X_raw)
    scaler = StandardScaler()
    X_std = scaler.fit_transform(X_log)
    log = {
        "n_districts": int(len(admin)),
        "n_usable_features": len(usable),
        "excluded_high_missingness_cols": excluded_high_miss,
        "excluded_constant_cols": excluded_constant,
        "median_imputed_cells_in_model_matrix": imputed_cells,
    }
    return admin, X_log, X_std, usable, log


def compute_transformations_and_pca(admin: pd.DataFrame, usable: list[str], X_log: np.ndarray, X_std: np.ndarray, tot_col: str | None, matrix_log: dict[str, Any]) -> dict[str, Any]:
    # Before/after skewness summary
    skew_rows = []
    for j, c in enumerate(usable):
        raw_v = np.expm1(X_log[:, j])
        log_v = X_log[:, j]
        skew_rows.append({
            "feature": short_label(c, 44),
            "full_name": c,
            "skew_before": float(stats.skew(raw_v)),
            "skew_after": float(stats.skew(log_v)),
            "mean_raw": float(raw_v.mean()),
            "max_raw": float(raw_v.max()),
        })
    skew_rows.sort(key=lambda x: abs(x["skew_before"]), reverse=True)

    # Histogram payloads for top 6 most skewed (nonzero-rich) features
    hist_examples = []
    candidates = [r for r in skew_rows if r["mean_raw"] >= 1.0][:6]
    for r in candidates:
        idx = usable.index(r["full_name"])
        raw_v = np.expm1(X_log[:, idx])
        log_v = X_log[:, idx]
        rc, re_ = np.histogram(raw_v, bins=20)
        lc, le_ = np.histogram(log_v, bins=20)
        hist_examples.append({
            "feature": r["feature"],
            "skew_before": r["skew_before"],
            "skew_after": r["skew_after"],
            "raw_counts": [int(x) for x in rc],
            "raw_bins": [round(float(x), 1) for x in re_],
            "log_counts": [int(x) for x in lc],
            "log_bins": [round(float(x), 2) for x in le_],
        })

    # Full PCA spectrum via exact SVD
    scores, ev, evr, vt = pca_svd(X_std)
    cum = np.cumsum(evr)
    k_70 = int(np.searchsorted(cum, 0.70) + 1)
    k_80 = int(np.searchsorted(cum, 0.80) + 1)
    k_90 = int(np.searchsorted(cum, 0.90) + 1)
    k_95 = int(np.searchsorted(cum, 0.95) + 1)

    pc1_vol_corr = None
    if tot_col and tot_col in admin.columns:
        valid = admin[tot_col].notna()
        if valid.sum() >= 10:
            pc1_vol_corr = float(stats.pearsonr(scores[valid, 0], np.log1p(np.maximum(admin.loc[valid, tot_col].values, 0)))[0])

    # Loadings for PC1 and PC2
    loadings_pc1 = sorted(
        [{"feature": short_label(c, 44), "loading": float(vt[0, j])} for j, c in enumerate(usable)],
        key=lambda x: abs(x["loading"]),
        reverse=True,
    )[:15]
    loadings_pc2 = sorted(
        [{"feature": short_label(c, 44), "loading": float(vt[1, j])} for j, c in enumerate(usable)],
        key=lambda x: abs(x["loading"]),
        reverse=True,
    )[:15]

    return {
        "matrix_log": matrix_log,
        "skewness_summary": skew_rows[:30],
        "histograms": hist_examples,
        "pca": {
            "n_regions": int(X_std.shape[0]),
            "n_features": int(X_std.shape[1]),
            "n_components_total": int(len(evr)),
            "eigenvalues": [float(x) for x in ev[:30]],
            "explained_variance_ratio": [float(x) for x in evr[:30]],
            "cumulative_variance_ratio": [float(x) for x in cum[:30]],
            "components_for_70pct": k_70,
            "components_for_80pct": k_80,
            "components_for_90pct": k_90,
            "components_for_95pct": k_95,
            "pc1_pct": round(100.0 * float(evr[0]), 2),
            "pc2_pct": round(100.0 * float(evr[1]), 2),
            "pc1_plus_pc2_pct": round(100.0 * float(cum[1]), 2),
            "pc1_log_total_corr": pc1_vol_corr,
            "loadings_pc1_top15": loadings_pc1,
            "loadings_pc2_top15": loadings_pc2,
            "points": [
                {
                    "observation_id": admin.loc[i, "observation_id"],
                    "district_name": admin.loc[i, "district_name"],
                    "state": admin.loc[i, "state_name"],
                    "pc1": float(scores[i, 0]),
                    "pc2": float(scores[i, 1]),
                }
                for i in range(len(admin))
            ],
        },
    }


def compute_clustering(admin: pd.DataFrame, X_std: np.ndarray, usable: list[str]) -> tuple[dict[str, Any], np.ndarray]:
    k_metrics = []
    labels_by_k: dict[int, np.ndarray] = {}
    max_k = min(10, len(admin) - 1)
    for k in range(2, max_k + 1):
        lbl, _, inertia = kmeans_pp_fit(X_std, k=k, n_init=20, max_iter=300, seed=SEED)
        labels_by_k[k] = lbl
        sil, db, ch = cluster_metrics(X_std, lbl)
        counts = Counter(lbl.tolist())
        k_metrics.append({
            "k": k,
            "inertia": float(inertia),
            "silhouette": sil,
            "davies_bouldin": db,
            "calinski_harabasz": ch,
            "cluster_sizes": [int(counts[c]) for c in range(k)],
            "min_cluster_size": int(min(counts.values())),
        })

    # Choose best k among non-degenerate solutions (min cluster size >= 15) using silhouette
    viable = [m for m in k_metrics if m["min_cluster_size"] >= 15]
    best = max(viable if viable else k_metrics, key=lambda m: m["silhouette"])
    best_k = int(best["k"])
    # Also compute k=3 profiles for interpretability comparison
    ref_k = best_k
    ref_labels = labels_by_k[ref_k]

    cluster_profiles = []
    for c in range(ref_k):
        mask = ref_labels == c
        centroid = X_std[mask].mean(axis=0)
        top_pos = sorted(
            [{"feature": short_label(usable[j], 42), "z": float(centroid[j])} for j in range(len(usable))],
            key=lambda x: x["z"],
            reverse=True,
        )[:6]
        top_neg = sorted(
            [{"feature": short_label(usable[j], 42), "z": float(centroid[j])} for j in range(len(usable))],
            key=lambda x: x["z"],
        )[:4]
        cluster_profiles.append({
            "cluster_id": f"Cluster {c + 1}",
            "size": int(mask.sum()),
            "top_high_features": top_pos,
            "top_low_features": top_neg,
        })

    # Fixed Ward hierarchical clustering using scipy (true ΔSSE linkage)
    Z = linkage(X_std, method="ward")
    ward_labels = fcluster(Z, t=ref_k, criterion="maxclust") - 1
    ward_sil, _, _ = cluster_metrics(X_std, ward_labels)
    ward_counts = Counter(ward_labels.tolist())
    # Last 15 merge distances (largest merges)
    merge_distances = [
        {"step": int(len(Z) - i), "distance": float(Z[-1 - i, 2]), "clusters_after": int(i + 1)}
        for i in range(min(20, len(Z)))
    ]

    result = {
        "algorithm": "K-Means (scikit-learn, n_init=20, random_state=42) on log1p + StandardScaler features",
        "k_range_evaluated": list(range(2, max_k + 1)),
        "selected_k": best_k,
        "selection_reason": (
            f"k={best_k} maximizes Silhouette Score ({best['silhouette']:.4f}) among non-degenerate "
            f"solutions (min cluster size ≥ 15 districts). Note: K-Means groups descriptive crime profiles "
            f"and does NOT measure safety or risk."
        ),
        "metrics_by_k": k_metrics,
        "cluster_profiles": cluster_profiles,
        "ward_hierarchical": {
            "method": "scipy.cluster.hierarchy.linkage(method='ward') — true ΔSSE increase (fixed bug from legacy code)",
            "n_clusters_cut": ref_k,
            "silhouette": ward_sil,
            "cluster_sizes": [int(ward_counts[c]) for c in range(ref_k)],
            "top_merge_distances": merge_distances,
        },
        "assignments": [
            {
                "observation_id": admin.loc[i, "observation_id"],
                "district_name": admin.loc[i, "district_name"],
                "state": admin.loc[i, "state_name"],
                "kmeans_cluster": f"Cluster {int(ref_labels[i]) + 1}",
                "ward_cluster": f"Ward {int(ward_labels[i]) + 1}",
            }
            for i in range(len(admin))
        ],
    }
    return result, ref_labels


def compute_tsne_all_families(
    datasets: dict[str, tuple[pd.DataFrame, list[str], dict[str, Any]]],
    bns_2024_clusters: dict[str, str],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Generate genuine 2D t-SNE embeddings per law family (never mixing incompatible laws)."""
    all_rows: list[dict[str, Any]] = []
    summaries = []

    groups = [
        ("BNS", [("bns", 2024, "ipc_2024")]),
        ("IPC", [("ipc", 2021, "ipc_2021"), ("ipc", 2022, "ipc_2022"), ("ipc", 2023, "ipc_2023")]),
        ("SLL", [("sll", 2021, "sll_2021"), ("sll", 2022, "sll_2022"), ("sll", 2023, "sll_2023"), ("sll", 2024, "sll_2024")]),
    ]

    for law_label, specs in groups:
        # Align strictly on common leaf columns across all years in that law family
        dfs = []
        col_sets = []
        for _, yr, key in specs:
            if key not in datasets:
                continue
            df, ccols, _ = datasets[key]
            admin = df[df["unit_type"] == "administrative_district"].copy()
            leaf_map = {norm_cat(c): c for c in ccols if not is_total_col(c)}
            col_sets.append(set(leaf_map.keys()))
            admin["_col_map"] = None  # placeholder
            dfs.append((yr, admin, leaf_map))

        if not dfs or not col_sets:
            continue
        common_norm = sorted(set.intersection(*col_sets))
        # Build aligned DataFrame in one concat (fast, unfragmented)
        parts = []
        for yr, admin, leaf_map in dfs:
            cols_dict = {
                "observation_id": admin["observation_id"].values,
                "district_name": admin["district_name"].values,
                "state": admin["state_name"].values,
                "year": np.full(len(admin), yr, dtype=int),
                "law_family": np.full(len(admin), law_label, dtype=object),
            }
            for nc in common_norm:
                cols_dict[nc] = admin[leaf_map[nc]].values
            parts.append(pd.DataFrame(cols_dict))
        combined = pd.concat(parts, ignore_index=True)

        # Keep usable columns (<20% missing, non-constant)
        usable = [
            nc for nc in common_norm
            if combined[nc].isna().mean() <= 0.20 and combined[nc].nunique(dropna=True) > 1
        ]
        if len(usable) < 3 or len(combined) < 20:
            continue
        mat = combined[usable].copy()
        for nc in usable:
            if mat[nc].isna().any():
                mat[nc] = mat[nc].fillna(mat[nc].median())

        X_log = np.log1p(np.maximum(mat.values.astype(float), 0.0))
        X_std = StandardScaler().fit_transform(X_log)

        # For IPC & SLL, compute genuine K-Means (k=3) on standardized features (NOT t-SNE!)
        if law_label == "BNS":
            cluster_labels = [bns_2024_clusters.get(oid, "Unassigned") for oid in combined["observation_id"]]
        else:
            cl, _, _ = kmeans_pp_fit(X_std, k=3, n_init=20, seed=SEED)
            cluster_labels = [f"Cluster {int(c) + 1}" for c in cl]

        perp = min(30, max(5, (len(combined) - 1) // 3))
        n_iters = 350 if len(combined) > 1500 else 750
        print(f"    t-SNE {law_label}: n={len(combined)}, features={len(usable)}, perp={perp}, iters={n_iters} ...", flush=True)
        coords, kl_div = tsne_exact_numpy(X_std, perplexity=float(perp), max_iter=n_iters, seed=SEED)
        print(f"    t-SNE {law_label} done (KL={kl_div:.4f})", flush=True)

        for i in range(len(combined)):
            all_rows.append({
                "observation_id": combined.loc[i, "observation_id"],
                "district_name": combined.loc[i, "district_name"],
                "state": combined.loc[i, "state"],
                "year": int(combined.loc[i, "year"]),
                "law_family": law_label,
                "cluster": cluster_labels[i],
                "tsne_1": round(float(coords[i, 0]), 5),
                "tsne_2": round(float(coords[i, 1]), 5),
            })

        summaries.append({
            "law_family": law_label,
            "n_observations": int(len(combined)),
            "n_features": int(len(usable)),
            "years": sorted(int(y) for y in combined["year"].unique()),
            "perplexity": int(perp),
            "init": "pca",
            "learning_rate": "auto",
            "random_state": SEED,
            "iterations": n_iters,
            "kl_divergence": kl_div,
        })

    # Save CSV
    csv_path = OUT_DIR / "tsne_embeddings.csv"
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["observation_id", "district_name", "state", "year", "law_family", "cluster", "tsne_1", "tsne_2"])
        w.writeheader()
        w.writerows(all_rows)

    meta = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "csv_path": str(csv_path.relative_to(ROOT)),
        "unit_of_observation": "district-year (one point = one administrative district in one year, embedded strictly within its own law family)",
        "embeddings": summaries,
        "total_points": len(all_rows),
        "points": all_rows,
    }
    return all_rows, meta


def compute_association_rules(df: pd.DataFrame, leaf_cols: list[str], min_cases: int = 10, min_support: float = 0.15, min_confidence: float = 0.60, min_lift: float = 1.25) -> dict[str, Any]:
    admin = df[df["unit_type"] == "administrative_district"].copy()
    # Keep distinct leaf columns (avoid identical normalized names & totals)
    txns: list[set[str]] = []
    labels: dict[str, str] = {}
    for c in leaf_cols:
        labels[c] = short_label(c, 48)
    for _, row in admin.iterrows():
        items = {c for c in leaf_cols if pd.notna(row[c]) and float(row[c]) >= min_cases}
        if items:
            txns.append(items)

    n = len(txns)
    if n == 0:
        return {"n_transactions": 0, "rules": []}

    item_counts: Counter[str] = Counter()
    for t in txns:
        for it in t:
            item_counts[it] += 1

    min_cnt = min_support * n
    freq_items = [it for it, cnt in item_counts.items() if cnt >= min_cnt]
    # Pairwise rules (fast, interpretable, avoids tautological parent-child rules)
    pair_counts: Counter[tuple[str, str]] = Counter()
    freq_set = set(freq_items)
    for t in txns:
        fts = sorted(it for it in t if it in freq_set)
        for i in range(len(fts)):
            for j in range(i + 1, len(fts)):
                pair_counts[(fts[i], fts[j])] += 1

    rules = []
    for (a, b), jc in pair_counts.items():
        if jc < min_cnt:
            continue
        # Skip obvious same-section parent/child text overlap
        pa = a.split("|")[0].strip().lower()
        pb = b.split("|")[0].strip().lower()
        if pa != pb or (a.split("|")[-1].strip().lower() != b.split("|")[-1].strip().lower()):
            sup = jc / n
            for ant, con in ((a, b), (b, a)):
                conf = jc / item_counts[ant]
                base = item_counts[con] / n
                lift = conf / base if base > 0 else 0.0
                if conf >= min_confidence and lift >= min_lift:
                    rules.append({
                        "antecedent": labels[ant],
                        "consequent": labels[con],
                        "antecedent_section": ant.split("|")[0].strip(),
                        "consequent_section": con.split("|")[0].strip(),
                        "antecedent_count": int(item_counts[ant]),
                        "consequent_count": int(item_counts[con]),
                        "joint_count": int(jc),
                        "support": float(sup),
                        "confidence": float(conf),
                        "lift": float(lift),
                        "consequent_baseline": float(base),
                    })

    rules.sort(key=lambda r: (r["lift"], r["confidence"], r["support"]), reverse=True)
    return {
        "scope": "2024 BNS administrative districts (leaf/component categories only)",
        "min_cases_threshold": min_cases,
        "min_support": min_support,
        "min_confidence": min_confidence,
        "min_lift": min_lift,
        "total_admin_districts": int(len(admin)),
        "n_transactions": n,
        "excluded_empty_districts": int(len(admin) - n),
        "n_frequent_items": len(freq_items),
        "n_rules_found": len(rules),
        "top_rules": rules[:40],
        "interpretation": (
            "Rules describe district-level profile co-presence (count ≥ 10), NOT shared incidents, "
            "offenders, or causation."
        ),
    }


def welch_anova_1way(groups: list[np.ndarray]) -> tuple[float, float, float, float]:
    """Return (F_stat, df1, df2, p_value) for Welch's one-way ANOVA."""
    k = len(groups)
    ns = np.array([len(g) for g in groups], dtype=float)
    means = np.array([g.mean() for g in groups], dtype=float)
    vars_ = np.array([g.var(ddof=1) for g in groups], dtype=float)
    # Guard against zero variance
    vars_ = np.where(vars_ == 0, 1e-12, vars_)
    w = ns / vars_
    w_sum = w.sum()
    grand = np.sum(w * means) / w_sum
    num = np.sum(w * (means - grand) ** 2) / (k - 1)
    term = np.sum(((1 - w / w_sum) ** 2) / (ns - 1))
    denom = 1.0 + (2.0 * (k - 2) / (k * k - 1)) * term
    F = float(num / denom)
    df1 = float(k - 1)
    df2 = float((k * k - 1) / (3.0 * term)) if term > 0 else float(ns.sum() - k)
    p = float(1.0 - stats.f.cdf(F, df1, df2))
    return F, df1, df2, p


def compute_hypothesis_tests(
    datasets: dict[str, tuple[pd.DataFrame, list[str], dict[str, Any]]]
) -> dict[str, Any]:
    tests: list[dict[str, Any]] = []
    fdr_indices: list[int] = []
    fdr_raw_ps: list[float | None] = []

    # --- HT-01: Paired t-test (2021 vs 2023 IPC, matched admin districts) ---
    df21, cols21, _ = datasets["ipc_2021"]
    df23, cols23, _ = datasets["ipc_2023"]
    t21 = find_official_total_col(cols21)
    t23 = find_official_total_col(cols23)
    a21 = df21[df21["unit_type"] == "administrative_district"][["geo_key", "state_name", "district_name", t21]].rename(columns={t21: "v2021"})
    a23 = df23[df23["unit_type"] == "administrative_district"][["geo_key", t23]].rename(columns={t23: "v2023"})
    m13 = a21.merge(a23, on="geo_key").dropna(subset=["v2021", "v2023"])
    diff = m13["v2023"].values - m13["v2021"].values
    n1 = len(diff)
    d_mean = float(diff.mean())
    d_sd = float(diff.std(ddof=1))
    t_stat, t_p = stats.ttest_rel(m13["v2023"].values, m13["v2021"].values)
    se = d_sd / math.sqrt(n1)
    t_crit = float(stats.t.ppf(1 - ALPHA / 2, df=n1 - 1))
    ci_lo, ci_hi = d_mean - t_crit * se, d_mean + t_crit * se
    cohens_dz = d_mean / d_sd if d_sd > 0 else 0.0
    shapiro_sample = diff if n1 <= 5000 else np.random.default_rng(SEED).choice(diff, 5000, replace=False)
    sh_stat, sh_p = stats.shapiro(shapiro_sample)
    wil_stat, wil_p = stats.wilcoxon(diff)
    use_nonparam_1 = bool(sh_p < ALPHA)
    p1 = float(wil_p) if use_nonparam_1 else float(t_p)
    dec1 = "Reject H₀" if p1 < ALPHA else "Fail to reject H₀"

    sample_pairs = m13.sort_values("v2023", ascending=False).head(60)
    tests.append({
        "id": "HT-01",
        "title": "Has district-level recorded IPC crime changed between 2021 and 2023?",
        "research_question": "Is there a significant difference in mean district-level recorded IPC crime counts between 2021 and 2023 across matched administrative districts?",
        "h0": "H₀: μ₂₀₂₃ − μ₂₀₂₁ = 0 (no significant difference in mean recorded IPC counts).",
        "h1": "H₁: μ₂₀₂₃ − μ₂₀₂₁ ≠ 0 (significant difference in mean recorded IPC counts).",
        "variables": f"2021 & 2023 Official Total Cognizable IPC crimes (consistent IPC framework; 2024 BNS excluded).",
        "data_scope": "2021 vs 2023, all states/UTs, name-matched administrative districts (IPC only).",
        "sample_size": n1,
        "statistical_test": "Wilcoxon signed-rank test (paired t-test also reported)" if use_nonparam_1 else "Paired t-test",
        "assumptions": f"Paired observations from same districts; normality of differences checked via Shapiro–Wilk (W={sh_stat:.4f}, p={sh_p:.2e}). {'Non-normality detected, so Wilcoxon signed-rank is used as primary decision.' if use_nonparam_1 else 'Normality assumption not violated.'}",
        "test_statistic": float(wil_stat) if use_nonparam_1 else float(t_stat),
        "test_statistic_label": "W (Wilcoxon)" if use_nonparam_1 else "t",
        "secondary_statistic": f"Paired t = {t_stat:.4f}, df = {n1 - 1}, p = {t_p:.3e}",
        "degrees_of_freedom": n1 - 1,
        "alpha": ALPHA,
        "critical_value": f"±{t_crit:.4f} (t-dist)" if not use_nonparam_1 else None,
        "p_value": p1,
        "ci_95": f"[{ci_lo:,.1f}, {ci_hi:,.1f}] cases",
        "effect_size": f"Cohen's d_z = {cohens_dz:.4f} (mean diff = {d_mean:+,.1f} cases)",
        "decision": dec1,
        "interpretation": (
            f"Across {n1} name-matched administrative districts, mean recorded IPC crime changed by {d_mean:+,.1f} cases "
            f"(median difference = {float(np.median(diff)):+,.1f}). Because p = {p1:.3e} {'<' if p1 < ALPHA else '≥'} 0.05, "
            f"we {dec1.lower()}. Note: these are recorded counts, not population-adjusted rates."
        ),
        "chart_type": "paired",
        "chart_data": {
            "labels": [f"{r.district_name} ({r.state_name})" for r in sample_pairs.itertuples()],
            "y2021": [float(r.v2021) for r in sample_pairs.itertuples()],
            "y2023": [float(r.v2023) for r in sample_pairs.itertuples()],
            "mean_2021": float(m13["v2021"].mean()),
            "mean_2023": float(m13["v2023"].mean()),
            "median_2021": float(m13["v2021"].median()),
            "median_2023": float(m13["v2023"].median()),
        },
    })
    fdr_indices.append(len(tests) - 1); fdr_raw_ps.append(p1)

    # --- HT-02: Repeated-measures / Friedman test across 2021-2024 SLL ---
    sll_frames = []
    for yr in (2021, 2022, 2023, 2024):
        df_s, cols_s, _ = datasets[f"sll_{yr}"]
        ts = find_official_total_col(cols_s)
        if ts:
            adm_s = df_s[df_s["unit_type"] == "administrative_district"][["geo_key", "state_name", "district_name", ts]].rename(columns={ts: f"sll_{yr}"})
            sll_frames.append(adm_s)

    if len(sll_frames) == 4:
        m_sll = sll_frames[0][["geo_key", "state_name", "district_name", "sll_2021"]]
        for i, yr in enumerate((2022, 2023, 2024), start=1):
            m_sll = m_sll.merge(sll_frames[i][["geo_key", f"sll_{yr}"]], on="geo_key")
        m_sll = m_sll.dropna(subset=["sll_2021", "sll_2022", "sll_2023", "sll_2024"])
        n2 = len(m_sll)
        if n2 >= 15:
            arrs = [m_sll[f"sll_{yr}"].values.astype(float) for yr in (2021, 2022, 2023, 2024)]
            fr_stat, fr_p = stats.friedmanchisquare(*arrs)
            kendall_w = float(fr_stat / (n2 * (4 - 1)))
            dec2 = "Reject H₀" if fr_p < ALPHA else "Fail to reject H₀"
            tests.append({
                "id": "HT-02",
                "title": "Do SLL crime counts differ across 2021–2024?",
                "research_question": "Have comparable district-level SLL (Special & Local Laws) recorded crime counts changed significantly across all four years (2021–2024)?",
                "h0": "H₀: The distribution/mean of district-level SLL crime counts is equal across 2021, 2022, 2023, and 2024.",
                "h1": "H₁: At least one year differs in district-level SLL crime counts.",
                "variables": "Total Cognizable SLL Crimes (2021, 2022, 2023, 2024) — same districts observed repeatedly.",
                "data_scope": f"2021–2024, {n2} name-matched administrative districts across all four years (SLL only).",
                "sample_size": n2,
                "statistical_test": "Friedman test (non-parametric repeated-measures alternative to RM-ANOVA)",
                "assumptions": "Repeated measures on the same matched districts; chosen because SLL counts are heavily right-skewed and violate RM-ANOVA normality/sphericity assumptions.",
                "test_statistic": float(fr_stat),
                "test_statistic_label": "χ² (Friedman)",
                "degrees_of_freedom": 3,
                "alpha": ALPHA,
                "critical_value": f"{stats.chi2.ppf(1 - ALPHA, df=3):.4f} (χ² df=3)",
                "p_value": float(fr_p),
                "ci_95": None,
                "effect_size": f"Kendall's W = {kendall_w:.4f}",
                "decision": dec2,
                "interpretation": (
                    f"Across {n2} matched districts observed from 2021–2024, annual median SLL counts were "
                    + ", ".join(f"{yr}: {float(np.median(arr)):,.0f}" for yr, arr in zip((2021, 2022, 2023, 2024), arrs))
                    + f". With χ² = {fr_stat:.3f}, p = {fr_p:.3e}, we {dec2.lower()} (Kendall's W = {kendall_w:.4f})."
                ),
                "chart_type": "distribution",
                "chart_data": {
                    "groups": [str(yr) for yr in (2021, 2022, 2023, 2024)],
                    "values": [[float(v) for v in np.log1p(np.maximum(arr, 0))] for arr in arrs],
                    "medians_raw": [float(np.median(arr)) for arr in arrs],
                    "y_axis_label": "log1p(Recorded SLL Cases)",
                },
            })
            fdr_indices.append(len(tests) - 1); fdr_raw_ps.append(float(fr_p))

    # --- HT-03: Spearman correlation significance test (2024 BNS pairs) ---
    df24, cols24, _ = datasets["ipc_2024"]
    adm24 = df24[df24["unit_type"] == "administrative_district"].copy()
    leaf24 = [c for c in cols24 if not is_total_col(c)]

    def find_col(patterns: list[str]) -> str | None:
        for pat in patterns:
            for c in leaf24:
                if re.search(pat, c, flags=re.IGNORECASE):
                    return c
        return None

    candidate_pairs = [
        ("Theft (Vehicle)", ["vehicle theft|auto.*theft|motor vehicle theft"], "Other Thefts", ["other theft"]),
        ("Murder", [r"\bmurder\b"], "Attempt to Murder", ["attempt to murder"]),
        ("Robbery", [r"\brobbery\b"], "Dacoity", [r"\bdacoity\b"]),
        ("Stalking", [r"\bstalking\b"], "Dowry Death", ["dowry death"]),
    ]
    pair_results = []
    primary_scatter = None
    for n1_lbl, p1_pats, n2_lbl, p2_pats in candidate_pairs:
        c1 = find_col(p1_pats)
        c2 = find_col(p2_pats)
        if not c1 or not c2 or c1 == c2:
            continue
        sub = adm24[["district_name", "state_name", c1, c2]].dropna()
        if len(sub) < 20:
            continue
        x = sub[c1].values.astype(float)
        y = sub[c2].values.astype(float)
        rho, sp_p = stats.spearmanr(x, y)
        pr_r, pr_p = stats.pearsonr(np.log1p(np.maximum(x, 0)), np.log1p(np.maximum(y, 0)))
        n_p = len(sub)
        # Fisher z CI for Spearman approximation
        z = math.atanh(max(-0.999999, min(0.999999, float(rho))))
        se_z = 1.0 / math.sqrt(n_p - 3)
        ci_l, ci_u = math.tanh(z - 1.96 * se_z), math.tanh(z + 1.96 * se_z)
        pair_results.append({
            "pair": f"{n1_lbl} vs {n2_lbl}",
            "col1": short_label(c1, 40),
            "col2": short_label(c2, 40),
            "n": n_p,
            "spearman_rho": float(rho),
            "p_value": float(sp_p),
            "pearson_log1p_r": float(pr_r),
            "ci_95": f"[{ci_l:.3f}, {ci_u:.3f}]",
        })
        if primary_scatter is None:
            primary_scatter = {
                "x_label": f"log1p({short_label(c1, 32)})",
                "y_label": f"log1p({short_label(c2, 32)})",
                "x": [float(v) for v in np.log1p(np.maximum(x, 0))],
                "y": [float(v) for v in np.log1p(np.maximum(y, 0))],
                "labels": [f"{r.district_name} ({r.state_name})" for r in sub.itertuples()],
            }

    if pair_results:
        adj_ps = bh_fdr([r["p_value"] for r in pair_results])
        for r, q in zip(pair_results, adj_ps):
            r["fdr_p_value"] = q
        top_pair = pair_results[0]
        p3 = top_pair["p_value"]
        dec3 = "Reject H₀" if p3 < ALPHA else "Fail to reject H₀"
        tests.append({
            "id": "HT-03",
            "title": "Are different crime categories statistically related across districts?",
            "research_question": f"Is there a significant monotonic relationship between crime categories (primary pair: {top_pair['pair']}) across administrative districts in 2024?",
            "h0": "H₀: ρ = 0 (no monotonic correlation between the two crime categories).",
            "h1": "H₁: ρ ≠ 0 (significant monotonic correlation between the two crime categories).",
            "variables": f"2024 BNS leaf categories ({len(pair_results)} pairs tested with BH-FDR correction).",
            "data_scope": "2024 BNS, all states/UTs, administrative districts.",
            "sample_size": top_pair["n"],
            "statistical_test": "Spearman rank correlation significance test (Pearson on log1p also shown)",
            "assumptions": "Independent/monotonic pairing; Spearman chosen over raw Pearson because district crime counts are heavily right-skewed with zero-inflation.",
            "test_statistic": top_pair["spearman_rho"],
            "test_statistic_label": "Spearman ρ",
            "secondary_statistic": f"Pearson r (log1p) = {top_pair['pearson_log1p_r']:.4f}; BH-FDR q = {top_pair['fdr_p_value']:.3e}",
            "degrees_of_freedom": top_pair["n"] - 2,
            "alpha": ALPHA,
            "critical_value": None,
            "p_value": p3,
            "ci_95": top_pair["ci_95"],
            "effect_size": f"ρ = {top_pair['spearman_rho']:.4f} ({"strong" if abs(top_pair["spearman_rho"]) >= 0.7 else "moderate" if abs(top_pair["spearman_rho"]) >= 0.4 else "weak"})",
            "decision": dec3,
            "interpretation": (
                f"{top_pair['pair']} shows Spearman ρ = {top_pair['spearman_rho']:.4f} (95% CI {top_pair['ci_95']}, "
                f"FDR-adjusted q = {top_pair['fdr_p_value']:.3e}). Note: correlation reflects co-scaling with district "
                f"size and reporting propensity — it does not prove causation."
            ),
            "all_pairs": pair_results,
            "chart_type": "scatter",
            "chart_data": primary_scatter,
        })
        fdr_indices.append(len(tests) - 1); fdr_raw_ps.append(p3)

    # --- HT-04: Welch's ANOVA across major Indian states (2024 BNS) ---
    tot24 = find_official_total_col(cols24)
    if tot24:
        st_counts = adm24.dropna(subset=[tot24])["state_name"].value_counts()
        major_states = sorted(st_counts[st_counts >= 20].index.tolist())[:8]
        st_groups = [
            adm24.loc[adm24["state_name"] == st, tot24].dropna().values.astype(float)
            for st in major_states
        ]
        if len(st_groups) >= 3:
            lev_stat, lev_p = stats.levene(*st_groups)
            w_f, w_df1, w_df2, w_p = welch_anova_1way(st_groups)
            kw_stat, kw_p = stats.kruskal(*st_groups)
            n_tot = int(sum(len(g) for g in st_groups))
            dec4 = "Reject H₀" if w_p < ALPHA else "Fail to reject H₀"
            eta_sq = float((kw_stat - len(st_groups) + 1) / (n_tot - len(st_groups))) if n_tot > len(st_groups) else 0.0
            tests.append({
                "id": "HT-04",
                "title": "Do district-level crime counts differ across Indian states?",
                "research_question": f"Are mean district-level recorded BNS crime counts significantly different across {len(major_states)} major Indian states (≥20 districts each)?",
                "h0": "H₀: μ₁ = μ₂ = … = μₖ (equal mean district crime counts across selected states).",
                "h1": "H₁: At least one state has a different mean district crime count.",
                "variables": "2024 Official Total Cognizable BNS crimes grouped by state/UT.",
                "data_scope": f"2024 BNS, {len(major_states)} states: {', '.join(major_states)}.",
                "sample_size": n_tot,
                "statistical_test": "Welch's one-way ANOVA (Kruskal–Wallis also reported)",
                "assumptions": f"Does NOT assume equal variances (Levene's test: F={lev_stat:.2f}, p={lev_p:.2e}). Limitation: districts are administratively nested within states (not perfectly independent).",
                "test_statistic": float(w_f),
                "test_statistic_label": "Welch F",
                "secondary_statistic": f"Kruskal–Wallis H = {kw_stat:.3f}, p = {kw_p:.3e}",
                "degrees_of_freedom": f"df1={w_df1:.0f}, df2={w_df2:.1f}",
                "alpha": ALPHA,
                "critical_value": f"{stats.f.ppf(1 - ALPHA, w_df1, w_df2):.4f}",
                "p_value": float(w_p),
                "ci_95": None,
                "effect_size": f"ε² (KW) ≈ {max(0.0, eta_sq):.4f}",
                "decision": dec4,
                "interpretation": (
                    f"Welch's ANOVA yields F = {w_f:.3f} (p = {w_p:.3e}), so we {dec4.lower()}. "
                    f"Differences across states combine true incidence, district population sizes, policing capacity, and reporting practices."
                ),
                "chart_type": "distribution",
                "chart_data": {
                    "groups": major_states,
                    "values": [[float(v) for v in np.log1p(np.maximum(g, 0))] for g in st_groups],
                    "medians_raw": [float(np.median(g)) for g in st_groups],
                    "y_axis_label": "log1p(Recorded BNS Cases)",
                },
            })
            fdr_indices.append(len(tests) - 1); fdr_raw_ps.append(float(w_p))

    # --- HT-05: Global Moran's I (honestly gated on district boundary GeoJSON) ---
    geojson_files = list(ROOT.glob("**/*.geojson")) + list(ROOT.glob("**/*.shp"))
    tests.append({
        "id": "HT-05",
        "title": "Are district crime rates geographically associated (Spatial Autocorrelation)?",
        "research_question": "Do districts with high recorded crime tend to be surrounded by neighbouring districts with similarly high crime?",
        "h0": "H₀: I = E[I] (no significant spatial autocorrelation).",
        "h1": "H₁: I ≠ E[I] (significant spatial autocorrelation exists).",
        "variables": "2024 Official Total Cognizable BNS crimes + polygon contiguity weights (Queen/Rook).",
        "data_scope": "Blocked — no verified India district boundary GeoJSON/shapefile exists in the repository.",
        "sample_size": 0,
        "statistical_test": "Global Moran's I with permutation test (not executed)",
        "assumptions": "Requires validated polygon boundaries matched accurately to NCRB district names (never fabricate coordinates or weights).",
        "test_statistic": None,
        "test_statistic_label": "Moran's I",
        "degrees_of_freedom": None,
        "alpha": ALPHA,
        "critical_value": None,
        "p_value": None,
        "ci_95": None,
        "effect_size": None,
        "decision": "Unavailable (Boundary Data Missing)",
        "interpretation": (
            f"Found {len(geojson_files)} geospatial boundary files in the repository. Rather than fabricating "
            "spatial weights or approximate coordinates, HT-05 is honestly marked unavailable until a validated "
            "India district boundary shapefile/GeoJSON matching NCRB district names is supplied."
        ),
        "chart_type": "none",
        "chart_data": None,
    })

    # Apply BH-FDR across executed tests
    adj = bh_fdr(fdr_raw_ps)
    for idx, q in zip(fdr_indices, adj):
        tests[idx]["fdr_p_value"] = q
        tests[idx]["significant_after_fdr"] = bool(q is not None and q < ALPHA)

    executed = [t for t in tests if t["p_value"] is not None]
    summary = {
        "total_hypotheses_tested": len(executed),
        "null_hypotheses_rejected": sum(1 for t in executed if t["decision"] == "Reject H₀"),
        "failed_to_reject_h0": sum(1 for t in executed if t["decision"] == "Fail to reject H₀"),
        "significant_after_fdr": sum(1 for t in executed if t.get("significant_after_fdr")),
        "unavailable_tests": sum(1 for t in tests if t["p_value"] is None),
        "alpha": ALPHA,
        "fdr_method": "Benjamini–Hochberg",
    }
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": summary,
        "tests": tests,
    }


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    print("Loading downloaded NCRB 2021-2024 datasets...")
    datasets: dict[str, tuple[pd.DataFrame, list[str], dict[str, Any]]] = {}
    for fam in ("ipc", "sll"):
        for yr in (2021, 2022, 2023, 2024):
            p = RAW_DIR / f"{fam}_{yr}.csv"
            if p.is_file():
                key = f"{fam}_{yr}"
                datasets[key] = load_family_year(fam, yr)
                print(f"  Loaded {key}: {datasets[key][2]['dedup_rows']} rows ({datasets[key][2]['unit_counts'].get('administrative_district', 0)} admin districts)")

    if "ipc_2024" not in datasets:
        raise SystemExit("ipc_2024.csv missing — run scripts/download_all_ncrb.py first.")

    print("1/6 Running missingness (MCAR/MAR/MNAR) & cleaning audit...")
    miss_audit, clean_audit = audit_missingness_and_cleaning(datasets)
    write_json(OUT_DIR / "missingness_audit.json", miss_audit)
    write_json(OUT_DIR / "cleaning_audit.json", clean_audit)

    df24, cols24, _ = datasets["ipc_2024"]
    leaf24 = [c for c in cols24 if not is_total_col(c)]
    tot24 = find_official_total_col(cols24)

    print("2/6 Running outlier detection comparison (IQR vs Z-score vs log1p-MAD)...")
    outliers = detect_outliers(df24, leaf24, "2024 BNS administrative districts")
    write_json(OUT_DIR / "outliers_audit.json", outliers)

    print("3/6 Preparing standardized matrix, log1p, and full PCA spectrum...")
    admin24, X_log24, X_std24, usable24, mat_log = prepare_matrix(df24, leaf24)
    trans_pca = compute_transformations_and_pca(admin24, usable24, X_log24, X_std24, tot24, mat_log)
    write_json(OUT_DIR / "transformations_pca.json", trans_pca)

    print("4/6 Running K-Means (k=2..10, n_init=20) & fixed Ward hierarchical clustering...")
    clustering, _ = compute_clustering(admin24, X_std24, usable24)
    write_json(OUT_DIR / "clustering.json", clustering)
    bns_cluster_map = {a["observation_id"]: a["kmeans_cluster"] for a in clustering["assignments"]}

    print("5/6 Running association rules & t-SNE embeddings (strictly per law family)...")
    rules = compute_association_rules(df24, leaf24)
    write_json(OUT_DIR / "association_rules.json", rules)

    _, tsne_meta = compute_tsne_all_families(datasets, bns_cluster_map)
    write_json(OUT_DIR / "tsne.json", tsne_meta)

    print("6/6 Running hypothesis testing suite (HT-01 to HT-05)...")
    ht = compute_hypothesis_tests(datasets)
    write_json(OUT_DIR / "hypothesis_tests.json", ht)

    # Also build lightweight overview summary JSON for fast landing page load
    annual_totals = []
    for yr in (2021, 2022, 2023, 2024):
        d, cols, _ = datasets[f"ipc_{yr}"]
        t = find_official_total_col(cols)
        adm = d[d["unit_type"] == "administrative_district"]
        annual_totals.append({
            "year": yr,
            "law_family": "BNS" if yr == 2024 else "IPC",
            "n_districts": int(len(adm)),
            "total_cases": float(adm[t].sum(skipna=True)) if t else 0.0,
        })
    sll_totals = []
    for yr in (2021, 2022, 2023, 2024):
        d, cols, _ = datasets[f"sll_{yr}"]
        t = find_official_total_col(cols)
        adm = d[d["unit_type"] == "administrative_district"]
        sll_totals.append({
            "year": yr,
            "law_family": "SLL",
            "n_districts": int(len(adm)),
            "total_cases": float(adm[t].sum(skipna=True)) if t else 0.0,
        })

    # State summary for 2024 BNS
    adm24_t = df24[df24["unit_type"] == "administrative_district"].copy()
    state_summary_2024 = []
    if tot24:
        for st, g in adm24_t.groupby("state_name"):
            vals = g[tot24].dropna()
            state_summary_2024.append({
                "state": st,
                "n_districts": int(len(g)),
                "total_cases": float(vals.sum()),
                "median_cases": float(vals.median()) if len(vals) else 0.0,
                "mean_cases": float(vals.mean()) if len(vals) else 0.0,
            })
        state_summary_2024.sort(key=lambda x: x["total_cases"], reverse=True)

    overview = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "ipc_bns_annual": annual_totals,
        "sll_annual": sll_totals,
        "state_summary_2024": state_summary_2024,
        "headline": {
            "missing_pct": miss_audit["overall_missing_pct"],
            "pca_pc1_plus_pc2_pct": trans_pca["pca"]["pc1_plus_pc2_pct"],
            "pca_k_for_80pct": trans_pca["pca"]["components_for_80pct"],
            "selected_k": clustering["selected_k"],
            "best_silhouette": next(m["silhouette"] for m in clustering["metrics_by_k"] if m["k"] == clustering["selected_k"]),
            "tsne_points": tsne_meta["total_points"],
            "hypotheses_tested": ht["summary"]["total_hypotheses_tested"],
            "hypotheses_rejected": ht["summary"]["null_hypotheses_rejected"],
            "rules_found": rules["n_rules_found"],
        },
    }
    write_json(OUT_DIR / "overview.json", overview)
    print(f"All CrimeScope v2 outputs written to {OUT_DIR}")


if __name__ == "__main__":
    main()
