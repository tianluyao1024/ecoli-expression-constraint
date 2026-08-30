from __future__ import annotations

import json
import warnings
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats
from sklearn.decomposition import PCA
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler

warnings.filterwarnings("ignore", category=RuntimeWarning)

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "01_raw_data"
FIG = ROOT / "09_figures"
TABLE = ROOT / "10_tables"
PROC = ROOT / "05_processed"
METRICS = ROOT / "06_metrics"
MODELS = ROOT / "07_models"
LABELS = ROOT / "04_labels"
MAPPING = ROOT / "03_mapping"
LOGS = ROOT / "12_logs"

for directory in [FIG, TABLE, PROC, METRICS, MODELS, LABELS, MAPPING, LOGS]:
    directory.mkdir(parents=True, exist_ok=True)

RNG = np.random.default_rng(2026)
sns.set_theme(style="whitegrid", context="paper")
COLORS = {"core_essential": "#D55E00", "high_conf_nonessential": "#0072B2", "uncertain": "#8A8A8A"}


def cliffs_delta(x: np.ndarray, y: np.ndarray) -> float:
    """P(X>Y)-P(X<Y); negative means the first group tends to be smaller."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    x = x[np.isfinite(x)]
    y = y[np.isfinite(y)]
    ranks = stats.rankdata(np.concatenate([x, y]))
    rank_sum_x = ranks[: len(x)].sum()
    u = rank_sum_x - len(x) * (len(x) + 1) / 2
    return float(2 * u / (len(x) * len(y)) - 1)


def bootstrap_median_difference(x: np.ndarray, y: np.ndarray, n_boot: int = 3000) -> tuple[float, float, float]:
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    x = x[np.isfinite(x)]
    y = y[np.isfinite(y)]
    observed = float(np.median(x) - np.median(y))
    values = np.empty(n_boot)
    for i in range(n_boot):
        values[i] = np.median(RNG.choice(x, len(x), replace=True)) - np.median(RNG.choice(y, len(y), replace=True))
    low, high = np.quantile(values, [0.025, 0.975])
    return observed, float(low), float(high)


def compare_groups(data: pd.DataFrame, metric: str, analysis: str) -> dict[str, float | str | int]:
    e = data.loc[data["label_main"] == "core_essential", metric].dropna().to_numpy(float)
    n = data.loc[data["label_main"] == "high_conf_nonessential", metric].dropna().to_numpy(float)
    stat, p = stats.mannwhitneyu(e, n, alternative="two-sided")
    diff, low, high = bootstrap_median_difference(e, n)
    return {
        "analysis": analysis,
        "metric": metric,
        "n_essential": len(e),
        "n_nonessential": len(n),
        "median_essential": float(np.median(e)),
        "median_nonessential": float(np.median(n)),
        "median_difference_E_minus_NE": diff,
        "bootstrap_CI_low": low,
        "bootstrap_CI_high": high,
        "cliffs_delta_E_vs_NE": cliffs_delta(e, n),
        "mannwhitney_U": float(stat),
        "p_value": float(p),
    }


def read_goodall(path: Path, suffix: str) -> pd.DataFrame:
    d = pd.read_excel(path, header=1)
    d.columns = ["gene_name", f"insertion_index_{suffix}", f"llr_{suffix}", f"essential_{suffix}", f"nonessential_{suffix}", f"unclear_{suffix}"]
    d["gene_name"] = d["gene_name"].astype(str).str.strip()
    for c in [f"essential_{suffix}", f"nonessential_{suffix}", f"unclear_{suffix}"]:
        d[c] = d[c].fillna(False).astype(bool)
    # Goodall reports several insertion-sequence copies under the same short gene
    # symbol.  Their classifications are identical; collapse them conservatively
    # so gene-name mapping to the single-copy annotation remains one-to-one.
    return d.groupby("gene_name", as_index=False).agg({
        f"insertion_index_{suffix}": "median",
        f"llr_{suffix}": "median",
        f"essential_{suffix}": "all",
        f"nonessential_{suffix}": "all",
        f"unclear_{suffix}": "any",
    })


def build_labels_and_mapping() -> pd.DataFrame:
    ann = pd.read_csv(RAW / "precise_mg1655/gene_info_updated.csv")
    ann = ann.rename(columns={"Unnamed: 0": "b_number"})
    # gene_info_updated.csv assigns a unique Op number to every row, so it cannot
    # be used to group genes from the same transcriptional unit.  Replace it with
    # the curated MG1655 operon field distributed with the transition dataset.
    operons = pd.read_csv(RAW / "gse226643/raw_data/MG1655_gene_info.csv")
    operons = operons.rename(columns={"locus_tag": "b_number", "operon": "operon_curated"})[["b_number", "operon_curated"]]
    ann = ann.drop(columns=["operon"], errors="ignore").merge(operons, on="b_number", how="left", validate="one_to_one")
    ann["gene_name"] = ann["gene_name"].astype(str).str.strip()
    ann["gene_length"] = (ann["end"] - ann["start"] + 1).astype(float)
    ann["ribosomal"] = ann["gene_name"].str.match(r"^(rpl|rpm|rps)", case=False, na=False).astype(int)
    ann["COG"] = ann["COG"].fillna("No COG annotation").astype(str)
    ann["operon"] = ann["operon_curated"]
    # Op16 is the source table's catch-all bucket for genes without a curated
    # operon and contains dispersed loci; treating it as one operon would create
    # false grouping, so each of those genes is assigned its own singleton group.
    no_operon = ann["operon"].isna() | ann["operon"].eq("Op16")
    ann.loc[no_operon, "operon"] = ann.loc[no_operon, "b_number"].map(lambda x: f"singleton_{x}")

    s1 = read_goodall(RAW / "essentiality/mbo001183726st1.xlsx", "TL")
    s4 = read_goodall(RAW / "essentiality/mbo001183726st4.xlsx", "LB")
    evidence = s1.merge(s4, on="gene_name", how="outer", validate="one_to_one")
    mapping = ann.merge(evidence, on="gene_name", how="left", validate="one_to_one")

    both_e = mapping["essential_TL"].fillna(False) & mapping["essential_LB"].fillna(False)
    both_n = mapping["nonessential_TL"].fillna(False) & mapping["nonessential_LB"].fillna(False)
    mapping["label_main"] = np.select(
        [both_e, both_n], ["core_essential", "high_conf_nonessential"], default="uncertain"
    )
    mapping["label_evidence"] = np.select(
        [both_e, both_n], ["Goodall_TL_and_LB_essential", "Goodall_TL_and_LB_nonessential"], default="conflict_or_unclear"
    )
    mapping.to_csv(MAPPING / "gene_mapping.tsv", sep="\t", index=False)
    mapping[["b_number", "gene_name", "essential_TL", "essential_LB", "nonessential_TL", "nonessential_LB", "label_main", "label_evidence"]].to_csv(
        LABELS / "essential_gene_master.tsv", sep="\t", index=False
    )
    return mapping


def prepare_expression() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    source = RAW / "precise_mg1655"
    raw = pd.read_csv(source / "log_tpm.csv", index_col=0)
    centered = pd.read_csv(source / "log_tpm_final.csv", index_col=0)
    meta = pd.read_csv(source / "sample_table_final.csv").rename(columns={"Unnamed: 0": "pmg_id"})
    meta = meta.set_index("pmg_id", drop=False)

    final_pmg_ids = centered.columns.tolist()
    final_meta = meta.loc[final_pmg_ids].copy()
    qc_ids = final_meta["qc_id"].tolist()
    missing = sorted(set(qc_ids) - set(raw.columns))
    if missing:
        raise ValueError(f"Uncentered expression is missing {len(missing)} final samples: {missing[:5]}")

    expression = raw.loc[:, qc_ids].copy()
    expression.columns = final_pmg_ids
    expression.index.name = "b_number"
    if expression.shape != centered.shape:
        raise ValueError(f"Expected final shape {centered.shape}, got {expression.shape}")

    condition_key = final_meta["full_name"].astype(str)
    condition_vectors = {}
    condition_project = {}
    for condition, sample_ids in condition_key.groupby(condition_key).groups.items():
        sample_ids = list(sample_ids)
        condition_vectors[condition] = expression[sample_ids].median(axis=1)
        condition_project[condition] = final_meta.loc[sample_ids[0], "project"]
    condition_median = pd.DataFrame(condition_vectors)
    condition_meta = pd.DataFrame({"condition_key": list(condition_vectors), "project": [condition_project[c] for c in condition_vectors]})

    replicate_corr = []
    for condition, sample_ids in condition_key.groupby(condition_key).groups.items():
        ids = list(sample_ids)
        if len(ids) < 2:
            continue
        corr = expression[ids].corr(method="pearson")
        vals = corr.where(np.triu(np.ones(corr.shape), 1).astype(bool)).stack().to_numpy()
        for value in vals:
            replicate_corr.append({"condition_key": condition, "pearson_r": value, "n_replicates": len(ids)})
    rep_df = pd.DataFrame(replicate_corr)

    expression.to_csv(PROC / "precise_mg1655_log2tpm_584_samples.tsv.gz", sep="\t", compression="gzip")
    condition_median.to_csv(PROC / "precise_mg1655_condition_median.tsv.gz", sep="\t", compression="gzip")
    final_meta.to_csv(PROC / "precise_mg1655_metadata_584.tsv", sep="\t", index=False)
    condition_meta.to_csv(PROC / "precise_mg1655_condition_metadata.tsv", sep="\t", index=False)
    rep_df.to_csv(TABLE / "replicate_correlations.tsv", sep="\t", index=False)
    return expression, condition_median, final_meta, condition_meta


def calculate_metrics(condition_median: pd.DataFrame, mapping: pd.DataFrame) -> pd.DataFrame:
    med = condition_median.median(axis=1)
    mad = condition_median.sub(med, axis=0).abs().median(axis=1)
    q05 = condition_median.quantile(0.05, axis=1)
    q10 = condition_median.quantile(0.10, axis=1)
    q25 = condition_median.quantile(0.25, axis=1)
    q75 = condition_median.quantile(0.75, axis=1)
    q90 = condition_median.quantile(0.90, axis=1)
    q95 = condition_median.quantile(0.95, axis=1)
    metrics = pd.DataFrame({
        "b_number": condition_median.index,
        "median_expr": med,
        "mad": mad,
        "q05": q05,
        "q95": q95,
        "ocer": q95 - q05,
        "iqr": q75 - q25,
        "ocer_q90_q10": q90 - q10,
        "n_conditions": condition_median.notna().sum(axis=1),
    }).reset_index(drop=True)
    keep = ["b_number", "gene_name", "gene_product", "COG", "operon", "gene_length", "ribosomal", "label_main"]
    metrics = metrics.merge(mapping[keep], on="b_number", how="left", validate="one_to_one")
    return metrics


def gam_like_adjustment(metrics: pd.DataFrame, outcome: str) -> tuple[pd.Series, pd.Series]:
    ok = metrics[["median_expr", outcome]].notna().all(axis=1)
    x = metrics.loc[ok, ["median_expr"]].to_numpy()
    y = np.log1p(metrics.loc[ok, outcome].to_numpy())
    model = make_pipeline(
        SplineTransformer(n_knots=8, degree=3, include_bias=False),
        StandardScaler(),
        RidgeCV(alphas=np.logspace(-4, 4, 81)),
    )
    model.fit(x, y)
    prediction = pd.Series(np.nan, index=metrics.index, dtype=float)
    residual = pd.Series(np.nan, index=metrics.index, dtype=float)
    prediction.loc[ok] = model.predict(x)
    residual.loc[ok] = y - prediction.loc[ok].to_numpy()
    return prediction, residual


def repeated_expression_matching(metrics: pd.DataFrame, n_iter: int = 500) -> pd.DataFrame:
    d = metrics.loc[metrics["label_main"].isin(["core_essential", "high_conf_nonessential"])].copy()
    d["expr_bin"] = pd.qcut(d["median_expr"], q=20, duplicates="drop")
    rows = []
    for i in range(n_iter):
        chosen = []
        for _, sub in d.groupby("expr_bin", observed=True):
            e = sub[sub["label_main"] == "core_essential"]
            n = sub[sub["label_main"] == "high_conf_nonessential"]
            if len(e) == 0 or len(n) == 0:
                continue
            chosen.append(e)
            chosen.append(n.sample(n=min(len(n), 2 * len(e)), replace=False, random_state=10_000 + i))
        matched = pd.concat(chosen, ignore_index=True)
        for metric in ["mad", "ocer", "adjusted_mad", "adjusted_ocer"]:
            e = matched.loc[matched["label_main"] == "core_essential", metric].to_numpy(float)
            n = matched.loc[matched["label_main"] == "high_conf_nonessential", metric].to_numpy(float)
            rows.append({
                "iteration": i + 1,
                "metric": metric,
                "n_essential": len(e),
                "n_nonessential": len(n),
                "median_difference_E_minus_NE": np.median(e) - np.median(n),
                "cliffs_delta_E_vs_NE": cliffs_delta(e, n),
            })
    return pd.DataFrame(rows)


def leave_one_project_out(condition_median: pd.DataFrame, condition_meta: pd.DataFrame, mapping: pd.DataFrame) -> pd.DataFrame:
    labels = mapping.set_index("b_number")["label_main"]
    rows = []
    for project in sorted(condition_meta["project"].unique()):
        keep_conditions = condition_meta.loc[condition_meta["project"] != project, "condition_key"].tolist()
        x = condition_median[keep_conditions]
        med = x.median(axis=1)
        mad = x.sub(med, axis=0).abs().median(axis=1)
        ocer = x.quantile(0.95, axis=1) - x.quantile(0.05, axis=1)
        d = pd.DataFrame({"label_main": labels, "mad": mad, "ocer": ocer}).dropna()
        for metric in ["mad", "ocer"]:
            e = d.loc[d["label_main"] == "core_essential", metric].to_numpy()
            n = d.loc[d["label_main"] == "high_conf_nonessential", metric].to_numpy()
            rows.append({
                "omitted_project": project,
                "metric": metric,
                "n_conditions_remaining": len(keep_conditions),
                "median_difference_E_minus_NE": np.median(e) - np.median(n),
                "cliffs_delta_E_vs_NE": cliffs_delta(e, n),
            })
    return pd.DataFrame(rows)


def fit_clustered_models(metrics: pd.DataFrame) -> pd.DataFrame:
    import statsmodels.formula.api as smf

    d = metrics.loc[metrics["label_main"].isin(["core_essential", "high_conf_nonessential"])].copy()
    d["essential"] = (d["label_main"] == "core_essential").astype(int)
    d["log_gene_length"] = np.log1p(d["gene_length"])
    d["COG_model"] = d["COG"].fillna("No COG annotation")
    d["operon_group"] = d["operon"].fillna(d["b_number"].map(lambda x: f"singleton_{x}"))
    rows = []
    for outcome in ["adjusted_mad", "adjusted_ocer"]:
        fit = smf.ols(
            f"{outcome} ~ essential + log_gene_length + ribosomal + C(COG_model)", data=d
        ).fit(cov_type="cluster", cov_kwds={"groups": d["operon_group"]})
        rows.append({
            "outcome": outcome,
            "model": "OLS_with_COG_and_operon_cluster_robust_SE",
            "term": "essential",
            "coefficient": fit.params["essential"],
            "standard_error": fit.bse["essential"],
            "ci_low": fit.conf_int().loc["essential", 0],
            "ci_high": fit.conf_int().loc["essential", 1],
            "p_value": fit.pvalues["essential"],
            "n_genes": int(fit.nobs),
            "r_squared": fit.rsquared,
        })
    return pd.DataFrame(rows)


def make_figures(expression: pd.DataFrame, meta: pd.DataFrame, rep_df: pd.DataFrame, metrics: pd.DataFrame, matching: pd.DataFrame) -> None:
    variable = expression.var(axis=1).nlargest(1000).index
    x = expression.loc[variable].T
    x = x - x.mean(axis=0)
    pcs = PCA(n_components=2, random_state=2026).fit_transform(x)
    pca = pd.DataFrame({"PC1": pcs[:, 0], "PC2": pcs[:, 1], "project": meta.loc[x.index, "project"].to_numpy()})

    fig, axes = plt.subplots(1, 3, figsize=(14, 4.3))
    top_projects = pca["project"].value_counts().head(10).index
    pca["project_plot"] = pca["project"].where(pca["project"].isin(top_projects), "Other")
    sns.scatterplot(data=pca, x="PC1", y="PC2", hue="project_plot", s=22, alpha=0.8, ax=axes[0], linewidth=0)
    axes[0].legend(fontsize=6, title_fontsize=7, bbox_to_anchor=(1.02, 1), loc="upper left")
    axes[0].set_title("A  Sample PCA (top 1,000 variable genes)")
    sns.histplot(rep_df["pearson_r"], bins=30, color="#009E73", ax=axes[1])
    axes[1].axvline(rep_df["pearson_r"].median(), color="black", ls="--", lw=1)
    axes[1].set_title(f"B  Replicate correlation; median={rep_df['pearson_r'].median():.3f}")
    counts = meta.groupby("project").size().sort_values(ascending=False)
    sns.barplot(x=counts.values, y=counts.index, color="#56B4E9", ax=axes[2])
    axes[2].set_title("C  Samples per project")
    axes[2].set_xlabel("Samples")
    axes[2].set_ylabel("")
    fig.tight_layout()
    fig.savefig(FIG / "Figure1_data_quality.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG / "Figure1_data_quality.pdf", bbox_inches="tight")
    plt.close(fig)

    d = metrics[metrics["label_main"].isin(["core_essential", "high_conf_nonessential"])].copy()
    fig, axes = plt.subplots(2, 2, figsize=(10, 8))
    for ax, metric, title in zip(axes.flat, ["median_expr", "mad", "ocer", "ocer_q90_q10"], ["Median expression", "MAD", "OCER Q95-Q05", "OCER Q90-Q10"]):
        sns.violinplot(data=d, x="label_main", y=metric, hue="label_main", palette=COLORS, legend=False, inner=None, cut=0, ax=ax)
        sns.boxplot(data=d, x="label_main", y=metric, width=0.25, color="white", showfliers=False, ax=ax)
        ax.set_title(title)
        ax.set_xlabel("")
        ax.tick_params(axis="x", rotation=10)
    fig.tight_layout()
    fig.savefig(FIG / "Figure2_primary_expression_constraints.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG / "Figure2_primary_expression_constraints.pdf", bbox_inches="tight")
    plt.close(fig)

    fig, axes = plt.subplots(1, 3, figsize=(14, 4.3))
    sample = d.sample(min(3500, len(d)), random_state=2026)
    sns.scatterplot(data=sample, x="median_expr", y="mad", hue="label_main", palette=COLORS, alpha=0.45, s=13, ax=axes[0], linewidth=0)
    order = np.argsort(metrics["median_expr"].to_numpy())
    axes[0].plot(metrics["median_expr"].to_numpy()[order], np.expm1(metrics["predicted_log1p_mad"].to_numpy()[order]), color="black", lw=2)
    axes[0].set_title("A  Mean–MAD relationship and spline fit")
    sns.boxplot(data=d, x="label_main", y="adjusted_mad", hue="label_main", palette=COLORS, legend=False, showfliers=False, ax=axes[1])
    axes[1].set_title("B  MAD after mean-expression adjustment")
    m = matching[matching["metric"] == "adjusted_mad"]
    sns.histplot(m["median_difference_E_minus_NE"], bins=35, color="#CC79A7", ax=axes[2])
    axes[2].axvline(0, color="black", lw=1, ls="--")
    axes[2].set_title("C  500 expression-matched repeats")
    fig.tight_layout()
    fig.savefig(FIG / "Figure3_mean_expression_adjustment.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG / "Figure3_mean_expression_adjustment.pdf", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    mapping = build_labels_and_mapping()
    expression, condition_median, meta, condition_meta = prepare_expression()
    metrics = calculate_metrics(condition_median, mapping)

    for outcome in ["mad", "ocer"]:
        pred, residual = gam_like_adjustment(metrics, outcome)
        metrics[f"predicted_log1p_{outcome}"] = pred
        metrics[f"adjusted_{outcome}"] = residual

    metrics.to_csv(METRICS / "primary_expression_metrics.tsv", sep="\t", index=False)

    comparisons = []
    for metric in ["median_expr", "mad", "ocer", "ocer_q90_q10", "iqr", "adjusted_mad", "adjusted_ocer"]:
        comparisons.append(compare_groups(metrics, metric, "all_high_confidence_labels"))
    comparisons.append(compare_groups(metrics.loc[metrics["median_expr"] >= 1], "adjusted_mad", "median_expression_at_least_1"))
    comparisons.append(compare_groups(metrics.loc[metrics["ribosomal"] == 0], "adjusted_mad", "ribosomal_genes_excluded"))
    comparisons.append(compare_groups(metrics.loc[metrics["ribosomal"] == 0], "adjusted_ocer", "ribosomal_genes_excluded"))
    comparison_df = pd.DataFrame(comparisons)
    comparison_df.to_csv(TABLE / "primary_group_comparisons.tsv", sep="\t", index=False)

    matching = repeated_expression_matching(metrics)
    matching.to_csv(MODELS / "expression_matching_500_repeats.tsv", sep="\t", index=False)
    matching_summary = matching.groupby("metric").agg(
        repeats=("iteration", "count"),
        median_effect=("median_difference_E_minus_NE", "median"),
        effect_ci_low=("median_difference_E_minus_NE", lambda x: np.quantile(x, 0.025)),
        effect_ci_high=("median_difference_E_minus_NE", lambda x: np.quantile(x, 0.975)),
        median_cliffs_delta=("cliffs_delta_E_vs_NE", "median"),
        fraction_effect_below_zero=("median_difference_E_minus_NE", lambda x: np.mean(np.asarray(x) < 0)),
    ).reset_index()
    matching_summary.to_csv(TABLE / "expression_matching_summary.tsv", sep="\t", index=False)

    clustered = fit_clustered_models(metrics)
    clustered.to_csv(MODELS / "multivariable_clustered_models.tsv", sep="\t", index=False)

    loo = leave_one_project_out(condition_median, condition_meta, mapping)
    loo.to_csv(MODELS / "leave_one_project_out.tsv", sep="\t", index=False)

    rep_df = pd.read_csv(TABLE / "replicate_correlations.tsv", sep="\t")
    make_figures(expression, meta, rep_df, metrics, matching)

    summary = {
        "samples": int(expression.shape[1]),
        "genes": int(expression.shape[0]),
        "conditions_after_replicate_median": int(condition_median.shape[1]),
        "projects": int(meta["project"].nunique()),
        "median_replicate_pearson_r": float(rep_df["pearson_r"].median()),
        "core_essential_genes": int((metrics["label_main"] == "core_essential").sum()),
        "high_conf_nonessential_genes": int((metrics["label_main"] == "high_conf_nonessential").sum()),
        "uncertain_genes": int((metrics["label_main"] == "uncertain").sum()),
    }
    (LOGS / "primary_analysis_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("\nPRIMARY COMPARISONS")
    print(comparison_df[["analysis", "metric", "median_difference_E_minus_NE", "bootstrap_CI_low", "bootstrap_CI_high", "cliffs_delta_E_vs_NE", "p_value"]].to_string(index=False))
    print("\nMULTIVARIABLE MODELS")
    print(clustered.to_string(index=False))


if __name__ == "__main__":
    main()
