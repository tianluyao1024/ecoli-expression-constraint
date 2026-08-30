from __future__ import annotations

"""Independent platform and cross-species replication of expression constraint.

This script intentionally refits every abundance-adjustment model within each
dataset.  No coefficients, scale parameters, or expression thresholds are
transferred from PRECISE to M3D or Bacillus subtilis.
"""

import csv
import gzip
import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "01_raw_data"
PROC = ROOT / "05_processed"
METRICS = ROOT / "06_metrics"
TABLE = ROOT / "10_tables"
FIG = ROOT / "09_figures"
FIG1200 = ROOT / "15_figures_1200dpi" / "supplementary"
LOG = ROOT / "12_logs"
for directory in (PROC, METRICS, TABLE, FIG, FIG1200, LOG):
    directory.mkdir(parents=True, exist_ok=True)

SEED = 2026
RNG = np.random.default_rng(SEED)
COLORS = {"essential": "#D55E00", "nonessential": "#0072B2"}


def cliffs_delta(x: np.ndarray, y: np.ndarray) -> float:
    """Return P(X>Y)-P(X<Y); negative means X tends to be smaller."""
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    x = x[np.isfinite(x)]
    y = y[np.isfinite(y)]
    ranks = stats.rankdata(np.concatenate([x, y]))
    u = ranks[: len(x)].sum() - len(x) * (len(x) + 1) / 2
    return float(2 * u / (len(x) * len(y)) - 1)


def bootstrap_median_difference(x: np.ndarray, y: np.ndarray, n_boot: int = 5000) -> tuple[float, float, float]:
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    x = x[np.isfinite(x)]
    y = y[np.isfinite(y)]
    values = np.empty(n_boot)
    for i in range(n_boot):
        values[i] = np.median(RNG.choice(x, len(x), replace=True)) - np.median(
            RNG.choice(y, len(y), replace=True)
        )
    observed = float(np.median(x) - np.median(y))
    low, high = np.quantile(values, [0.025, 0.975])
    return observed, float(low), float(high)


def calculate_metrics(expression: pd.DataFrame, gene_id_name: str) -> pd.DataFrame:
    med = expression.median(axis=1)
    q05 = expression.quantile(0.05, axis=1)
    q10 = expression.quantile(0.10, axis=1)
    q25 = expression.quantile(0.25, axis=1)
    q75 = expression.quantile(0.75, axis=1)
    q90 = expression.quantile(0.90, axis=1)
    q95 = expression.quantile(0.95, axis=1)
    return pd.DataFrame(
        {
            gene_id_name: expression.index,
            "median_expr": med.to_numpy(float),
            "mad": expression.sub(med, axis=0).abs().median(axis=1).to_numpy(float),
            "ocer": (q95 - q05).to_numpy(float),
            "iqr": (q75 - q25).to_numpy(float),
            "ocer_q90_q10": (q90 - q10).to_numpy(float),
            "n_conditions": expression.notna().sum(axis=1).to_numpy(int),
        }
    )


def abundance_adjust(metrics: pd.DataFrame, outcome: str) -> pd.Series:
    """Spline-plus-ridge residual of log1p(variability) on median expression."""
    ok = metrics[["median_expr", outcome]].notna().all(axis=1) & metrics[outcome].ge(0)
    x = metrics.loc[ok, ["median_expr"]].to_numpy(float)
    y = np.log1p(metrics.loc[ok, outcome].to_numpy(float))
    model = make_pipeline(
        SplineTransformer(n_knots=8, degree=3, include_bias=False),
        StandardScaler(),
        RidgeCV(alphas=np.logspace(-4, 4, 81)),
    )
    model.fit(x, y)
    residual = pd.Series(np.nan, index=metrics.index, dtype=float)
    residual.loc[ok] = y - model.predict(x)
    return residual


def comparison(metrics: pd.DataFrame, dataset: str, metric: str, analysis: str = "primary") -> dict:
    e = metrics.loc[metrics["label"] == "essential", metric].dropna().to_numpy(float)
    n = metrics.loc[metrics["label"] == "nonessential", metric].dropna().to_numpy(float)
    u, p = stats.mannwhitneyu(e, n, alternative="two-sided")
    diff, low, high = bootstrap_median_difference(e, n)
    return {
        "dataset": dataset,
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
        "mannwhitney_U": float(u),
        "p_value": float(p),
    }


