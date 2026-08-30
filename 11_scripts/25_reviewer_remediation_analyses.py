#!/usr/bin/env python3
"""Final reviewer-facing checks: Tsuru benchmark, assay contrast, and P-value QA.

This script does not re-use unpublished results.  The Tsuru et al. DMenv values
are fetched from the authors' public, commit-pinned GitHub repository at run
time and are not redistributed in this package.
"""
from __future__ import annotations

import tempfile
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "10_tables"
SEED = 2026
TSURU_COMMIT = "6ee742d034b426ba9a5f31548a218f5be9c4056f"
TSURU_URL = (
    "https://raw.githubusercontent.com/tsuruubi/Variability_E_coli/"
    f"{TSURU_COMMIT}/Output/DM_values.csv"
)


def p_floor(value: float) -> float:
    """Use a conservative display bound instead of a misleading numerical zero."""
    return 1e-300 if np.isfinite(value) and value == 0 else value


def fisher_ci(rho: float, n: int) -> tuple[float, float]:
    z = np.arctanh(np.clip(rho, -0.999999, 0.999999))
    se = 1 / np.sqrt(n - 3)
    return tuple(np.tanh([z - 1.96 * se, z + 1.96 * se]))


def tsuru_direct_benchmark() -> pd.DataFrame:
    cache = Path(tempfile.gettempdir()) / f"tsuru_DM_values_{TSURU_COMMIT}.csv"
    if not cache.exists():
        urllib.request.urlretrieve(TSURU_URL, cache)
    tsuru = pd.read_csv(cache, usecols=["Bnb", "DMenv"])
    features = pd.read_csv(ROOT / "06_metrics" / "integrated_gene_features.tsv", sep="\t")
    required = ["b_number", "label_main", "adjusted_mad", "adjusted_ocer"]
    missing = sorted(set(required) - set(features.columns))
    if missing:
        raise ValueError(f"Integrated features missing columns: {missing}")
    d = features[required].merge(tsuru, left_on="b_number", right_on="Bnb", how="inner").dropna()
    d = d.loc[d.label_main.isin(["core_essential", "high_conf_nonessential"])].copy()
    rows: list[dict] = []
    for metric in ["adjusted_mad", "adjusted_ocer"]:
        x = d[metric].to_numpy(float)
        y = d["DMenv"].to_numpy(float)
        rho, p = stats.spearmanr(x, y)
        e = d.loc[d.label_main.eq("core_essential"), "DMenv"].to_numpy(float)
        ne = d.loc[d.label_main.eq("high_conf_nonessential"), "DMenv"].to_numpy(float)
        u, group_p = stats.mannwhitneyu(e, ne, alternative="two-sided")
        rows.append({
            "analysis": "metric_rank_concordance", "metric": metric,
            "n_genes": len(d), "estimate": rho, "ci_low": np.nan, "ci_high": np.nan,
            "p_value": p_floor(float(p)), "source": "Tsuru2024 DMenv; public commit-pinned table",
        })
    e = d.loc[d.label_main.eq("core_essential"), "DMenv"].to_numpy(float)
    ne = d.loc[d.label_main.eq("high_conf_nonessential"), "DMenv"].to_numpy(float)
    _, group_p = stats.mannwhitneyu(e, ne, alternative="two-sided")
    rows.append({
        "analysis": "published_DMenvironment_group_effect", "metric": "DMenv",
        "n_genes": len(e) + len(ne), "estimate": float(np.median(e) - np.median(ne)),
        "ci_low": np.nan, "ci_high": np.nan, "p_value": p_floor(float(group_p)),
        "source": "Tsuru2024 DMenv re-evaluated using this study's conservative labels",
    })
    out = pd.DataFrame(rows)
    out.to_csv(TABLES / "tsuru2024_direct_benchmark.tsv", sep="\t", index=False)
    return out


def assay_specific_contrast() -> pd.DataFrame:
    corr = pd.read_csv(TABLES / "crispri_constraint_correlations.tsv", sep="\t")
    rows: list[dict] = []
    for metric in ["adjusted_mad", "adjusted_ocer"]:
        h = corr.loc[(corr.dataset.eq("Hawkins2020")) & (corr.outcome.eq("hawkins_strong_loss")) & (corr.predictor.eq(metric))].iloc[0]
        s = corr.loc[(corr.dataset.eq("Silvis2021")) & (corr.outcome.eq("silvis_induced_loss")) & (corr.predictor.eq(metric))].iloc[0]
        for r in [h, s]:
            lo, hi = fisher_ci(float(r.spearman_rho), int(r.n))
            rows.append({"record": "study_effect", "metric": metric, "dataset": r.dataset,
                         "n_genes": int(r.n), "spearman_rho": float(r.spearman_rho),
                         "ci_low": lo, "ci_high": hi, "p_value": p_floor(float(r.p_value)),
                         "contrast_rho": np.nan, "contrast_fisher_z": np.nan,
                         "contrast_ci_low_z": np.nan, "contrast_ci_high_z": np.nan,
                         "contrast_p_value": np.nan})
        z_s, z_h = np.arctanh(float(s.spearman_rho)), np.arctanh(float(h.spearman_rho))
        se = np.sqrt(1 / (int(s.n) - 3) + 1 / (int(h.n) - 3))
        z_delta = z_s - z_h
        rows.append({"record": "between_assay_contrast", "metric": metric, "dataset": "Silvis minus Hawkins",
                     "n_genes": int(s.n + h.n), "spearman_rho": np.nan, "ci_low": np.nan, "ci_high": np.nan,
                     "p_value": np.nan, "contrast_rho": float(s.spearman_rho - h.spearman_rho),
                     "contrast_fisher_z": z_delta, "contrast_ci_low_z": z_delta - 1.96 * se,
                     "contrast_ci_high_z": z_delta + 1.96 * se,
                     "contrast_p_value": p_floor(float(2 * stats.norm.sf(abs(z_delta / se))) )})
    out = pd.DataFrame(rows)
    out.to_csv(TABLES / "crispri_assay_specific_contrasts.tsv", sep="\t", index=False)
    return out


def remove_numerical_p_zeros() -> pd.DataFrame:
    notes: list[dict] = []
    for path in sorted(TABLES.glob("*.tsv")):
        d = pd.read_csv(path, sep="\t")
        changed = False
        for col in d.columns:
            low = col.casefold()
            if not ("p_value" in low or low.startswith("p_") or "fdr" in low):
                continue
            numeric = pd.to_numeric(d[col], errors="coerce")
            mask = numeric.eq(0)
            if mask.any():
                d.loc[mask, col] = 1e-300
                notes.append({"table": path.name, "column": col, "rows_replaced": int(mask.sum()),
                              "display_interpretation": "P < 1e-300 (floating-point underflow; not P = 0)"})
                changed = True
        if changed:
            d.to_csv(path, sep="\t", index=False)
    out = pd.DataFrame(notes, columns=["table", "column", "rows_replaced", "display_interpretation"])
    out.to_csv(TABLES / "p_value_numerical_underflow_notes.tsv", sep="\t", index=False)
    return out


def main() -> None:
    tsuru = tsuru_direct_benchmark()
    assay = assay_specific_contrast()
    p_notes = remove_numerical_p_zeros()
    print(f"Tsuru benchmark rows: {len(tsuru)}")
    print(f"Assay contrast rows: {len(assay)}")
    print(f"P-value underflow replacements: {int(p_notes.rows_replaced.sum()) if len(p_notes) else 0}")


if __name__ == "__main__":
    main()
