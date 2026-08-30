from __future__ import annotations

import json
import re
import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    matthews_corrcoef,
    mean_squared_error,
    roc_auc_score,
)
from sklearn.model_selection import GroupShuffleSplit, StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler, SplineTransformer

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "01_raw_data"
PROC = ROOT / "05_processed"
METRICS = ROOT / "06_metrics"
MODELS = ROOT / "07_models"
VALID = ROOT / "08_validation"
FIG = ROOT / "09_figures"
TABLE = ROOT / "10_tables"
LOG = ROOT / "12_logs"
for p in [PROC, METRICS, MODELS, VALID, FIG, TABLE, LOG]:
    p.mkdir(parents=True, exist_ok=True)

SEED = 20260823
RNG = np.random.default_rng(SEED)
sns.set_theme(style="whitegrid", context="paper")
E_COLOR, N_COLOR = "#D55E00", "#0072B2"


def bh(pvalues: pd.Series | np.ndarray) -> np.ndarray:
    p = np.asarray(pvalues, dtype=float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    vals = p[ok]
    order = np.argsort(vals)
    ranked = vals[order]
    q = ranked * len(ranked) / np.arange(1, len(ranked) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    q = np.minimum(q, 1.0)
    inv = np.empty_like(order)
    inv[order] = np.arange(len(order))
    out[np.where(ok)[0]] = q[inv]
    return out


def cliffs_delta(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    x, y = x[np.isfinite(x)], y[np.isfinite(y)]
    ranks = stats.rankdata(np.r_[x, y])
    u = ranks[: len(x)].sum() - len(x) * (len(x) + 1) / 2
    return 2 * u / (len(x) * len(y)) - 1


def residualize(x: pd.Series, y: pd.Series) -> pd.Series:
    ok = x.notna() & y.notna()
    out = pd.Series(np.nan, index=x.index)
    pipe = Pipeline([
        ("spline", SplineTransformer(n_knots=7, degree=3, include_bias=False)),
        ("scale", StandardScaler()),
        ("ridge", Ridge(alpha=1.0)),
    ])
    pipe.fit(x.loc[ok].to_numpy().reshape(-1, 1), np.log1p(y.loc[ok]))
    out.loc[ok] = np.log1p(y.loc[ok]) - pipe.predict(x.loc[ok].to_numpy().reshape(-1, 1))
    return out


def group_compare(d, metric, label_col="label_main", e="core_essential", n="high_conf_nonessential"):
    x = d.loc[d[label_col] == e, metric].dropna().to_numpy(float)
    y = d.loc[d[label_col] == n, metric].dropna().to_numpy(float)
    if min(len(x), len(y)) < 3:
        return None
    u, p = stats.mannwhitneyu(x, y, alternative="two-sided")
    return {
        "metric": metric,
        "n_essential": len(x), "n_nonessential": len(y),
        "median_essential": np.median(x), "median_nonessential": np.median(y),
        "median_difference_E_minus_NE": np.median(x) - np.median(y),
        "cliffs_delta": cliffs_delta(x, y), "p_value": p,
    }


def load_base():
    m = pd.read_csv(METRICS / "primary_expression_metrics_with_alternatives.tsv", sep="\t")
    mapping = pd.read_csv(ROOT / "03_mapping/gene_mapping.tsv", sep="\t")
    extra = [c for c in ["essential_TL", "nonessential_TL", "unclear_TL", "essential_LB", "nonessential_LB", "unclear_LB"] if c in mapping]
    m = m.merge(mapping[["b_number"] + extra], on="b_number", how="left", validate="one_to_one")
    expr = pd.read_csv(PROC / "precise_mg1655_condition_median.tsv.gz", sep="\t", index_col=0)
    return m, mapping, expr


def parse_paxdb():
    p = RAW / "protein_abundance/PaxDB_6.1_511145_integrated.txt"
    d = pd.read_csv(p, sep="\t", comment="#", names=["gene_name_pax", "string_id", "protein_abundance_ppm"])
    d["b_number"] = d["string_id"].str.extract(r"(b\d{4})", expand=False)
    d["protein_abundance_ppm"] = pd.to_numeric(d["protein_abundance_ppm"], errors="coerce")
    d["log10_protein_abundance_ppm"] = np.log10(d["protein_abundance_ppm"].clip(lower=1e-6))
    return d.dropna(subset=["b_number"]).drop_duplicates("b_number")


def parse_imodulon(base):
    p = RAW / "mechanism"
    M = pd.read_csv(p / "M.csv", index_col=0)
    A = pd.read_csv(p / "A.csv", index_col=0)
    # Each iModulon's gene weights are standardized within that component.  A
    # |z|>=3 rule is deliberately conservative and is reported as a heuristic,
    # not as the database's official membership threshold.
    Z = M.apply(lambda s: (s - s.mean()) / s.std(ddof=0), axis=0)
    strong = Z.abs().ge(3)
    activity_mad = A.sub(A.median(axis=1), axis=0).abs().median(axis=1)
    activity_range = A.quantile(.95, axis=1) - A.quantile(.05, axis=1)
    feats = pd.DataFrame(index=M.index)
    feats.index.name = "b_number"
    feats["imodulon_strong_memberships"] = strong.sum(axis=1)
    feats["imodulon_max_abs_z"] = Z.abs().max(axis=1)
    feats["dominant_imodulon"] = Z.abs().idxmax(axis=1)
    weighted = Z.abs().mul(activity_mad.reindex(Z.columns), axis=1)
    feats["imodulon_activity_exposure"] = weighted.max(axis=1)
    feats["dominant_imodulon_activity_mad"] = feats["dominant_imodulon"].map(activity_mad)
    feats["dominant_imodulon_activity_range"] = feats["dominant_imodulon"].map(activity_range)
    try:
        tab = pd.read_csv(p / "imodulon_table_final.csv", encoding="latin1")
        tab = tab.loc[:, ~tab.columns.duplicated()].rename(columns={"iModulon": "dominant_imodulon"})
        keep = [c for c in ["dominant_imodulon", "function_description", "functional_category", "system_category", "enrichment_category"] if c in tab]
        feats = feats.reset_index().merge(tab[keep], on="dominant_imodulon", how="left")
    except Exception:
        feats = feats.reset_index()
    return feats, M, A


def parse_regulation():
    trn = pd.read_csv(RAW / "mechanism/TRN_updated.csv")
    trn = trn.dropna(subset=["gene_id"]).copy()
    trn["gene_id"] = trn["gene_id"].astype(str).str.extract(r"(b\d{4})", expand=False)
    trn = trn.dropna(subset=["gene_id"])
    incoming = trn.groupby("gene_id").agg(
        n_regulatory_edges=("regulator", "size"),
        n_unique_regulators=("regulator", "nunique"),
        regulatory_evidence_sum=("evidence", "sum"),
    )
    incoming["n_activating_edges"] = trn.assign(v=trn.effect.astype(str).str.contains("+", regex=False))["v"].groupby(trn.gene_id).sum()
    incoming["n_repressing_edges"] = trn.assign(v=trn.effect.astype(str).str.contains("-", regex=False))["v"].groupby(trn.gene_id).sum()
    outgoing = trn.groupby("regulator")["gene_id"].nunique().rename("n_targets_if_regulator")
    # Regulator symbols are title-cased in the TRN and lower-cased in annotations.
    outgoing.index = outgoing.index.astype(str).str.lower()
    return incoming.reset_index().rename(columns={"gene_id": "b_number"}), outgoing, trn


def parse_pangenome():
    rows = []
    for category in ["core", "accessory", "rare"]:
        d = pd.read_csv(RAW / f"mechanism/{category}.csv", low_memory=False)
        b = d["bnum"].astype(str).str.extract(r"(b\d{4})", expand=False).dropna().unique()
        rows.extend({"b_number": x, "pangenome_class": category} for x in b)
    out = pd.DataFrame(rows)
    priority = {"core": 0, "accessory": 1, "rare": 2}
    out["priority"] = out.pangenome_class.map(priority)
    return out.sort_values("priority").drop_duplicates("b_number").drop(columns="priority")


def parse_complexes(expr, base):
    up = pd.read_csv(RAW / "mechanism/uniprot_mapping.tsv", sep="\t", low_memory=False)
    up["b_number"] = up["Gene Names"].astype(str).str.extract(r"\b(b\d{4})\b", expand=False)
    upmap = up.dropna(subset=["b_number"]).drop_duplicates("Entry").set_index("Entry")["b_number"].to_dict()
    cp = pd.read_csv(RAW / "protein_complexes/ComplexPortal_83333_20260114.tsv", sep="\t", comment=None)
    cp = cp.rename(columns={cp.columns[0].lstrip("#"): "complex_id"})
    if "complex_id" not in cp:
        cp = cp.rename(columns={cp.columns[0]: "complex_id"})
    participant_col = "Identifiers (and stoichiometry) of molecules in complex"
    rows = []
    for _, r in cp.iterrows():
        participants = []
        for token in str(r[participant_col]).split("|"):
            acc = token.split("(")[0]
            if not acc.startswith("P") and not acc.startswith("Q"):
                continue
            b = upmap.get(acc)
            if not b:
                continue
            mat = re.search(r"\(([-0-9.]+)\)", token)
            sto = float(mat.group(1)) if mat else np.nan
            participants.append((b, acc, sto))
        unique_b = sorted(set(x[0] for x in participants))
        if not unique_b:
            continue
        for b, acc, sto in participants:
            rows.append({
                "complex_id": r["complex_id"], "complex_name": r.get("Recommended name", ""),
                "b_number": b, "uniprot": acc, "stoichiometry": sto,
                "complex_mapped_size": len(unique_b),
            })
    mem = pd.DataFrame(rows).drop_duplicates(["complex_id", "b_number"])
    mem = mem[mem.complex_mapped_size >= 2].copy()
    gene = mem.groupby("b_number").agg(
        complex_membership_count=("complex_id", "nunique"),
        largest_complex_size=("complex_mapped_size", "max"),
        median_complex_size=("complex_mapped_size", "median"),
    ).reset_index()

    tmp = mem.merge(base[["b_number", "adjusted_mad", "adjusted_ocer", "label_main"]], on="b_number", how="left")
    tmp = tmp.merge(parse_paxdb()[["b_number", "log10_protein_abundance_ppm"]], on="b_number", how="left")
    complex_rows = []
    for cid, sub in tmp.groupby("complex_id"):
        genes = sub.b_number.dropna().unique().tolist()
        pair_corr = []
        use = [g for g in genes if g in expr.index]
        if len(use) >= 2:
            c = expr.loc[use].T.corr(method="spearman")
            pair_corr = c.where(np.triu(np.ones(c.shape), 1).astype(bool)).stack().tolist()
        sto_ok = sub.stoichiometry.gt(0) & sub.log10_protein_abundance_ppm.notna()
        sto_disp = np.nan
        if sto_ok.sum() >= 2:
            normalized = sub.loc[sto_ok, "log10_protein_abundance_ppm"] - np.log10(sub.loc[sto_ok, "stoichiometry"])
            sto_disp = normalized.std(ddof=0)
        complex_rows.append({
            "complex_id": cid, "complex_name": sub.complex_name.iloc[0],
            "n_mapped_genes": len(set(genes)),
            "n_core_essential": sub.loc[sub.label_main.eq("core_essential"), "b_number"].nunique(),
            "median_pairwise_expression_spearman": np.nanmedian(pair_corr) if pair_corr else np.nan,
            "adjusted_mad_sd": sub.adjusted_mad.std(ddof=0),
            "adjusted_ocer_sd": sub.adjusted_ocer.std(ddof=0),
            "protein_per_stoichiometric_unit_log10_sd": sto_disp,
        })
    return gene, mem, pd.DataFrame(complex_rows)


def build_integrated_features(base, expr):
    pax = parse_paxdb()
    imod, M, A = parse_imodulon(base)
    reg, outgoing, trn = parse_regulation()
    pan = parse_pangenome()
    complex_gene, complex_mem, complex_summary = parse_complexes(expr, base)
    out = base.merge(pax[["b_number", "protein_abundance_ppm", "log10_protein_abundance_ppm"]], on="b_number", how="left")
    out = out.merge(imod, on="b_number", how="left")
    out = out.merge(reg, on="b_number", how="left")
    out["n_targets_if_regulator"] = out.gene_name.astype(str).str.lower().map(outgoing)
    out = out.merge(pan, on="b_number", how="left")
    out = out.merge(complex_gene, on="b_number", how="left")
    for c in ["imodulon_strong_memberships", "n_regulatory_edges", "n_unique_regulators", "n_activating_edges", "n_repressing_edges", "n_targets_if_regulator", "complex_membership_count", "largest_complex_size", "median_complex_size"]:
        out[c] = out[c].fillna(0)
    out["in_curated_multiprotein_complex"] = out.complex_membership_count.gt(0).astype(int)
    out["pangenome_core"] = out.pangenome_class.eq("core").astype(int)
    out.to_csv(METRICS / "integrated_gene_features.tsv", sep="\t", index=False)
    complex_mem.to_csv(PROC / "ComplexPortal_gene_memberships.tsv", sep="\t", index=False)
    complex_summary.to_csv(TABLE / "complex_level_coordination.tsv", sep="\t", index=False)
    return out, complex_summary, trn


def label_and_threshold_sensitivity(d):
    rows = []
    schemes = {
        "TL_only": ("essential_TL", "nonessential_TL"),
        "LB_only": ("essential_LB", "nonessential_LB"),
        "TL_and_LB_consensus": (None, None),
    }
    for name, cols in schemes.items():
        z = d.copy()
        if cols[0]:
            # Excel-derived logical columns may be object dtype.  Convert them
            # explicitly so NumPy 2.x receives Boolean ndarrays rather than
            # object arrays containing bool/NaN values.
            essential = z[cols[0]].astype("boolean").fillna(False).to_numpy(dtype=bool)
            nonessential = z[cols[1]].astype("boolean").fillna(False).to_numpy(dtype=bool)
            z["scheme"] = np.select([essential, nonessential], ["E", "NE"], default="U")
        else:
            z["scheme"] = z.label_main.map({"core_essential": "E", "high_conf_nonessential": "NE"}).fillna("U")
        for threshold in [-np.inf, 0, 1, 2, 3]:
            q = z[z.median_expr >= threshold]
            for metric in ["adjusted_mad", "adjusted_ocer", "adjusted_iqr", "adjusted_ocer_q90_q10"]:
                comp = group_compare(q, metric, "scheme", "E", "NE")
                if comp:
                    comp.update({"label_scheme": name, "minimum_median_log2tpm": threshold})
                    rows.append(comp)
    out = pd.DataFrame(rows)
    out["fdr_bh"] = bh(out.p_value)
    out.to_csv(TABLE / "label_and_expression_threshold_sensitivity.tsv", sep="\t", index=False)
    return out


def negative_controls(d, n_perm=2000):
    z = d[d.label_main.isin(["core_essential", "high_conf_nonessential"])].copy()
    z["y"] = z.label_main.eq("core_essential").astype(int)
    z["expr_bin"] = pd.qcut(z.median_expr, 20, duplicates="drop")
    rows, summary = [], []
    for metric in ["adjusted_mad", "adjusted_ocer"]:
        obs = z.loc[z.y.eq(1), metric].median() - z.loc[z.y.eq(0), metric].median()
        for i in range(n_perm):
            yp = z.groupby("expr_bin", observed=True).y.transform(lambda s: RNG.permutation(s.to_numpy()))
            value = z.loc[yp.eq(1), metric].median() - z.loc[yp.eq(0), metric].median()
            rows.append({"iteration": i + 1, "metric": metric, "permuted_difference": value})
        vals = np.array([r["permuted_difference"] for r in rows if r["metric"] == metric])
        summary.append({
            "metric": metric, "observed_difference": obs,
            "permutation_mean": vals.mean(), "permutation_sd": vals.std(ddof=1),
            "empirical_two_sided_p": (1 + np.sum(np.abs(vals) >= abs(obs))) / (n_perm + 1),
            "z_against_permutations": (obs - vals.mean()) / vals.std(ddof=1),
        })
    pd.DataFrame(rows).to_csv(MODELS / "expression_binned_label_permutations.tsv.gz", sep="\t", index=False, compression="gzip")
    out = pd.DataFrame(summary)
    out.to_csv(TABLE / "negative_control_permutation_summary.tsv", sep="\t", index=False)
    return out


def condition_strata_analysis(base, expr):
    meta = pd.read_csv(PROC / "precise_mg1655_metadata_584.tsv", sep="\t")
    meta["condition_key"] = meta["full_name"].astype(str)
    fields = ["Growth_Phase", "Base Media", "Temperature (C)", "Culture Type", "Strain"]
    rep = meta.drop_duplicates("condition_key").set_index("condition_key")
    rows = []
    for field in fields:
        if field not in rep:
            continue
        levels = rep[field].fillna("missing").astype(str).value_counts()
        for level, ncond in levels[levels >= 8].head(15).items():
            cols = rep.index[rep[field].fillna("missing").astype(str).eq(level)].intersection(expr.columns)
            if len(cols) < 8:
                continue
            sub = expr.loc[:, cols]
            med = sub.median(axis=1)
            mad = sub.sub(med, axis=0).abs().median(axis=1)
            ocer = sub.quantile(.95, axis=1) - sub.quantile(.05, axis=1)
            q = base[["b_number", "label_main"]].copy().set_index("b_number")
            q["adj_mad"] = residualize(med, mad)
            q["adj_ocer"] = residualize(med, ocer)
            q = q.reset_index()
            for metric in ["adj_mad", "adj_ocer"]:
                c = group_compare(q, metric)
                if c:
                    c.update({"metadata_field": field, "stratum": level, "n_conditions": len(cols)})
                    rows.append(c)
    out = pd.DataFrame(rows)
    out["fdr_bh"] = bh(out.p_value)
    out.to_csv(TABLE / "condition_stratified_constraint_effects.tsv", sep="\t", index=False)
    return out


def mechanism_models(d):
    import statsmodels.formula.api as smf
    z = d[d.label_main.isin(["core_essential", "high_conf_nonessential"])].copy()
    z["essential"] = z.label_main.eq("core_essential").astype(int)
    z["log_gene_length"] = np.log1p(z.gene_length)
    rows = []
    formulas = {
        "expression_and_gene": "OUT ~ essential + median_expr + I(median_expr**2) + log_gene_length + ribosomal",
        "plus_protein": "OUT ~ essential + median_expr + I(median_expr**2) + log_gene_length + ribosomal + log10_protein_abundance_ppm",
        "plus_mechanisms": "OUT ~ essential + median_expr + I(median_expr**2) + log_gene_length + ribosomal + log10_protein_abundance_ppm + np.log1p(n_unique_regulators) + imodulon_max_abs_z + in_curated_multiprotein_complex + pangenome_core",
    }
    for outcome in ["adjusted_mad", "adjusted_ocer"]:
        for name, f in formulas.items():
            use = f.replace("OUT", outcome)
            mod = smf.ols(use, data=z).fit(cov_type="cluster", cov_kwds={"groups": z.loc[smf.ols(use, data=z).data.row_labels, "operon"]})
            for term in mod.params.index:
                rows.append({"outcome": outcome, "model": name, "term": term, "coefficient": mod.params[term], "standard_error": mod.bse[term], "p_value": mod.pvalues[term], "ci_low": mod.conf_int().loc[term, 0], "ci_high": mod.conf_int().loc[term, 1], "n": int(mod.nobs), "r_squared": mod.rsquared})
    out = pd.DataFrame(rows)
    out.to_csv(MODELS / "mechanism_adjusted_clustered_models.tsv", sep="\t", index=False)
    return out


def mechanism_group_summaries(d, complex_summary):
    q = d[d.label_main.isin(["core_essential", "high_conf_nonessential"])].copy()
    rows = []
    for metric in ["log10_protein_abundance_ppm", "n_unique_regulators", "imodulon_max_abs_z", "imodulon_activity_exposure", "complex_membership_count"]:
        c = group_compare(q, metric)
        if c:
            c["analysis"] = "essential_vs_nonessential"
            rows.append(c)
    for binary in ["in_curated_multiprotein_complex", "pangenome_core"]:
        a = int(((q.label_main == "core_essential") & (q[binary] == 1)).sum())
        b = int(((q.label_main == "core_essential") & (q[binary] == 0)).sum())
        c = int(((q.label_main == "high_conf_nonessential") & (q[binary] == 1)).sum())
        dd = int(((q.label_main == "high_conf_nonessential") & (q[binary] == 0)).sum())
        odds, p = stats.fisher_exact([[a, b], [c, dd]])
        rows.append({"analysis": "essential_vs_nonessential_binary", "metric": binary, "n_essential": a + b, "n_nonessential": c + dd, "median_essential": a / (a + b), "median_nonessential": c / (c + dd), "median_difference_E_minus_NE": a / (a + b) - c / (c + dd), "cliffs_delta": np.nan, "odds_ratio": odds, "p_value": p})
    out = pd.DataFrame(rows)
    out["fdr_bh"] = bh(out.p_value)
    out.to_csv(TABLE / "mechanism_group_comparisons.tsv", sep="\t", index=False)

    cr = []
    complex_summary = complex_summary.copy()
    complex_summary["contains_core_essential"] = complex_summary.n_core_essential.gt(0)
    for metric in ["median_pairwise_expression_spearman", "adjusted_mad_sd", "adjusted_ocer_sd", "protein_per_stoichiometric_unit_log10_sd"]:
        a = complex_summary.loc[complex_summary.contains_core_essential, metric].dropna()
        b = complex_summary.loc[~complex_summary.contains_core_essential, metric].dropna()
        if min(len(a), len(b)) >= 3:
            u, p = stats.mannwhitneyu(a, b, alternative="two-sided")
            cr.append({"metric": metric, "n_complexes_with_essential": len(a), "n_complexes_without_essential": len(b), "median_with_essential": a.median(), "median_without_essential": b.median(), "median_difference": a.median() - b.median(), "cliffs_delta": cliffs_delta(a, b), "p_value": p})
    cr = pd.DataFrame(cr)
    cr["fdr_bh"] = bh(cr.p_value)
    cr.to_csv(TABLE / "complex_coordination_group_comparisons.tsv", sep="\t", index=False)
    return out, cr


def crispri_heterogeneity(d):
    h = pd.read_csv(VALID / "Hawkins2020_with_expression_constraints.tsv", sep="\t")
    s = pd.read_csv(VALID / "Silvis2021_with_expression_constraints.tsv", sep="\t")
    h = h.merge(d.drop(columns=[c for c in d.columns if c in h.columns and c != "b_number"]), on="b_number", how="left")
    s = s.merge(d.drop(columns=[c for c in d.columns if c in s.columns and c != "b_number"]), on="b_number", how="left")
    common = h[["b_number", "hawkins_strong_loss", "hawkins_slope_sensitivity", "hawkins_auc_loss"]].merge(
        s[["b_number", "silvis_induced_loss", "silvis_induction_specific_loss", "n_spacers"]], on="b_number"
    )
    feature_add = d[[c for c in d.columns if c == "b_number" or c not in common.columns]]
    common = common.merge(feature_add, on="b_number", how="left")
    rows = []
    pairs = [
        ("hawkins_strong_loss", "silvis_induced_loss"),
        ("hawkins_slope_sensitivity", "silvis_induced_loss"),
        ("hawkins_auc_loss", "silvis_induced_loss"),
    ]
    for x, y in pairs:
        q = common[[x, y]].dropna()
        rho, p = stats.spearmanr(q[x], q[y])
        rows.append({"analysis": "cross_dataset_overlap", "subset": "all_overlap", "x": x, "y": y, "n": len(q), "spearman_rho": rho, "p_value": p})
    for dataset, frame, outcomes in [
        ("Hawkins", h, ["hawkins_strong_loss", "hawkins_slope_sensitivity", "hawkins_auc_loss"]),
        ("Silvis", s, ["silvis_induced_loss", "silvis_induction_specific_loss"]),
    ]:
        for subset_name, q in [("all", frame), ("core_essential", frame[frame.label_main.eq("core_essential")]), ("nonribosomal", frame[frame.ribosomal.eq(0)]), ("overlap_only", frame[frame.b_number.isin(common.b_number)])]:
            for outcome in outcomes:
                for pred in ["adjusted_mad", "adjusted_ocer", "log10_protein_abundance_ppm", "in_curated_multiprotein_complex"]:
                    z = q[[outcome, pred]].dropna()
                    if len(z) >= 15 and z[pred].nunique() > 1:
                        rho, p = stats.spearmanr(z[outcome], z[pred])
                        rows.append({"analysis": dataset, "subset": subset_name, "x": pred, "y": outcome, "n": len(z), "spearman_rho": rho, "p_value": p})
    out = pd.DataFrame(rows)
    out["fdr_bh"] = bh(out.p_value)
    out.to_csv(TABLE / "crispri_harmonized_heterogeneity.tsv", sep="\t", index=False)
    common.to_csv(VALID / "Hawkins_Silvis_common_genes.tsv", sep="\t", index=False)
    return out, common, h, s


def crispri_random_effects_meta(hetero):
    rows = []
    for pred in ["adjusted_mad", "adjusted_ocer", "log10_protein_abundance_ppm", "in_curated_multiprotein_complex"]:
        selected = []
        for dataset, outcome in [("Hawkins", "hawkins_strong_loss"), ("Silvis", "silvis_induced_loss")]:
            z = hetero[(hetero.analysis == dataset) & (hetero.subset == "all") & (hetero.x == pred) & (hetero.y == outcome)]
            if len(z):
                selected.append(z.iloc[0])
        if len(selected) != 2:
            continue
        r = np.array([np.clip(x.spearman_rho, -.999, .999) for x in selected])
        n = np.array([x.n for x in selected], float)
        zi = np.arctanh(r)
        vi = 1 / (n - 3)
        wi = 1 / vi
        fixed = np.sum(wi * zi) / np.sum(wi)
        Q = np.sum(wi * (zi - fixed) ** 2)
        df = len(zi) - 1
        C = np.sum(wi) - np.sum(wi**2) / np.sum(wi)
        tau2 = max(0.0, (Q - df) / C)
        wr = 1 / (vi + tau2)
        pooled = np.sum(wr * zi) / np.sum(wr)
        se = np.sqrt(1 / np.sum(wr))
        rows.append({
            "predictor": pred, "k_datasets": 2,
            "hawkins_rho": r[0], "hawkins_n": int(n[0]),
            "silvis_rho": r[1], "silvis_n": int(n[1]),
            "random_effects_rho": np.tanh(pooled),
            "ci_low": np.tanh(pooled - 1.96 * se), "ci_high": np.tanh(pooled + 1.96 * se),
            "Q": Q, "Q_p_value": stats.chi2.sf(Q, df), "I2_percent": max(0.0, (Q - df) / Q * 100) if Q > 0 else 0.0,
            "tau2_fisher_z": tau2,
        })
    out = pd.DataFrame(rows)
    out.to_csv(TABLE / "crispri_two_dataset_random_effects_meta.tsv", sep="\t", index=False)
    return out


def essentiality_prediction(d, repeats=10):
    z = d[d.label_main.isin(["core_essential", "high_conf_nonessential"])].copy().reset_index(drop=True)
    z["y"] = z.label_main.eq("core_essential").astype(int)
    z["operon_group"] = z.operon.fillna(z.b_number).astype(str)
    features = {
        "baseline": ["median_expr", "gene_length", "ribosomal", "COG"],
        "baseline_plus_constraint": ["median_expr", "gene_length", "ribosomal", "COG", "adjusted_mad", "adjusted_ocer"],
        "full_mechanistic": ["median_expr", "gene_length", "ribosomal", "COG", "adjusted_mad", "adjusted_ocer", "log10_protein_abundance_ppm", "n_unique_regulators", "imodulon_max_abs_z", "in_curated_multiprotein_complex", "pangenome_core"],
    }
    rows, preds = [], []
    for rep in range(repeats):
        cv = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED + rep)
        for fold, (train, test) in enumerate(cv.split(z, z.y, groups=z.operon_group), 1):
            for name, cols in features.items():
                cat = [c for c in cols if c == "COG"]
                num = [c for c in cols if c not in cat]
                pre = ColumnTransformer([
                    ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), num),
                    ("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), cat),
                ])
                pipe = Pipeline([("pre", pre), ("model", LogisticRegression(max_iter=3000, class_weight="balanced", C=0.5))])
                pipe.fit(z.loc[train, cols], z.loc[train, "y"])
                p = pipe.predict_proba(z.loc[test, cols])[:, 1]
                y = z.loc[test, "y"].to_numpy()
                pred = (p >= .5).astype(int)
                rows.append({
                    "repeat": rep + 1, "fold": fold, "model": name, "n_test": len(test),
                    "auroc": roc_auc_score(y, p), "auprc": average_precision_score(y, p),
                    "brier": brier_score_loss(y, p), "mcc": matthews_corrcoef(y, pred),
                })
                preds.extend({"repeat": rep + 1, "fold": fold, "model": name, "b_number": z.loc[i, "b_number"], "observed": int(z.loc[i, "y"]), "predicted_probability": float(v)} for i, v in zip(test, p))
    score = pd.DataFrame(rows)
    score.to_csv(MODELS / "essentiality_operon_grouped_cv.tsv", sep="\t", index=False)
    pred = pd.DataFrame(preds)
    pred.to_csv(VALID / "essentiality_out_of_fold_predictions.tsv.gz", sep="\t", index=False, compression="gzip")
    summary = score.groupby("model")[["auroc", "auprc", "brier", "mcc"]].agg(["median", lambda x: x.quantile(.025), lambda x: x.quantile(.975)])
    summary.columns = [f"{a}_{['median','q025','q975'][i%3]}" for i, (a, _) in enumerate(summary.columns)]
    summary.reset_index().to_csv(TABLE / "essentiality_operon_grouped_cv_summary.tsv", sep="\t", index=False)
    wide = score.pivot(index=["repeat", "fold"], columns="model", values=["auroc", "auprc", "brier", "mcc"])
    delta_rows = []
    for model in ["baseline_plus_constraint", "full_mechanistic"]:
        for metric in ["auroc", "auprc", "mcc"]:
            v = wide[(metric, model)] - wide[(metric, "baseline")]
            delta_rows.append({"model_vs_baseline": model, "metric": metric, "median_delta": v.median(), "q025": v.quantile(.025), "q975": v.quantile(.975), "fraction_improved": (v > 0).mean(), "wilcoxon_p": stats.wilcoxon(v).pvalue})
        v = wide[("brier", "baseline")] - wide[("brier", model)]
        delta_rows.append({"model_vs_baseline": model, "metric": "brier_reduction", "median_delta": v.median(), "q025": v.quantile(.025), "q975": v.quantile(.975), "fraction_improved": (v > 0).mean(), "wilcoxon_p": stats.wilcoxon(v).pvalue})
    delta = pd.DataFrame(delta_rows)
    delta["fdr_bh"] = bh(delta.wilcoxon_p)
    delta.to_csv(TABLE / "essentiality_prediction_paired_improvements.tsv", sep="\t", index=False)
    return score, pred


def silvis_mechanism_cv(d, s, n_splits=200):
    z = s.merge(d.drop(columns=[c for c in d.columns if c in s.columns and c != "b_number"]), on="b_number", how="left")
    z = z.dropna(subset=["silvis_induced_loss", "median_expr", "gene_length", "operon"]).reset_index(drop=True)
    feature_sets = {
        "expression_only": ["median_expr", "gene_length", "ribosomal"],
        "plus_constraints": ["median_expr", "gene_length", "ribosomal", "adjusted_mad", "adjusted_ocer"],
        "plus_all_mechanisms": ["median_expr", "gene_length", "ribosomal", "adjusted_mad", "adjusted_ocer", "log10_protein_abundance_ppm", "n_unique_regulators", "imodulon_max_abs_z", "in_curated_multiprotein_complex", "pangenome_core"],
    }
    rows = []
    cv = GroupShuffleSplit(n_splits=n_splits, test_size=.25, random_state=SEED)
    for split, (tr, te) in enumerate(cv.split(z, groups=z.operon), 1):
        for name, cols in feature_sets.items():
            pipe = Pipeline([("imp", SimpleImputer(strategy="median", add_indicator=True)), ("scale", StandardScaler()), ("ridge", Ridge(alpha=10.0))])
            pipe.fit(z.loc[tr, cols], z.loc[tr, "silvis_induced_loss"])
            p = pipe.predict(z.loc[te, cols])
            y = z.loc[te, "silvis_induced_loss"].to_numpy()
            rho = stats.spearmanr(y, p).statistic
            rows.append({"split": split, "model": name, "rmse": mean_squared_error(y, p) ** .5, "spearman": rho})
    out = pd.DataFrame(rows)
    out.to_csv(MODELS / "silvis_mechanistic_grouped_cv.tsv", sep="\t", index=False)
    summary_rows = []
    for model, g in out.groupby("model"):
        for metric in ["rmse", "spearman"]:
            summary_rows.append({"model": model, "metric": metric, "median": g[metric].median(), "q025": g[metric].quantile(.025), "q975": g[metric].quantile(.975)})
    pd.DataFrame(summary_rows).to_csv(TABLE / "silvis_mechanistic_grouped_cv_summary.tsv", sep="\t", index=False)
    wide = out.pivot(index="split", columns="model", values=["rmse", "spearman"])
    paired = []
    for model in ["plus_constraints", "plus_all_mechanisms"]:
        for metric in ["spearman", "rmse"]:
            v = wide[(metric, model)] - wide[(metric, "expression_only")]
            if metric == "rmse":
                v = -v
            paired.append({"model_vs_expression_only": model, "metric": "spearman_gain" if metric == "spearman" else "rmse_reduction", "median_improvement": v.median(), "q025": v.quantile(.025), "q975": v.quantile(.975), "fraction_improved": (v > 0).mean(), "wilcoxon_p": stats.wilcoxon(v).pvalue})
    paired = pd.DataFrame(paired); paired["fdr_bh"] = bh(paired.wilcoxon_p)
    paired.to_csv(TABLE / "silvis_mechanistic_paired_improvements.tsv", sep="\t", index=False)
    return out


def enrichments_and_ranking(d):
    universe = d.dropna(subset=["adjusted_mad", "adjusted_ocer"]).copy()
    score = (-stats.zscore(universe.adjusted_mad) - stats.zscore(universe.adjusted_ocer)) / 2
    universe["constraint_score"] = score
    threshold = universe.constraint_score.quantile(.90)
    universe["top"] = universe.constraint_score >= threshold
    annotations = []
    go = pd.read_csv(RAW / "mechanism/GO_annotations_curated.csv")[["gene_id", "gene_ontology"]].rename(columns={"gene_id": "b_number", "gene_ontology": "term"})
    go["source"] = "GO"
    kegg = pd.read_csv(RAW / "mechanism/kegg_mapping.csv")[["gene_id", "database", "kegg_id"]].rename(columns={"gene_id": "b_number", "kegg_id": "term", "database": "source"})
    annotations = pd.concat([go, kegg], ignore_index=True).dropna().drop_duplicates()
    rows = []
    U = set(universe.b_number)
    top = set(universe.loc[universe.top, "b_number"])
    for (source, term), sub in annotations.groupby(["source", "term"]):
        genes = set(sub.b_number) & U
        if not (5 <= len(genes) <= len(U) * .5):
            continue
        a, b = len(top & genes), len(top - genes)
        c, dd = len((U - top) & genes), len((U - top) - genes)
        odds, p = stats.fisher_exact([[a, b], [c, dd]], alternative="greater")
        rows.append({"source": source, "term": term, "term_size": len(genes), "top_hits": a, "odds_ratio": odds, "p_value": p})
    enr = pd.DataFrame(rows)
    enr["fdr_bh"] = bh(enr.p_value)
    enr.sort_values(["fdr_bh", "p_value"]).to_csv(TABLE / "GO_KEGG_constraint_enrichment.tsv", sep="\t", index=False)

    # Evidence integration ranks only experimentally defined core-essential genes.
    e = d[d.label_main.eq("core_essential")].copy()
    def rz(s, high=True):
        q = s.rank(pct=True)
        return (q if high else 1 - q).fillna(.5)
    e["rank_constraint"] = (rz(e.adjusted_mad, False) + rz(e.adjusted_ocer, False)) / 2
    e["rank_crispri"] = rz(e.get("silvis_induced_loss", pd.Series(np.nan, index=e.index)), True)
    e["rank_mechanism"] = (rz(e.complex_membership_count, True) + rz(e.n_unique_regulators, True) + e.pangenome_core) / 3
    e["evidence_completeness"] = e[["adjusted_mad", "adjusted_ocer", "log10_protein_abundance_ppm"]].notna().mean(axis=1)
    if "silvis_induced_loss" in e:
        e["evidence_completeness"] = (e[["adjusted_mad", "adjusted_ocer", "log10_protein_abundance_ppm", "silvis_induced_loss"]].notna().sum(axis=1) / 4)
    e["integrated_priority_score"] = .50 * e.rank_constraint + .30 * e.rank_crispri + .20 * e.rank_mechanism
    keep = ["b_number", "gene_name", "gene_product", "COG", "integrated_priority_score", "rank_constraint", "rank_crispri", "rank_mechanism", "evidence_completeness", "adjusted_mad", "adjusted_ocer", "protein_abundance_ppm", "silvis_induced_loss", "complex_membership_count", "n_unique_regulators", "dominant_imodulon", "pangenome_class"]
    keep = [c for c in keep if c in e]
    e.sort_values("integrated_priority_score", ascending=False)[keep].to_csv(TABLE / "core_essential_integrated_candidate_ranking.tsv", sep="\t", index=False)
    return enr, e


def attach_crispri(d):
    s = pd.read_csv(METRICS / "Silvis2021_gene_dosage_sensitivity.tsv", sep="\t")
    h = pd.read_csv(METRICS / "Hawkins2020_gene_dosage_sensitivity.tsv", sep="\t")
    return d.merge(s, on="b_number", how="left").merge(h, on="b_number", how="left")


def make_figures(d, sens, neg, strata, hetero, common, predscore, silcv, complex_summary):
    # Figure 7: mechanism integration.
    fig, ax = plt.subplots(2, 2, figsize=(10, 8))
    q = d[d.label_main.isin(["core_essential", "high_conf_nonessential"])].copy()
    sns.boxplot(data=q, x="label_main", y="log10_protein_abundance_ppm", order=["high_conf_nonessential", "core_essential"], palette=[N_COLOR, E_COLOR], showfliers=False, ax=ax[0, 0])
    ax[0, 0].set_xticklabels(["Nonessential", "Essential"]); ax[0, 0].set_title("Protein abundance (PaxDb)")
    sns.boxplot(data=q, x="in_curated_multiprotein_complex", y="adjusted_mad", color="#56B4E9", showfliers=False, ax=ax[0, 1]); ax[0, 1].set_title("Complex membership and adjusted MAD")
    sns.regplot(data=q.sample(min(len(q), 2000), random_state=SEED), x="log10_protein_abundance_ppm", y="adjusted_mad", scatter_kws={"s": 8, "alpha": .25}, line_kws={"color": "black"}, ax=ax[1, 0]); ax[1, 0].set_title("Protein abundance vs constraint residual")
    c = complex_summary.dropna(subset=["median_pairwise_expression_spearman"])
    sns.histplot(c, x="median_pairwise_expression_spearman", bins=25, color="#009E73", ax=ax[1, 1]); ax[1, 1].set_title("Within-complex expression coordination")
    fig.tight_layout(); fig.savefig(FIG / "Figure7_protein_and_complex_mechanisms.png", dpi=300); fig.savefig(FIG / "Figure7_protein_and_complex_mechanisms.pdf"); plt.close(fig)

    # Figure 8: sensitivity and negative control.
    fig, ax = plt.subplots(1, 3, figsize=(13, 4))
    x = sens[(sens.metric == "adjusted_mad") & np.isfinite(sens.minimum_median_log2tpm)].copy()
    sns.lineplot(data=x, x="minimum_median_log2tpm", y="median_difference_E_minus_NE", hue="label_scheme", marker="o", ax=ax[0]); ax[0].axhline(0, color="black", lw=.8); ax[0].set_title("Label/threshold sensitivity")
    perm = pd.read_csv(MODELS / "expression_binned_label_permutations.tsv.gz", sep="\t")
    sns.histplot(data=perm, x="permuted_difference", hue="metric", element="step", stat="density", common_norm=False, ax=ax[1]);
    for _, r in neg.iterrows(): ax[1].axvline(r.observed_difference, ls="--", lw=1.5)
    ax[1].set_title("Expression-bin permutation controls")
    s = strata[strata.metric.eq("adj_mad")].sort_values("median_difference_E_minus_NE")
    sns.scatterplot(data=s, x="median_difference_E_minus_NE", y="metadata_field", hue="fdr_bh", palette="viridis_r", ax=ax[2]); ax[2].axvline(0, color="black", lw=.8); ax[2].set_title("Effects across condition strata")
    fig.tight_layout(); fig.savefig(FIG / "Figure8_sensitivity_and_negative_controls.png", dpi=300); fig.savefig(FIG / "Figure8_sensitivity_and_negative_controls.pdf"); plt.close(fig)

    # Figure 9: CRISPRi heterogeneity.
    fig, ax = plt.subplots(1, 3, figsize=(12, 4))
    if len(common):
        sns.regplot(data=common, x="hawkins_strong_loss", y="silvis_induced_loss", scatter_kws={"s": 18, "alpha": .55}, line_kws={"color": "black"}, ax=ax[0]); ax[0].set_title(f"Shared genes (n={len(common)})")
    hh = hetero[(hetero.x.isin(["adjusted_mad", "adjusted_ocer"])) & hetero.subset.eq("all")]
    sns.barplot(data=hh, x="spearman_rho", y="y", hue="x", ax=ax[1]); ax[1].axvline(0, color="black", lw=.8); ax[1].set_title("Constraint–CRISPRi correlations")
    summary = silcv.groupby("model").spearman.median().sort_values().reset_index()
    sns.barplot(data=summary, x="spearman", y="model", color="#0072B2", ax=ax[2]); ax[2].set_title("Silvis grouped-CV prediction")
    fig.tight_layout(); fig.savefig(FIG / "Figure9_crispri_heterogeneity_and_prediction.png", dpi=300); fig.savefig(FIG / "Figure9_crispri_heterogeneity_and_prediction.pdf"); plt.close(fig)

    # Figure 10: grouped essentiality prediction and calibration.
    fig, ax = plt.subplots(1, 3, figsize=(12, 4))
    sns.boxplot(data=predscore, x="model", y="auroc", showfliers=False, ax=ax[0]); ax[0].tick_params(axis="x", rotation=25); ax[0].set_title("Operon-grouped AUROC")
    sns.boxplot(data=predscore, x="model", y="auprc", showfliers=False, ax=ax[1]); ax[1].tick_params(axis="x", rotation=25); ax[1].set_title("Operon-grouped AUPRC")
    sns.boxplot(data=predscore, x="model", y="brier", showfliers=False, ax=ax[2]); ax[2].tick_params(axis="x", rotation=25); ax[2].set_title("Calibration error (lower is better)")
    fig.tight_layout(); fig.savefig(FIG / "Figure10_interpretable_grouped_prediction.png", dpi=300); fig.savefig(FIG / "Figure10_interpretable_grouped_prediction.pdf"); plt.close(fig)


def write_summary(d, sens, neg, strata, mech, hetero, common, predscore, silcv, complex_summary, enr):
    e = d[d.label_main.eq("core_essential")]
    n = d[d.label_main.eq("high_conf_nonessential")]
    summary = {
        "integrated_gene_count": int(len(d)),
        "paxdb_mapped_genes": int(d.protein_abundance_ppm.notna().sum()),
        "complex_member_genes": int(d.in_curated_multiprotein_complex.sum()),
        "multiprotein_complexes_analyzed": int(len(complex_summary)),
        "genes_with_regulatory_edges": int(d.n_unique_regulators.gt(0).sum()),
        "genes_with_strong_imodulon_loading": int(d.imodulon_strong_memberships.gt(0).sum()),
        "pangenome_core_genes": int(d.pangenome_core.sum()),
        "label_threshold_tests": int(len(sens)),
        "label_threshold_negative_effect_fraction": float((sens.median_difference_E_minus_NE < 0).mean()),
        "condition_strata_tests": int(len(strata)),
        "condition_strata_negative_effect_fraction": float((strata.median_difference_E_minus_NE < 0).mean()),
        "negative_control": neg.to_dict("records"),
        "crispri_overlap_genes": int(len(common)),
        "prediction_median_metrics": predscore.groupby("model")[["auroc", "auprc", "brier", "mcc"]].median().round(4).to_dict("index"),
        "silvis_mechanism_cv_median": silcv.groupby("model")[["rmse", "spearman"]].median().round(4).to_dict("index"),
        "significant_go_kegg_terms_fdr_005": int((enr.fdr_bh < .05).sum()),
    }
    (LOG / "full_extension_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    base, mapping, expr = load_base()
    integrated, complex_summary, trn = build_integrated_features(base, expr)
    integrated = attach_crispri(integrated)
    integrated.to_csv(METRICS / "integrated_gene_features.tsv", sep="\t", index=False)
    sens = label_and_threshold_sensitivity(integrated)
    neg = negative_controls(integrated)
    strata = condition_strata_analysis(integrated, expr)
    mech = mechanism_models(integrated)
    mechanism_groups, complex_groups = mechanism_group_summaries(integrated, complex_summary)
    hetero, common, h, s = crispri_heterogeneity(integrated)
    meta = crispri_random_effects_meta(hetero)
    predscore, predictions = essentiality_prediction(integrated)
    silcv = silvis_mechanism_cv(integrated, s)
    enr, ranking = enrichments_and_ranking(integrated)
    make_figures(integrated, sens, neg, strata, hetero, common, predscore, silcv, complex_summary)
    write_summary(integrated, sens, neg, strata, mech, hetero, common, predscore, silcv, complex_summary, enr)
    print((LOG / "full_extension_summary.json").read_text(encoding="utf-8"))


if __name__ == "__main__":
    main()