def m3d_metrics_from_matrix(expr: pd.DataFrame, label_map: pd.Series, ann: pd.DataFrame) -> pd.DataFrame:
    metrics = calculate_metrics(expr, "b_number")
    metrics["label"] = metrics["b_number"].map(label_map)
    metrics["gene_name"] = metrics["b_number"].map(ann["gene_name"])
    metrics["ribosomal"] = metrics["b_number"].map(ann["ribosomal"]).fillna(0).astype(int)
    metrics["adjusted_mad"] = abundance_adjust(metrics, "mad")
    metrics["adjusted_ocer"] = abundance_adjust(metrics, "ocer")
    return metrics


def parse_m3d() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    folder = RAW / "independent_ecoli_m3d" / "E_coli_v4_Build_6"
    matrix_path = folder / "avg_E_coli_v4_Build_6_exps466probes4297.tab"
    probe_path = folder / "E_coli_v4_Build_6.probe_set_descriptions"
    expr = pd.read_csv(matrix_path, sep="\t", index_col=0)
    probe = pd.read_csv(probe_path, sep="\t")
    probe = probe.dropna(subset=["locus"]).drop_duplicates("probe_set_name")
    probe_to_locus = probe.set_index("probe_set_name")["locus"]
    expr = expr.loc[expr.index.intersection(probe_to_locus.index)].copy()
    expr.index = probe_to_locus.loc[expr.index].astype(str).to_numpy()
    # Defensively collapse duplicate mappings if a future archive build contains any.
    expr = expr.groupby(level=0).median()
    expr.index.name = "b_number"

    labels = pd.read_csv(ROOT / "04_labels" / "essential_gene_master.tsv", sep="\t")
    label_map = labels.set_index("b_number")["label_main"].map(
        {"core_essential": "essential", "high_conf_nonessential": "nonessential"}
    )
    annotation = pd.read_csv(ROOT / "03_mapping" / "gene_mapping.tsv", sep="\t")
    ann = annotation.set_index("b_number")[["gene_name", "ribosomal"]]

    metrics = m3d_metrics_from_matrix(expr, label_map, ann)

    features = pd.read_csv(folder / "E_coli_v4_Build_6.experiment_feature_descriptions", sep="\t", dtype=str)
    genetically_perturbed = set(
        features.loc[features["feature_name"].str.casefold().eq("perturbation"), "experiment_name"]
    )
    unperturbed_columns = [c for c in expr.columns if c not in genetically_perturbed]
    unperturbed_expr = expr[unperturbed_columns].copy()
    unperturbed_metrics = m3d_metrics_from_matrix(unperturbed_expr, label_map, ann)
    expr.to_csv(PROC / "m3d_build6_466_experiment_gene_expression.tsv.gz", sep="\t", compression="gzip")
    unperturbed_expr.to_csv(
        PROC / "m3d_build6_251_no_annotated_genetic_perturbation_expression.tsv.gz",
        sep="\t", compression="gzip"
    )
    metrics.to_csv(METRICS / "m3d_build6_expression_constraint_metrics.tsv", sep="\t", index=False)
    unperturbed_metrics.to_csv(
        METRICS / "m3d_build6_no_annotated_genetic_perturbation_metrics.tsv", sep="\t", index=False
    )
    return expr, metrics, unperturbed_expr, unperturbed_metrics


def read_geo_series_matrix(path: Path) -> tuple[pd.DataFrame, pd.DataFrame]:
    titles: list[str] | None = None
    accessions: list[str] | None = None
    conditions: list[str] | None = None
    table_lines: list[str] = []
    in_table = False
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if line.startswith("!Sample_title"):
                titles = next(csv.reader([line.rstrip("\n")], delimiter="\t"))[1:]
            elif line.startswith("!Sample_geo_accession"):
                accessions = next(csv.reader([line.rstrip("\n")], delimiter="\t"))[1:]
            elif line.startswith("!Sample_characteristics_ch1"):
                values = next(csv.reader([line.rstrip("\n")], delimiter="\t"))[1:]
                if values and values[0].lower().startswith("condition:"):
                    conditions = [v.split(":", 1)[1].strip() for v in values]
            elif line.startswith("!series_matrix_table_begin"):
                in_table = True
            elif line.startswith("!series_matrix_table_end"):
                break
            elif in_table:
                table_lines.append(line)
    if titles is None or accessions is None or conditions is None:
        raise ValueError("GSE27219 sample titles, accessions, or condition metadata were not found")
    from io import StringIO

    expression = pd.read_csv(StringIO("".join(table_lines)), sep="\t", index_col=0)
    expression.columns = [c.strip('"') for c in expression.columns]
    expression.index = expression.index.astype(str).str.strip('"')
    metadata = pd.DataFrame({"geo_accession": accessions, "sample_title": titles, "condition": conditions})
    if expression.columns.tolist() != metadata["geo_accession"].tolist():
        raise ValueError("GSE27219 expression columns do not match GEO accessions")
    return expression.apply(pd.to_numeric, errors="coerce"), metadata


