#!/usr/bin/env python3
"""Reviewer-priority strengthening analyses.

Implements three reviewer-facing groups of analyses:
1) platform reliability/equal-condition resampling and strict Silvis ranking tests;
2) Hawkins operon-safe and guide-quality sensitivity analyses;
3) complex-matched, stoichiometric-imbalance, and statistical-mediation analyses.

All analyses are deterministic (seed 2026). Statistical mediation is explicitly
descriptive and must not be interpreted causally.
"""
from __future__ import annotations

import json
import shutil
import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import ndcg_score
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, SplineTransformer, StandardScaler

warnings.filterwarnings("ignore", category=RuntimeWarning)

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "05_processed"
METRICS = ROOT / "06_metrics"
MODELS = ROOT / "07_models"
VALID = ROOT / "08_validation"
FIGS = ROOT / "09_figures"
TABLES = ROOT / "10_tables"
PUBSUP = ROOT / "15_figures_1200dpi" / "supplementary"
SUBFIG = ROOT / "14_submission_package" / "figures"
LOGS = ROOT / "12_logs"
SEED = 2026
RNG = np.random.default_rng(SEED)

for d in [PROC, METRICS, MODELS, VALID, FIGS, TABLES, PUBSUP, SUBFIG, LOGS]:
    d.mkdir(parents=True, exist_ok=True)


def bh(values):
    p = np.asarray(values, float)
    ok = np.isfinite(p)
    out = np.full(len(p), np.nan)
    if not ok.any():
        return out
    x = p[ok]
    order = np.argsort(x)
    ranked = x[order] * len(x) / np.arange(1, len(x) + 1)
    ranked = np.minimum.accumulate(ranked[::-1])[::-1]
    tmp = np.empty_like(ranked)
    tmp[order] = np.minimum(ranked, 1)
    out[ok] = tmp
    return out


def cliffs_delta(x, y):
    x = np.asarray(x, float); y = np.asarray(y, float)
    x = x[np.isfinite(x)]; y = y[np.isfinite(y)]
    ranks = stats.rankdata(np.r_[x, y])
    u = ranks[:len(x)].sum() - len(x) * (len(x) + 1) / 2
    return float(2 * u / (len(x) * len(y)) - 1)


def wls_hc3(y, X, weights=None, names=None):
    """Small dependency-free WLS with HC3 robust standard errors."""
    y = np.asarray(y, float)
    X = np.asarray(X, float)
    if weights is None:
        weights = np.ones(len(y))
    w = np.asarray(weights, float)
    keep = np.isfinite(y) & np.isfinite(w) & (w > 0) & np.isfinite(X).all(axis=1)
    y, X, w = y[keep], X[keep], w[keep]
    sw = np.sqrt(w)
    Xw, yw = X * sw[:, None], y * sw
    bread = np.linalg.pinv(Xw.T @ Xw)
    beta = bread @ Xw.T @ yw
    resid_w = yw - Xw @ beta
    hat = np.einsum("ij,jk,ik->i", Xw, bread, Xw)
    scaled = resid_w / np.clip(1 - hat, 1e-6, None)
    meat = (Xw * scaled[:, None]).T @ (Xw * scaled[:, None])
    cov = bread @ meat @ bread
    se = np.sqrt(np.clip(np.diag(cov), 0, None))
    z = beta / np.where(se > 0, se, np.nan)
    p = 2 * stats.norm.sf(np.abs(z))
    ci_low, ci_high = beta - 1.96 * se, beta + 1.96 * se
    if names is None:
        names = [f"x{i}" for i in range(X.shape[1])]
    return pd.DataFrame({"term": names, "coefficient": beta, "standard_error": se,
                         "ci_low": ci_low, "ci_high": ci_high, "p_value": p}), len(y)


def read_matrix(path):
    d = pd.read_csv(path, sep="\t", index_col=0)
    d.index = d.index.astype(str)
    return d.apply(pd.to_numeric, errors="coerce")


def raw_metrics(x):
    med = x.median(axis=1)
    mad = x.sub(med, axis=0).abs().median(axis=1)
    ocer = x.quantile(.95, axis=1) - x.quantile(.05, axis=1)
    return pd.DataFrame({"median_expr": med, "mad": mad, "ocer": ocer})


def adjust_metric(m, outcome):
    q = m[["median_expr", outcome]].replace([np.inf, -np.inf], np.nan).dropna()
    if len(q) < 100:
        return pd.Series(np.nan, index=m.index)
    x = q[["median_expr"]].to_numpy()
    y = np.log1p(q[outcome].clip(lower=0).to_numpy())
    pipe = Pipeline([
        ("spline", SplineTransformer(n_knots=8, degree=3, include_bias=False)),
        ("scale", StandardScaler()),
        ("ridge", Ridge(alpha=1.0)),
    ])
    pipe.fit(x, y)
    out = pd.Series(np.nan, index=m.index, dtype=float)
    out.loc[q.index] = y - pipe.predict(x)
    return out


def constraint_metrics(x):
    m = raw_metrics(x)
    m["adjusted_mad"] = adjust_metric(m, "mad")
    m["adjusted_ocer"] = adjust_metric(m, "ocer")
    return m


def spearman_brown(r):
    return 2 * r / (1 + r) if np.isfinite(r) and r > -1 else np.nan