def read_gpl_orf_map(path: Path) -> pd.DataFrame:
    lines: list[str] = []
    in_table = False
    with gzip.open(path, "rt", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            if line.startswith("!platform_table_begin"):
                in_table = True
            elif line.startswith("!platform_table_end"):
                break
            elif in_table:
                lines.append(line)
    return pd.read_csv(pd.io.common.StringIO("".join(lines)), sep="\t", dtype=str)


def parse_bsubtilis() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    folder = RAW / "cross_species_bsubtilis"
    feature_expr, metadata = read_geo_series_matrix(folder / "GSE27219_series_matrix.txt.gz")
    platform = read_gpl_orf_map(folder / "GPL13149_family.soft.gz")
    platform = platform.loc[platform["ORF"].fillna("").str.fullmatch(r"BSU\d{5}")].copy()
    id_to_orf = platform.drop_duplicates("ID").set_index("ID")["ORF"]
    shared = feature_expr.index.intersection(id_to_orf.index)
    feature_expr = feature_expr.loc[shared].copy()
    feature_expr.index = id_to_orf.loc[shared].to_numpy()
    gene_sample = feature_expr.groupby(level=0).median()
    gene_sample.index.name = "BSU_number"

    condition_expr = {}
    for condition, rows in metadata.groupby("condition", sort=False):
        condition_expr[condition] = gene_sample[rows["geo_accession"].tolist()].median(axis=1)
    expr = pd.DataFrame(condition_expr)
    # The GEO record contains 269 profiles and 102 unique values in its explicit
    # `condition:` field.  We use those auditable metadata values rather than
    # forcing the 104-condition count used by the original study's design summary.
    if expr.shape[1] != 102:
        raise ValueError(f"Expected 102 unique GEO condition descriptions, observed {expr.shape[1]}")

    categories = pd.read_excel(folder / "All_genes_and_their_categories.xls", header=2)
    essential = set(
        categories.loc[
            categories["FuncName2"].astype(str).str.casefold().eq("essential genes"), "BSU_number"
        ].dropna().astype(str)
    )
    annotated_genes = set(categories["BSU_number"].dropna().astype(str))
    gene_names = categories.drop_duplicates("BSU_number").set_index("BSU_number")["SubtiWiki"]

    metrics = calculate_metrics(expr, "BSU_number")
    metrics["label"] = np.select(
        [metrics["BSU_number"].isin(essential), metrics["BSU_number"].isin(annotated_genes - essential)],
        ["essential", "nonessential"],
        default=None,
    )
    metrics["gene_name"] = metrics["BSU_number"].map(gene_names)
    metrics["ribosomal"] = metrics["gene_name"].astype(str).str.match(r"^(rpl|rpm|rps)", case=False).astype(int)
    metrics["adjusted_mad"] = abundance_adjust(metrics, "mad")
    metrics["adjusted_ocer"] = abundance_adjust(metrics, "ocer")

    # The historical SubtiWiki workbook is an annotation snapshot, not an
    # experimentally established nonessentiality call.  This additional,
    # deliberately conservative sensitivity analysis uses Koo et al.'s BKE
    # viable deletion collection: discordant genes are excluded.
    bke = pd.read_csv(folder / "BKE_GenomeScale_deletion_library_20260830.tsv", sep="\t", dtype=str)
    bke_targets = set(bke["Locus tag"].dropna().astype(str).str.strip())
    metrics["koo_bke_label"] = np.select(
        [
            metrics["BSU_number"].isin(essential - bke_targets),
            metrics["BSU_number"].isin(bke_targets - essential),
        ],
        ["high_conf_essential", "experimentally_deletable_nonessential"],
        default=None,
    )

    metadata.to_csv(PROC / "gse27219_sample_metadata.tsv", sep="\t", index=False)
    expr.to_csv(PROC / "gse27219_104_condition_gene_expression.tsv.gz", sep="\t", compression="gzip")
    metrics.to_csv(METRICS / "gse27219_bsubtilis_expression_constraint_metrics.tsv", sep="\t", index=False)
    labels_out = metrics[["BSU_number", "gene_name", "label"]].dropna(subset=["label"])
    labels_out.to_csv(ROOT / "04_labels" / "bsubtilis_subtiwiki2013_labels.tsv", sep="\t", index=False)
    return expr, metrics, metadata


def build_comparisons(m3d: pd.DataFrame, m3d_unperturbed: pd.DataFrame, bsub: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for dataset, metrics in [
        ("E. coli M3D Build 6 (all)", m3d),
        ("E. coli M3D Build 6 (no annotated genetic perturbation)", m3d_unperturbed),
        ("B. subtilis GSE27219", bsub),
    ]:
        primary = metrics.loc[metrics["label"].isin(["essential", "nonessential"])].copy()
        for metric in ["median_expr", "mad", "ocer", "adjusted_mad", "adjusted_ocer"]:
            rows.append(comparison(primary, dataset, metric))
        no_ribo = primary.loc[primary["ribosomal"].eq(0)]
        for metric in ["adjusted_mad", "adjusted_ocer"]:
            rows.append(comparison(no_ribo, dataset, metric, "ribosomal_genes_excluded"))

    strict = bsub.loc[bsub["koo_bke_label"].notna()].copy()
    strict["label"] = strict["koo_bke_label"].map({
        "high_conf_essential": "essential",
        "experimentally_deletable_nonessential": "nonessential",
    })
    for metric in ["adjusted_mad", "adjusted_ocer"]:
        rows.append(comparison(strict, "B. subtilis GSE27219", metric, "Koo_BKE_experimental_sensitivity"))

    # Add the already-computed PRECISE estimate to a unified cross-dataset table.
    precise = pd.read_csv(TABLE / "primary_group_comparisons.tsv", sep="\t")
    for metric in ["adjusted_mad", "adjusted_ocer"]:
        row = precise.loc[
            (precise["analysis"] == "all_high_confidence_labels") & (precise["metric"] == metric)
        ].iloc[0].to_dict()
        row["dataset"] = "E. coli PRECISE-1K"
        row["analysis"] = "primary"
        rows.append(row)
    result = pd.DataFrame(rows)
    columns = [
        "dataset", "analysis", "metric", "n_essential", "n_nonessential", "median_essential",
        "median_nonessential", "median_difference_E_minus_NE", "bootstrap_CI_low", "bootstrap_CI_high",
        "cliffs_delta_E_vs_NE", "mannwhitney_U", "p_value",
    ]
    result = result[columns].sort_values(["metric", "dataset", "analysis"])
    result.to_csv(TABLE / "independent_crossplatform_crossspecies_replication.tsv", sep="\t", index=False)
    return result


def make_figure(m3d_unperturbed: pd.DataFrame, bsub: pd.DataFrame, comparison_table: pd.DataFrame) -> None:
    fig, axes = plt.subplots(2, 2, figsize=(8.0, 6.6))
    datasets = [
        ("A", "E. coli M3D (no genetic perturbation)", m3d_unperturbed),
        ("B", "B. subtilis GSE27219 (BKE sensitivity)", bsub.loc[bsub["koo_bke_label"].notna()].assign(
            label=lambda x: x["koo_bke_label"].map({
                "high_conf_essential": "essential",
                "experimentally_deletable_nonessential": "nonessential",
            })
        )),
    ]
    for ax, (letter, title, data) in zip(axes[0], datasets):
        d = data.loc[data["label"].isin(["essential", "nonessential"])]
        vals = [
            d.loc[d["label"] == "essential", "adjusted_mad"].dropna(),
            d.loc[d["label"] == "nonessential", "adjusted_mad"].dropna(),
        ]
        parts = ax.violinplot(vals, positions=[0, 1], showmedians=True, widths=0.82)
        for body, color in zip(parts["bodies"], [COLORS["essential"], COLORS["nonessential"]]):
            body.set_facecolor(color)
            body.set_edgecolor("black")
            body.set_alpha(0.72)
        for key in ["cmedians", "cmins", "cmaxes", "cbars"]:
            parts[key].set_color("black")
            parts[key].set_linewidth(0.8)
        ax.set_xticks([0, 1], [f"Core-essential\n(n={len(vals[0])})", f"Nonessential\n(n={len(vals[1])})"])
        ax.tick_params(axis="x", labelsize=8)
        ax.set_ylabel("Abundance-adjusted MAD residual")
        ax.set_title(f"{letter}  {title}", loc="left", fontweight="bold")
        ax.axhline(0, color="0.55", lw=0.7, ls="--")

    for ax, metric, letter, label in [
        (axes[1, 0], "adjusted_mad", "C", "Adjusted MAD"),
        (axes[1, 1], "adjusted_ocer", "D", "Adjusted OCER"),
    ]:
        d = comparison_table.loc[
            (comparison_table["analysis"] == "primary") & (comparison_table["metric"] == metric)
        ].copy()
        order = [
            "E. coli PRECISE-1K",
            "E. coli M3D Build 6 (no annotated genetic perturbation)",
            "E. coli M3D Build 6 (all)",
            "B. subtilis GSE27219",
        ]
        d["order"] = d["dataset"].map({name: i for i, name in enumerate(order)})
        d = d.sort_values("order")
        y = np.arange(len(d))
        ax.scatter(d["cliffs_delta_E_vs_NE"], y, s=48, color="#6A3D9A", zorder=3)
        ax.axvline(0, color="0.45", lw=0.8, ls="--")
        short = {
            "E. coli PRECISE-1K": "PRECISE-1K",
            "E. coli M3D Build 6 (no annotated genetic perturbation)": "M3D no-genetic subset",
            "E. coli M3D Build 6 (all)": "M3D all",
            "B. subtilis GSE27219": "B. subtilis",
        }
        ax.set_yticks(y, [short[x] for x in d["dataset"]])
        ax.invert_yaxis()
        ax.set_xlabel("Cliff's delta (essential vs nonessential)")
        ax.set_title(f"{letter}  {label} effect size", loc="left", fontweight="bold")
        ax.set_xlim(-0.62, 0.20)
        for yi, (_, row) in zip(y, d.iterrows()):
            p_value = row["p_value"]
            p_text = f"P={p_value:.2g}" if p_value >= 1e-3 else f"P={p_value:.1e}"
            ax.text(row["cliffs_delta_E_vs_NE"] + 0.025, yi, p_text, va="center", fontsize=7)

    fig.suptitle("Independent platform and cross-species replication", fontsize=12, fontweight="bold")
    fig.tight_layout(rect=[0, 0, 1, 0.96])
    base = "FigureS8_independent_crossplatform_crossspecies_replication"
    fig.savefig(FIG / f"{base}.png", dpi=400, bbox_inches="tight")
    fig.savefig(FIG / f"{base}.pdf", bbox_inches="tight")
    fig.savefig(FIG1200 / f"{base}_1200dpi.tiff", dpi=1200, bbox_inches="tight", pil_kwargs={"compression": "tiff_lzw"})
    fig.savefig(FIG1200 / f"{base}_vector.pdf", bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    m3d_expr, m3d_metrics, m3d_unperturbed_expr, m3d_unperturbed_metrics = parse_m3d()
    bsub_expr, bsub_metrics, bsub_meta = parse_bsubtilis()
    comparisons = build_comparisons(m3d_metrics, m3d_unperturbed_metrics, bsub_metrics)
    make_figure(m3d_unperturbed_metrics, bsub_metrics, comparisons)
    summary = {
        "seed": SEED,
        "m3d": {
            "genes": int(m3d_expr.shape[0]),
            "experiments_all": int(m3d_expr.shape[1]),
            "experiments_without_annotated_genetic_perturbation": int(m3d_unperturbed_expr.shape[1]),
        },
        "bsubtilis": {
            "genes": int(bsub_expr.shape[0]),
            "samples": int(len(bsub_meta)),
            "condition_descriptions": int(bsub_expr.shape[1]),
        },
        "outputs": {
            "comparison_table": "10_tables/independent_crossplatform_crossspecies_replication.tsv",
            "figure": "09_figures/FigureS8_independent_crossplatform_crossspecies_replication.pdf",
        },
    }
    (LOG / "21_independent_crossspecies_replication.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