def split_half_reliability(n_splits=250):
    datasets = {
        "PRECISE_RNAseq": read_matrix(PROC / "precise_mg1655_condition_median.tsv.gz"),
        "M3D_all_microarray": read_matrix(PROC / "m3d_build6_466_experiment_gene_expression.tsv.gz"),
        "M3D_no_explicit_genetic": read_matrix(PROC / "m3d_build6_251_no_annotated_genetic_perturbation_expression.tsv.gz"),
    }
    rows = []
    for dataset, x in datasets.items():
        cols = np.array(x.columns)
        for split in range(1, n_splits + 1):
            order = RNG.permutation(len(cols))
            h1 = cols[order[:len(cols)//2]]
            h2 = cols[order[len(cols)//2:]]
            a = constraint_metrics(x.loc[:, h1])
            b = constraint_metrics(x.loc[:, h2])
            for metric in ["mad", "ocer", "adjusted_mad", "adjusted_ocer"]:
                z = a[[metric]].join(b[[metric]], lsuffix="_1", rsuffix="_2").dropna()
                r, p = stats.spearmanr(z.iloc[:, 0], z.iloc[:, 1])
                rows.append({"dataset": dataset, "split": split, "metric": metric,
                             "n_genes": len(z), "half_spearman": r,
                             "spearman_brown_reliability": spearman_brown(r), "p_value": p})
    out = pd.DataFrame(rows)
    out.to_csv(MODELS / "platform_split_half_reliability_250_splits.tsv.gz", sep="\t", index=False, compression="gzip")
    summary = out.groupby(["dataset", "metric"]).agg(
        n_splits=("split", "count"), n_genes_median=("n_genes", "median"),
        half_rho_median=("half_spearman", "median"),
        half_rho_q025=("half_spearman", lambda x: x.quantile(.025)),
        half_rho_q975=("half_spearman", lambda x: x.quantile(.975)),
        reliability_median=("spearman_brown_reliability", "median"),
        reliability_q025=("spearman_brown_reliability", lambda x: x.quantile(.025)),
        reliability_q975=("spearman_brown_reliability", lambda x: x.quantile(.975)),
    ).reset_index()

    observed = pd.read_csv(TABLES / "gene_level_constraint_reproducibility.tsv", sep="\t")
    observed = observed[observed.comparison.str.startswith("PRECISE vs M3D")].copy()
    reliab = summary[summary.metric.isin(["adjusted_mad", "adjusted_ocer"])].set_index(["dataset", "metric"])["reliability_median"]
    corr = []
    for _, r in observed.iterrows():
        md = "M3D_no_explicit_genetic" if "no explicit" in r.comparison else "M3D_all_microarray"
        rp = reliab.get(("PRECISE_RNAseq", r.metric), np.nan)
        rm = reliab.get((md, r.metric), np.nan)
        attenuation = np.sqrt(rp * rm) if rp > 0 and rm > 0 else np.nan
        corrected = r.spearman_rho / attenuation if attenuation else np.nan
        corr.append({"comparison": r.comparison, "metric": r.metric, "n_pairs": r.n_pairs,
                     "observed_spearman": r.spearman_rho, "precise_reliability": rp,
                     "m3d_reliability": rm, "attenuation_factor": attenuation,
                     "reliability_adjusted_spearman": corrected,
                     "reliability_adjusted_spearman_capped": np.clip(corrected, -1, 1)})
    corrected = pd.DataFrame(corr)
    summary.to_csv(TABLES / "platform_split_half_reliability_summary.tsv", sep="\t", index=False)
    corrected.to_csv(TABLES / "platform_reliability_adjusted_correlations.tsv", sep="\t", index=False)
    return out, summary, corrected, datasets


def equal_condition_resampling(precise, target_n=251, n_resamples=1000):
    features = pd.read_csv(METRICS / "integrated_gene_features.tsv", sep="\t").set_index("b_number")
    labels = features["label_main"]
    cols = np.array(precise.columns)
    rows = []
    for i in range(1, n_resamples + 1):
        chosen = RNG.choice(cols, size=target_n, replace=False)
        m = constraint_metrics(precise.loc[:, chosen]).join(labels)
        for metric in ["adjusted_mad", "adjusted_ocer"]:
            e = m.loc[m.label_main.eq("core_essential"), metric].dropna()
            n = m.loc[m.label_main.eq("high_conf_nonessential"), metric].dropna()
            rows.append({"resample": i, "metric": metric, "n_conditions": target_n,
                         "n_essential": len(e), "n_nonessential": len(n),
                         "median_difference_E_minus_NE": e.median() - n.median(),
                         "cliffs_delta_E_vs_NE": cliffs_delta(e, n)})
    out = pd.DataFrame(rows)
    out.to_csv(MODELS / "precise_equal_251_condition_resampling_1000.tsv.gz", sep="\t", index=False, compression="gzip")
    ext = pd.read_csv(TABLES / "independent_crossplatform_crossspecies_replication.tsv", sep="\t")
    m3d = ext[(ext.dataset.str.contains("M3D")) & ext.analysis.eq("primary") & (ext.metric.isin(["adjusted_mad", "adjusted_ocer"]))]
    summary = []
    for metric, g in out.groupby("metric"):
        row = {"metric": metric, "n_resamples": len(g), "sampled_conditions": target_n,
               "median_effect": g.median_difference_E_minus_NE.median(),
               "q025_effect": g.median_difference_E_minus_NE.quantile(.025),
               "q975_effect": g.median_difference_E_minus_NE.quantile(.975),
               "fraction_negative_effect": (g.median_difference_E_minus_NE < 0).mean(),
               "median_cliffs_delta": g.cliffs_delta_E_vs_NE.median()}
        for _, r in m3d[m3d.metric.eq(metric)].iterrows():
            tag = "m3d_no_genetic" if "no annotated genetic" in str(r.dataset).lower() else "m3d_all"
            row[f"{tag}_observed_effect"] = r.median_difference_E_minus_NE
            row[f"{tag}_percentile_in_precise_resamples"] = (g.median_difference_E_minus_NE <= r.median_difference_E_minus_NE).mean()
        summary.append(row)
    summary = pd.DataFrame(summary)
    summary.to_csv(TABLES / "precise_equal_condition_resampling_summary.tsv", sep="\t", index=False)
    return out, summary


def ridge_model(cols):
    return Pipeline([("impute", SimpleImputer(strategy="median", add_indicator=True)),
                     ("scale", StandardScaler()), ("ridge", Ridge(alpha=10.0))])


def topk_metrics(y, pred, frac):
    y = np.asarray(y, float); pred = np.asarray(pred, float)
    k = max(1, int(np.ceil(len(y) * frac)))
    truth = set(np.argsort(y)[-k:]); picked = set(np.argsort(pred)[-k:])
    overlap = len(truth & picked)
    precision = overlap / k
    base_rate = k / len(y)
    # Shift relevance nonnegative for ndcg_score without changing ranks.
    rel = y - np.nanmin(y)
    ndcg = ndcg_score(rel.reshape(1, -1), pred.reshape(1, -1), k=k)
    return {"k": k, "precision": precision, "recall": precision,
            "enrichment_over_random": precision / base_rate, "ndcg": ndcg}


def fold_adjustment(train, test, outcome):
    """Fit abundance adjustment using training genes only and transform both sets."""
    ok_train = train[["median_expr", outcome]].notna().all(axis=1) & train[outcome].ge(0)
    ok_test = test[["median_expr", outcome]].notna().all(axis=1) & test[outcome].ge(0)
    model = Pipeline([
        ("spline", SplineTransformer(n_knots=8, degree=3, include_bias=False)),
        ("scale", StandardScaler()),
        ("ridge", Ridge(alpha=10.0)),
    ])
    x_train = train.loc[ok_train, ["median_expr"]].to_numpy(float)
    y_train = np.log1p(train.loc[ok_train, outcome].to_numpy(float))
    model.fit(x_train, y_train)
    tr_resid = pd.Series(np.nan, index=train.index, dtype=float)
    te_resid = pd.Series(np.nan, index=test.index, dtype=float)
    tr_resid.loc[ok_train] = y_train - model.predict(x_train)
    if ok_test.any():
        x_test = test.loc[ok_test, ["median_expr"]].to_numpy(float)
        y_test = np.log1p(test.loc[ok_test, outcome].to_numpy(float))
        te_resid.loc[ok_test] = y_test - model.predict(x_test)
    return tr_resid, te_resid


def add_fold_constraint_features(train, test):
    """Construct MAD/OCER residuals and their score without test-fold fitting."""
    train = train.copy(); test = test.copy()
    for raw, target in [("mad", "fold_adjusted_mad"), ("ocer", "fold_adjusted_ocer")]:
        tr, te = fold_adjustment(train, test, raw)
        train[target] = tr
        test[target] = te
    values = train[["fold_adjusted_mad", "fold_adjusted_ocer"]]
    means = values.mean(); sds = values.std(ddof=0).replace(0, np.nan)
    for d in (train, test):
        d["fold_constraint_score"] = -0.5 * (
            (d.fold_adjusted_mad - means["fold_adjusted_mad"]) / sds["fold_adjusted_mad"]
            + (d.fold_adjusted_ocer - means["fold_adjusted_ocer"]) / sds["fold_adjusted_ocer"]
        )
    return train, test


def operon_bootstrap(values, groups, statistic, n_boot=2000):
    """Cluster bootstrap with operons as resampling units; returns an interval only."""
    values = values.reset_index(drop=True)
    groups = pd.Series(groups).reset_index(drop=True)
    members = [np.flatnonzero(groups.to_numpy() == g) for g in pd.unique(groups)]
    observed = float(statistic(values))
    boot = np.empty(n_boot)
    for i in range(n_boot):
        chosen = RNG.integers(0, len(members), len(members))
        idx = np.concatenate([members[j] for j in chosen])
        boot[i] = statistic(values.iloc[idx].reset_index(drop=True))
    low, high = np.quantile(boot, [0.025, 0.975])
    return observed, float(low), float(high)


def silvis_residual_and_topk(features, n_splits=200):
    z = features[features.label_main.isin(["core_essential", "high_conf_nonessential"])].copy()
    z = z.dropna(subset=["silvis_induced_loss", "median_expr", "mad", "ocer", "operon"]).reset_index(drop=True)
    z["essentiality_binary"] = z.label_main.eq("core_essential").astype(int)
    base_cols = ["median_expr", "essentiality_binary"]
    full_cols = base_cols + ["fold_adjusted_mad", "fold_adjusted_ocer"]

    # One prediction per gene. Abundance residualization is fit inside each training fold.
    oof = z[["b_number", "gene_name", "operon", "label_main", "silvis_induced_loss"]].copy()
    oof["baseline_prediction"] = np.nan; oof["full_prediction"] = np.nan
    oof["fold_adjusted_mad"] = np.nan; oof["fold_adjusted_ocer"] = np.nan; oof["constraint_score"] = np.nan
    gkf = GroupKFold(n_splits=10)
    for fold, (tr, te) in enumerate(gkf.split(z, groups=z.operon), 1):
        train, test = add_fold_constraint_features(z.loc[tr], z.loc[te])
        for cols, name in [(base_cols, "baseline_prediction"), (full_cols, "full_prediction")]:
            model = ridge_model(cols); model.fit(train[cols], train["silvis_induced_loss"])
            oof.loc[te, name] = model.predict(test[cols])
        oof.loc[te, ["fold_adjusted_mad", "fold_adjusted_ocer", "constraint_score"]] = test[["fold_adjusted_mad", "fold_adjusted_ocer", "fold_constraint_score"]].to_numpy()
        oof.loc[te, "fold"] = fold
    oof["baseline_residual"] = oof.silvis_induced_loss - oof.baseline_prediction
    oof["full_residual"] = oof.silvis_induced_loss - oof.full_prediction
    oof.to_csv(VALID / "silvis_10fold_crossfitted_residuals.tsv", sep="\t", index=False)

    rows = []
    cv = GroupShuffleSplit(n_splits=n_splits, test_size=.25, random_state=SEED)
    for split, (tr, te) in enumerate(cv.split(z, groups=z.operon), 1):
        train, test = add_fold_constraint_features(z.loc[tr], z.loc[te])
        models = {}
        for cols, name in [(base_cols, "baseline"), (full_cols, "plus_constraint")]:
            model = ridge_model(cols); model.fit(train[cols], train["silvis_induced_loss"])
            models[name] = model.predict(test[cols])
        y = test["silvis_induced_loss"].to_numpy()
        residual = y - models["baseline"]
        rho, p = stats.spearmanr(residual, test["fold_constraint_score"])
        rows.append({"split": split, "analysis": "cross_fitted_baseline_residual", "model": "baseline",
                     "fraction": np.nan, "metric": "residual_vs_constraint_spearman", "value": rho,
                     "p_value": p, "n_test": len(te), "k": np.nan})
        for name, pred in models.items():
            for frac in [.10, .20]:
                vals = topk_metrics(y, pred, frac)
                for metric in ["precision", "recall", "enrichment_over_random", "ndcg"]:
                    rows.append({"split": split, "analysis": "top_k_ranking", "model": name,
                                 "fraction": frac, "metric": metric, "value": vals[metric],
                                 "p_value": np.nan, "n_test": len(te), "k": vals["k"]})
    out = pd.DataFrame(rows)
    out.to_csv(MODELS / "silvis_crossfitted_residual_topk_200_splits.tsv", sep="\t", index=False)
    summary = out.groupby(["analysis", "model", "fraction", "metric"], dropna=False).agg(
        n_splits=("split", "count"), median=("value", "median"),
        q025=("value", lambda x: x.quantile(.025)), q975=("value", lambda x: x.quantile(.975)),
        fraction_positive=("value", lambda x: (x > 0).mean())).reset_index()
    tests = []
    rank = out[out.analysis.eq("top_k_ranking")]
    for (frac, metric), g in rank.groupby(["fraction", "metric"]):
        w = g.pivot(index="split", columns="model", values="value").dropna()
        delta = w.plus_constraint - w.baseline
        tests.append({"analysis": "plus_constraint_vs_baseline", "fraction": frac, "metric": metric,
                      "n_splits": len(delta), "median_improvement": delta.median(),
                      "q025": delta.quantile(.025), "q975": delta.quantile(.975),
                      "fraction_splits_improved": (delta > 0).mean(),
                      "inference": "descriptive repeated GroupShuffleSplit distribution; no split-level P value"})
    tests = pd.DataFrame(tests)
    oof_r, oof_p = stats.spearmanr(oof.baseline_residual, oof.constraint_score)
    summary["oof_10fold_residual_rho"] = np.where(summary.metric.eq("residual_vs_constraint_spearman"), oof_r, np.nan)
    summary["oof_10fold_residual_p"] = np.where(summary.metric.eq("residual_vs_constraint_spearman"), oof_p, np.nan)
    summary.to_csv(TABLES / "silvis_crossfitted_residual_topk_summary.tsv", sep="\t", index=False)
    tests.to_csv(TABLES / "silvis_topk_constraint_increment_tests.tsv", sep="\t", index=False)
    oof_stats = []
    stat_specs = [
        ("residual_constraint", "baseline_residual_vs_constraint_spearman", lambda d: stats.spearmanr(d.baseline_residual, d.constraint_score).statistic),
        ("increment", "full_minus_baseline_spearman", lambda d: stats.spearmanr(d.silvis_induced_loss, d.full_prediction).statistic - stats.spearmanr(d.silvis_induced_loss, d.baseline_prediction).statistic),
    ]
    for analysis, metric, fn in stat_specs:
        obs, low, high = operon_bootstrap(oof, oof.operon, fn)
        oof_stats.append({"analysis": analysis, "metric": metric, "estimate": obs,
                          "operon_cluster_bootstrap_ci_low": low, "operon_cluster_bootstrap_ci_high": high,
                          "n_genes": len(oof), "n_operons": oof.operon.nunique(), "n_bootstrap": 2000,
                          "inference": "operon-cluster bootstrap; no repeated-split independence assumption"})
    pd.DataFrame(oof_stats).to_csv(TABLES / "silvis_oof_operon_cluster_bootstrap.tsv", sep="\t", index=False)
    return oof, out, summary, tests


def weighted_hawkins_endpoint(guides):
    g = guides.copy()
    sdcol = "relative fitness (stddev)"
    g = g[g.family_retained.eq(True) & g.predicted_relative_fitness.between(0, 1) & g[sdcol].notna() & g[sdcol].le(.10)].copy()
    g["weight"] = 1 / (g[sdcol].clip(lower=.01) ** 2)
    rows = []
    for b, q in g.groupby("b_number"):
        weak = q[q.predicted_relative_fitness <= .30]
        strong = q[q.predicted_relative_fitness >= .80]
        if len(q) < 20 or len(weak) < 3 or len(strong) < 3 or q.predicted_relative_fitness.max() - q.predicted_relative_fitness.min() < .50:
            continue
        wm_weak = np.average(weak.relative_fitness, weights=weak.weight)
        wm_strong = np.average(strong.relative_fitness, weights=strong.weight)
        X = np.column_stack([np.ones(len(q)), q.predicted_relative_fitness])
        fit, _ = wls_hc3(q.relative_fitness, X, q.weight, ["const", "activity"])
        rows.append({"b_number": b, "n_high_quality_guides": len(q), "n_hq_weak": len(weak), "n_hq_strong": len(strong),
                     "hq_activity_range": q.predicted_relative_fitness.max()-q.predicted_relative_fitness.min(),
                     "hq_weighted_strong_loss": wm_weak-wm_strong,
                     "hq_weighted_slope_sensitivity": -fit.loc[fit.term.eq("activity"), "coefficient"].iat[0],
                     "hq_weighted_slope_se": fit.loc[fit.term.eq("activity"), "standard_error"].iat[0]})
    return pd.DataFrame(rows)


def hawkins_stratified(features):
    guides = pd.read_csv(PROC / "Hawkins2020_guide_operon_context.tsv.gz", sep="\t")
    ctx = guides.sort_values("b_number").drop_duplicates("b_number")[[
        "b_number", "operon_size", "operon_position", "operon_relative_position",
        "downstream_core_essential_count", "has_downstream_core_essential"]]
    endpoint = pd.read_csv(METRICS / "Hawkins2020_gene_dosage_sensitivity.tsv", sep="\t")
    hq = weighted_hawkins_endpoint(guides)
    d = endpoint.merge(ctx, on="b_number", how="left").merge(hq, on="b_number", how="left").merge(
        features[["b_number", "label_main", "median_expr", "adjusted_mad", "adjusted_ocer", "operon"]], on="b_number", how="left")
    d["strict_operon_safe"] = ((d.operon_size <= 1) | (d.operon_position >= d.operon_size)).astype(int)
    d["operon_risk"] = d.has_downstream_core_essential.fillna(0).astype(int)
    d["high_quality_endpoint"] = d.hq_weighted_strong_loss.notna().astype(int)
    d["constraint_score"] = -0.5 * ((d.adjusted_mad-d.adjusted_mad.mean())/d.adjusted_mad.std(ddof=0) +
                                      (d.adjusted_ocer-d.adjusted_ocer.mean())/d.adjusted_ocer.std(ddof=0))
    d.to_csv(VALID / "Hawkins_operon_quality_strata.tsv", sep="\t", index=False)
    subsets = {
        "all_eligible_genes": d,
        "strict_operon_safe": d[d.strict_operon_safe.eq(1)],
        "downstream_core_essential_risk": d[d.operon_risk.eq(1)],
        "high_quality_guides": d[d.high_quality_endpoint.eq(1)],
        "strict_operon_safe_high_quality": d[d.strict_operon_safe.eq(1) & d.high_quality_endpoint.eq(1)],
    }
    endpoints = ["hawkins_strong_loss", "hawkins_slope_sensitivity", "hawkins_auc_loss", "hq_weighted_strong_loss", "hq_weighted_slope_sensitivity"]
    predictors = ["constraint_score", "adjusted_mad", "adjusted_ocer", "median_expr"]
    rows = []
    for subset, q in subsets.items():
        for outcome in endpoints:
            for predictor in predictors:
                z = q[[outcome, predictor]].dropna()
                if len(z) < 15 or z[predictor].nunique() < 3:
                    continue
                r, p = stats.spearmanr(z[predictor], z[outcome])
                rows.append({"subset": subset, "outcome": outcome, "predictor": predictor,
                             "n": len(z), "spearman_rho": r, "p_value": p})
    corr = pd.DataFrame(rows); corr["fdr_bh"] = bh(corr.p_value)
    corr.to_csv(TABLES / "hawkins_operon_safe_quality_stratified_correlations.tsv", sep="\t", index=False)

    # Weighted gene-level interaction, with high-support endpoints receiving greater weight.
    interaction_rows = []
    for outcome in ["hawkins_strong_loss", "hawkins_slope_sensitivity", "hq_weighted_strong_loss", "hq_weighted_slope_sensitivity"]:
        q = d[[outcome, "constraint_score", "operon_risk", "median_expr", "n_guides", "activity_range", "hq_weighted_slope_se"]].dropna(subset=[outcome, "constraint_score", "operon_risk", "median_expr"]).copy()
        for c in ["constraint_score", "median_expr", "n_guides", "activity_range"]:
            q[f"z_{c}"] = (q[c]-q[c].mean())/q[c].std(ddof=0)
        q["interaction"] = q.z_constraint_score * q.operon_risk
        xnames = ["const", "z_constraint_score", "operon_risk", "interaction", "z_median_expr", "z_n_guides", "z_activity_range"]
        X = np.column_stack([np.ones(len(q)), q[["z_constraint_score", "operon_risk", "interaction", "z_median_expr", "z_n_guides", "z_activity_range"]].fillna(0).to_numpy()])
        if outcome.startswith("hq_") and q.hq_weighted_slope_se.notna().any():
            weights = 1 / q.hq_weighted_slope_se.fillna(q.hq_weighted_slope_se.median()).clip(lower=.01).pow(2)
        else:
            weights = q.n_guides.fillna(q.n_guides.median()).clip(lower=1)
        fit, nfit = wls_hc3(q[outcome], X, weights, xnames)
        for _, r in fit.iterrows():
            interaction_rows.append({"outcome": outcome, **r.to_dict(), "n_genes": nfit})
    interactions = pd.DataFrame(interaction_rows); interactions["fdr_bh"] = bh(interactions.p_value)
    interactions.to_csv(MODELS / "hawkins_constraint_operon_risk_interactions.tsv", sep="\t", index=False)
    return d, corr, interactions


def complex_matching(features, n_boot=2000):
    d = features[features.label_main.isin(["core_essential", "high_conf_nonessential"])].copy()
    d["treated"] = d.in_curated_multiprotein_complex.fillna(0).astype(int)
    d["log_gene_length"] = np.log1p(d.gene_length)
    d["operon_size"] = d.groupby("operon").b_number.transform("size")
    numeric = ["median_expr", "log_gene_length", "log10_protein_abundance_ppm", "n_unique_regulators", "operon_size"]
    for c in numeric:
        d[c] = d[c].replace([np.inf,-np.inf],np.nan)
        d[c] = d.groupby("label_main")[c].transform(lambda x: x.fillna(x.median()))
        d[c] = d[c].fillna(d[c].median())
        d[f"z_{c}"] = (d[c]-d[c].mean())/d[c].std(ddof=0)
    controls = d[d.treated.eq(0)].copy(); treated = d[d.treated.eq(1)].copy()
    # Greedy matching without replacement prevents a small set of controls from
    # determining the paired inference multiple times.
    available = controls.copy()
    pairs = []
    zcols = [f"z_{c}" for c in numeric]
    for _, t in treated.iterrows():
        cand = available[available.label_main.eq(t.label_main)]
        exact = cand[cand.COG.eq(t.COG)]
        tier = "exact_label_and_COG" if len(exact) else "exact_label_only"
        cand = exact if len(exact) else cand
        dist = ((cand[zcols] - t[zcols].to_numpy())**2).sum(axis=1).pow(.5)
        if not len(dist): continue
        j = dist.idxmin(); c = available.loc[j]
        pairs.append({"treated_b_number": t.b_number, "control_b_number": c.b_number,
                      "label_main": t.label_main, "COG": t.COG, "match_tier": tier,
                      "distance": dist.loc[j],
                       "treated_adjusted_mad": t.adjusted_mad, "control_adjusted_mad": c.adjusted_mad,
                       "treated_adjusted_ocer": t.adjusted_ocer, "control_adjusted_ocer": c.adjusted_ocer})
        available = available.drop(index=j)
    pairs = pd.DataFrame(pairs)
    pairs.to_csv(PROC / "complex_member_matched_noncomplex_pairs.tsv", sep="\t", index=False)
    rows=[]
    for subset, q in [("all_labelled", pairs), ("core_essential_only", pairs[pairs.label_main.eq("core_essential")])]:
        for metric in ["adjusted_mad", "adjusted_ocer"]:
            diff = q[f"treated_{metric}"] - q[f"control_{metric}"]
            boot = np.array([np.median(RNG.choice(diff.dropna(), len(diff.dropna()), replace=True)) for _ in range(n_boot)])
            try: p = stats.wilcoxon(q[f"treated_{metric}"], q[f"control_{metric}"]).pvalue
            except ValueError: p=1.0
            rows.append({"subset":subset,"metric":metric,"n_pairs":len(diff.dropna()),
                         "median_paired_difference_complex_minus_noncomplex":diff.median(),
                         "bootstrap_ci_low":np.quantile(boot,.025),"bootstrap_ci_high":np.quantile(boot,.975),
                         "paired_wilcoxon_p":p,"fraction_exact_COG_match":q.match_tier.eq("exact_label_and_COG").mean(),
                         "median_match_distance":q.distance.median()})
    summary=pd.DataFrame(rows); summary["fdr_bh"]=bh(summary.paired_wilcoxon_p)
    summary.to_csv(TABLES / "complex_matched_constraint_analysis.tsv",sep="\t",index=False)
    return pairs,summary


def stoichiometric_imbalance(features):
    members=pd.read_csv(PROC/"ComplexPortal_gene_memberships.tsv",sep="\t")
    cbase=pd.read_csv(TABLES/"complex_level_coordination.tsv",sep="\t")
    f=features[["b_number","label_main","adjusted_mad","adjusted_ocer","log10_protein_abundance_ppm"]].copy()
    m=members.merge(f,on="b_number",how="left")
    agg=m.groupby(["complex_id","complex_name"]).agg(
        n_members=("b_number","nunique"), n_core_essential=("label_main",lambda x:(x=="core_essential").sum()),
        fraction_core_essential=("label_main",lambda x:(x=="core_essential").mean()),
        median_adjusted_mad=("adjusted_mad","median"),median_adjusted_ocer=("adjusted_ocer","median"),
        median_log10_protein_abundance=("log10_protein_abundance_ppm","median")).reset_index()
    d=cbase.merge(agg,on=["complex_id","complex_name"],how="left",suffixes=("_old",""))
    d.to_csv(PROC/"complex_stoichiometric_imbalance_features.tsv",sep="\t",index=False)
    rows=[]
    y="protein_per_stoichiometric_unit_log10_sd"
    for x in ["fraction_core_essential","median_adjusted_mad","median_adjusted_ocer"]:
        q=d[[x,y]].dropna(); r,p=stats.spearmanr(q[x],q[y])
        rows.append({"analysis":"spearman","outcome":y,"term":x,"coefficient":r,"standard_error":np.nan,
                     "ci_low":np.nan,"ci_high":np.nan,"p_value":p,"n_complexes":len(q)})
    q=d[[y,"fraction_core_essential","n_members","median_log10_protein_abundance","median_adjusted_mad","median_adjusted_ocer"]].dropna().copy()
    q["log_n_members"]=np.log1p(q.n_members)
    for c in ["fraction_core_essential","log_n_members","median_log10_protein_abundance","median_adjusted_mad","median_adjusted_ocer"]:
        q[f"z_{c}"]=(q[c]-q[c].mean())/q[c].std(ddof=0)
    xnames=["const","z_fraction_core_essential","z_log_n_members","z_median_log10_protein_abundance","z_median_adjusted_mad","z_median_adjusted_ocer"]
    X=np.column_stack([np.ones(len(q)),q[["z_fraction_core_essential","z_log_n_members","z_median_log10_protein_abundance","z_median_adjusted_mad","z_median_adjusted_ocer"]].to_numpy()])
    fit,nfit=wls_hc3(q[y],X,None,xnames)
    for _,r in fit.iterrows():
        rows.append({"analysis":"multivariable_HC3","outcome":y,**r.to_dict(),"n_complexes":nfit})
    out=pd.DataFrame(rows);out["fdr_bh"]=bh(out.p_value)
    out.to_csv(TABLES/"complex_stoichiometric_imbalance_analysis.tsv",sep="\t",index=False)
    return d,out


def mediation_product_analysis(features,n_boot=2000):
    d=features[features.label_main.isin(["core_essential","high_conf_nonessential"])].copy()
    d["essentiality_binary"]=d.label_main.eq("core_essential").astype(float)
    d["log_gene_length"]=np.log1p(d.gene_length)
    d["constraint_score"]=-.5*((d.adjusted_mad-d.adjusted_mad.mean())/d.adjusted_mad.std(ddof=0)+(d.adjusted_ocer-d.adjusted_ocer.mean())/d.adjusted_ocer.std(ddof=0))
    mediators=["log10_protein_abundance_ppm","in_curated_multiprotein_complex","pangenome_core"]
    outcomes=["constraint_score","adjusted_mad","adjusted_ocer"]
    rows=[]
    for mediator in mediators:
        for outcome in outcomes:
            q=d[["essentiality_binary",mediator,outcome,"median_expr","log_gene_length","ribosomal","COG"]].dropna().copy()
            # Fixed confounder design: abundance, length, ribosomal status, and COG indicators.
            C=pd.get_dummies(q[["median_expr","log_gene_length","ribosomal","COG"]],columns=["COG"],drop_first=True,dtype=float)
            C=np.column_stack([np.ones(len(q)),StandardScaler().fit_transform(C)])
            x=(q.essentiality_binary.to_numpy()-q.essentiality_binary.mean())/q.essentiality_binary.std(ddof=0)
            m=(q[mediator].to_numpy()-q[mediator].mean())/q[mediator].std(ddof=0)
            y=(q[outcome].to_numpy()-q[outcome].mean())/q[outcome].std(ddof=0)
            def effects(idx):
                ci=C[idx];xi=x[idx];mi=m[idx];yi=y[idx]
                a=np.linalg.lstsq(np.column_stack([ci,xi]),mi,rcond=None)[0][-1]
                co=np.linalg.lstsq(np.column_stack([ci,xi,mi]),yi,rcond=None)[0]
                b=co[-1];direct=co[-2]
                total=np.linalg.lstsq(np.column_stack([ci,xi]),yi,rcond=None)[0][-1]
                return a,b,a*b,direct,total
            obs=np.array(effects(np.arange(len(q))))
            boots=np.empty((n_boot,5))
            for i in range(n_boot):boots[i]=effects(RNG.integers(0,len(q),len(q)))
            lo=np.quantile(boots,.025,axis=0);hi=np.quantile(boots,.975,axis=0)
            names=["path_a_essentiality_to_mediator","path_b_mediator_to_outcome","indirect_product_a_times_b","direct_effect_c_prime","total_effect_c"]
            for j,name in enumerate(names):
                p=2*min((boots[:,j]<=0).mean(),(boots[:,j]>=0).mean())
                rows.append({"mediator":mediator,"outcome":outcome,"effect":name,"estimate":obs[j],
                             "bootstrap_ci_low":lo[j],"bootstrap_ci_high":hi[j],"bootstrap_two_sided_p":min(p,1),
                             "n_genes":len(q),"interpretation":"descriptive statistical mediation; not causal"})
    out=pd.DataFrame(rows);out["fdr_bh"]=bh(out.bootstrap_two_sided_p)
    out.to_csv(TABLES/"statistical_mediation_noncausal.tsv",sep="\t",index=False)
    return out


def save_figure(fig, stem):
    fig.tight_layout()
    fig.savefig(FIGS/f"{stem}.pdf",bbox_inches="tight")
    fig.savefig(FIGS/f"{stem}.png",dpi=300,bbox_inches="tight")
    fig.savefig(PUBSUP/f"{stem}_1200dpi.tiff",dpi=1200,pil_kwargs={"compression":"tiff_lzw"},bbox_inches="tight")
    fig.savefig(PUBSUP/f"{stem}_vector.pdf",bbox_inches="tight")
    shutil.copy2(FIGS/f"{stem}.png",SUBFIG/f"{stem}.png")
    shutil.copy2(PUBSUP/f"{stem}_1200dpi.tiff",SUBFIG/f"{stem}.tiff")
    shutil.copy2(PUBSUP/f"{stem}_vector.pdf",SUBFIG/f"{stem}.pdf")
    plt.close(fig)
    shutil.copy2(SUBFIG/f"{stem}.tiff",PUBSUP/f"{stem}_1200dpi.tiff")


def make_figures(reliability, equal, silvis_split, silvis_tests, hcorr, hinter, cmatch, stoich, mediation):
    sns.set_theme(style="whitegrid",context="paper")
    fig,ax=plt.subplots(2,2,figsize=(8.3,7.2))
    q=reliability[reliability.metric.isin(["adjusted_mad","adjusted_ocer"])]
    sns.boxplot(data=q,x="dataset",y="spearman_brown_reliability",hue="metric",showfliers=False,ax=ax[0,0])
    ax[0,0].set_title("A  Split-half reliability",loc="left",fontweight="bold");ax[0,0].set_xlabel("");ax[0,0].tick_params(axis="x",rotation=20,labelsize=6)
    sns.boxplot(data=equal,x="metric",y="median_difference_E_minus_NE",showfliers=False,color="#4C78A8",ax=ax[0,1]);ax[0,1].axhline(0,color="black",lw=.8)
    ax[0,1].set_title("B  PRECISE resampled to 251 conditions",loc="left",fontweight="bold");ax[0,1].set_xlabel("")
    rs=pd.read_csv(TABLES/"platform_reliability_adjusted_correlations.tsv",sep="\t")
    rs.plot(x="comparison",y=["observed_spearman","reliability_adjusted_spearman_capped"],kind="bar",ax=ax[1,0],color=["#72B7B2","#E45756"])
    ax[1,0].set_title("C  Reliability-adjusted cross-platform ranks",loc="left",fontweight="bold");ax[1,0].set_xlabel("");ax[1,0].tick_params(axis="x",rotation=20,labelsize=6);ax[1,0].legend(fontsize=6)
    es=pd.read_csv(TABLES/"precise_equal_condition_resampling_summary.tsv",sep="\t")
    ax[1,1].errorbar(es.metric,es.median_effect,yerr=np.vstack([es.median_effect-es.q025_effect,es.q975_effect-es.median_effect]),fmt="o",capsize=4,color="#4C78A8")
    ax[1,1].axhline(0,color="black",lw=.8);ax[1,1].set_title("D  Equal-count effect intervals",loc="left",fontweight="bold");ax[1,1].set_ylabel("Essential − nonessential")
    save_figure(fig,"FigureS12_platform_reliability_equal_count")

    fig,ax=plt.subplots(2,2,figsize=(8.3,7.2))
    resid=silvis_split[silvis_split.metric.eq("residual_vs_constraint_spearman")]
    sns.boxplot(data=resid,y="value",color="#72B7B2",showfliers=False,ax=ax[0,0]);ax[0,0].axhline(0,color="black",lw=.8)
    ax[0,0].set_title("A  Cross-fitted residual–constraint link",loc="left",fontweight="bold");ax[0,0].set_ylabel("Held-out Spearman ρ");ax[0,0].set_xlabel("")
    rank=silvis_split[(silvis_split.analysis.eq("top_k_ranking"))&(silvis_split.metric.eq("precision"))]
    sns.boxplot(data=rank,x="fraction",y="value",hue="model",showfliers=False,ax=ax[0,1]);ax[0,1].set_title("B  Top-loss precision",loc="left",fontweight="bold");ax[0,1].set_xlabel("Top fraction")
    hq=hcorr[(hcorr.predictor.eq("constraint_score"))&(hcorr.outcome.isin(["hawkins_strong_loss","hq_weighted_strong_loss"]))]
    sns.barplot(data=hq,x="spearman_rho",y="subset",hue="outcome",ax=ax[1,0]);ax[1,0].axvline(0,color="black",lw=.8);ax[1,0].set_title("C  Hawkins operon-architecture strata",loc="left",fontweight="bold");ax[1,0].legend(fontsize=5)
    hi=hinter[hinter.term.isin(["z_constraint_score","interaction"])].copy();hi["label"]=hi.outcome+"\n"+hi.term
    ax[1,1].errorbar(hi.coefficient,np.arange(len(hi)),xerr=1.96*hi.standard_error,fmt="o",capsize=3,color="#E45756");ax[1,1].axvline(0,color="black",lw=.8);ax[1,1].set_yticks(np.arange(len(hi)),hi.label,fontsize=5);ax[1,1].set_title("D  Constraint × operon-risk interaction",loc="left",fontweight="bold")
    save_figure(fig,"FigureS13_fitness_increment_operon_quality")

    fig,ax=plt.subplots(2,2,figsize=(8.3,7.2))
    q=cmatch.copy();qm=q.melt(id_vars=["treated_b_number"],value_vars=["treated_adjusted_mad","control_adjusted_mad"],var_name="group",value_name="value")
    sns.boxplot(data=qm,x="group",y="value",showfliers=False,color="#72B7B2",ax=ax[0,0]);ax[0,0].set_title("A  Matched complex membership: MAD",loc="left",fontweight="bold");ax[0,0].tick_params(axis="x",rotation=15,labelsize=6)
    qo=q.melt(id_vars=["treated_b_number"],value_vars=["treated_adjusted_ocer","control_adjusted_ocer"],var_name="group",value_name="value")
    sns.boxplot(data=qo,x="group",y="value",showfliers=False,color="#F58518",ax=ax[0,1]);ax[0,1].set_title("B  Matched complex membership: OCER",loc="left",fontweight="bold");ax[0,1].tick_params(axis="x",rotation=15,labelsize=6)
    sd=pd.read_csv(PROC/"complex_stoichiometric_imbalance_features.tsv",sep="\t")
    sns.regplot(data=sd,x="fraction_core_essential",y="protein_per_stoichiometric_unit_log10_sd",scatter_kws={"s":12,"alpha":.5},line_kws={"color":"#E45756"},ax=ax[1,0]);ax[1,0].set_title("C  Complex stoichiometric imbalance",loc="left",fontweight="bold")
    med=mediation[mediation.effect.eq("indirect_product_a_times_b")].copy();med["label"]=med.mediator+"\n→ "+med.outcome
    ax[1,1].errorbar(med.estimate,np.arange(len(med)),xerr=np.vstack([med.estimate-med.bootstrap_ci_low,med.bootstrap_ci_high-med.estimate]),fmt="o",capsize=3,color="#4C78A8");ax[1,1].axvline(0,color="black",lw=.8);ax[1,1].set_yticks(np.arange(len(med)),med.label,fontsize=5);ax[1,1].set_title("D  Descriptive indirect effects",loc="left",fontweight="bold")
    save_figure(fig,"FigureS14_complex_stoichiometry_mediation")


def main():
    features=pd.read_csv(METRICS/"integrated_gene_features.tsv",sep="\t")
    print("1/8 split-half reliability")
    rel,relsum,corr,datasets=split_half_reliability()
    print(relsum[relsum.metric.str.startswith("adjusted")].to_string(index=False))
    print("2/8 equal-condition resampling")
    equal,equalsum=equal_condition_resampling(datasets["PRECISE_RNAseq"])
    print(equalsum.to_string(index=False))
    print("3/8 Silvis residual and top-k tests")
    oof,sil,silsum,siltests=silvis_residual_and_topk(features)
    print(siltests.to_string(index=False))
    print("4/8 Hawkins operon/guide-quality tests")
    hd,hcorr,hinter=hawkins_stratified(features)
    print(hcorr[(hcorr.predictor=="constraint_score")].to_string(index=False))
    print("5/8 complex-matched analysis")
    pairs,cmatch=complex_matching(features)
    print(cmatch.to_string(index=False))
    print("6/8 stoichiometric imbalance")
    sd,stoich=stoichiometric_imbalance(features)
    print(stoich.to_string(index=False))
    print("7/8 descriptive statistical mediation")
    mediation=mediation_product_analysis(features)
    print(mediation[mediation.effect=="indirect_product_a_times_b"].to_string(index=False))
    print("8/8 figures")
    make_figures(rel,equal,sil,siltests,hcorr,hinter,pairs,stoich,mediation)
    summary={
        "seed":SEED,"split_half_splits":250,"equal_condition_resamples":1000,
        "silvis_grouped_splits":200,"mediation_bootstraps":2000,
        "new_figures":["S12","S13","S14"],
        "caution":"Mediation estimates are descriptive and non-causal; negative results were retained."
    }
    (LOGS/"priority_strengthening_analysis_summary.json").write_text(json.dumps(summary,indent=2),encoding="utf-8")
    print("Priority strengthening analyses complete.")


if __name__=="__main__":
    main()
