from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "01_raw_data/gse226643/raw_data"
PROC = ROOT / "05_processed"
METRICS = ROOT / "06_metrics"
MODELS = ROOT / "07_models"
TABLE = ROOT / "10_tables"
FIG = ROOT / "09_figures"
LOGS = ROOT / "12_logs"
RNG = np.random.default_rng(2026)
sns.set_theme(style="whitegrid", context="paper")
COLORS = {"core_essential": "#D55E00", "high_conf_nonessential": "#0072B2"}


def bootstrap_difference(x: np.ndarray, y: np.ndarray, n_boot: int = 3000) -> tuple[float, float, float]:
    x, y = np.asarray(x, float), np.asarray(y, float)
    observed = float(np.median(x) - np.median(y))
    boot = np.empty(n_boot)
    for i in range(n_boot):
        boot[i] = np.median(RNG.choice(x, len(x), replace=True)) - np.median(RNG.choice(y, len(y), replace=True))
    low, high = np.quantile(boot, [0.025, 0.975])
    return observed, float(low), float(high)


def cliffs_delta(x: np.ndarray, y: np.ndarray) -> float:
    x, y = np.asarray(x, float), np.asarray(y, float)
    ranks = stats.rankdata(np.r_[x, y])[: len(x)].sum()
    u = ranks - len(x) * (len(x) + 1) / 2
    return float(2 * u / (len(x) * len(y)) - 1)


def adjust_for_expression(d: pd.DataFrame, outcome: str, expression: str) -> pd.Series:
    ok = d[[outcome, expression]].notna().all(axis=1)
    x = d.loc[ok, [expression]].to_numpy()
    y = np.log1p(d.loc[ok, outcome].to_numpy())
    model = make_pipeline(
        SplineTransformer(n_knots=7, degree=3, include_bias=False),
        StandardScaler(),
        RidgeCV(alphas=np.logspace(-4, 4, 81)),
    )
    model.fit(x, y)
    result = pd.Series(np.nan, index=d.index, dtype=float)
    result.loc[ok] = y - model.predict(x)
    return result


def main() -> None:
    x = pd.read_csv(RAW / "log_tpm_new.csv", index_col=0)
    meta_all = pd.read_csv(RAW / "stationary_phase_sample_table.csv").rename(columns={"Unnamed: 0": "sample_key"})
    meta = meta_all.set_index("sample_key").loc[x.columns].copy()

    meta["nutrient"] = np.select(
        [meta["condition"].str.startswith("N-"), meta["condition"].str.startswith("S-")],
        ["Nitrogen limitation", "Sulfur limitation"],
        # Unprefixed GlcM9 samples are the carbon-limited arm of the C/N/S
        # starvation experiment, not an unrestricted control condition.
        default="Carbon limitation",
    )
    meta["time_h"] = meta["condition"].str.extract(r"_(\d+)h$")[0].astype(int)
    meta["condition_key"] = meta["nutrient"] + "|" + meta["time_h"].astype(str) + "h"

    condition_vectors = {}
    for key, ids in meta.groupby("condition_key").groups.items():
        condition_vectors[key] = x[list(ids)].median(axis=1)
    condition_median = pd.DataFrame(condition_vectors)
    condition_median.index.name = "b_number"
    condition_median.to_csv(PROC / "GSE226643_condition_median.tsv.gz", sep="\t", compression="gzip")
    meta.reset_index().to_csv(PROC / "GSE226643_metadata_36.tsv", sep="\t", index=False)

    mapping = pd.read_csv(ROOT / "03_mapping/gene_mapping.tsv", sep="\t")
    primary = pd.read_csv(ROOT / "06_metrics/primary_expression_metrics.tsv", sep="\t")
    phase = pd.DataFrame({"b_number": condition_median.index})
    amplitude_long = []
    for nutrient in ["Carbon limitation", "Nitrogen limitation", "Sulfur limitation"]:
        t3 = condition_median[f"{nutrient}|3h"]
        t12 = condition_median[f"{nutrient}|12h"]
        t24 = condition_median[f"{nutrient}|24h"]
        slug = {"Carbon limitation": "carbon", "Nitrogen limitation": "nitrogen", "Sulfur limitation": "sulfur"}[nutrient]
        phase[f"amplitude_12h_{slug}"] = np.abs(t12 - t3).to_numpy()
        phase[f"amplitude_24h_{slug}"] = np.abs(t24 - t3).to_numpy()
        phase[f"signed_change_24h_{slug}"] = (t24 - t3).to_numpy()
        phase[f"median_expr_{slug}"] = condition_median[[f"{nutrient}|{h}h" for h in [3, 4, 6, 8, 12, 24]]].median(axis=1).to_numpy()
        for b in condition_median.index:
            amplitude_long.append({
                "b_number": b,
                "nutrient": nutrient,
                "amplitude_24h": abs(float(t24.loc[b] - t3.loc[b])),
                "signed_change_24h": float(t24.loc[b] - t3.loc[b]),
                "phase_median_expr": float(condition_median.loc[b, [f"{nutrient}|{h}h" for h in [3, 4, 6, 8, 12, 24]]].median()),
            })

    amp_cols = ["amplitude_24h_carbon", "amplitude_24h_nitrogen", "amplitude_24h_sulfur"]
    phase["transition_amplitude_24h"] = phase[amp_cols].median(axis=1)
    phase["transition_amplitude_24h_max"] = phase[amp_cols].max(axis=1)
    phase["phase_median_expr"] = condition_median.median(axis=1).to_numpy()
    phase["adjusted_transition_amplitude"] = adjust_for_expression(phase, "transition_amplitude_24h", "phase_median_expr")
    phase = phase.merge(mapping[["b_number", "gene_name", "label_main", "COG", "operon", "ribosomal"]], on="b_number", how="left")
    phase = phase.merge(primary[["b_number", "median_expr", "adjusted_mad", "adjusted_ocer"]], on="b_number", how="left")
    phase.to_csv(METRICS / "GSE226643_transition_metrics.tsv", sep="\t", index=False)

    amp_long = pd.DataFrame(amplitude_long).merge(
        mapping[["b_number", "gene_name", "label_main", "COG", "operon", "ribosomal"]], on="b_number", how="left"
    )
    amp_long["adjusted_amplitude"] = np.nan
    for nutrient, idx in amp_long.groupby("nutrient").groups.items():
        sub = amp_long.loc[idx].copy()
        amp_long.loc[idx, "adjusted_amplitude"] = adjust_for_expression(sub, "amplitude_24h", "phase_median_expr").to_numpy()
    amp_long.to_csv(METRICS / "GSE226643_transition_metrics_long.tsv", sep="\t", index=False)

    rows = []
    for metric in ["transition_amplitude_24h", "adjusted_transition_amplitude"]:
        d = phase[phase["label_main"].isin(COLORS)].dropna(subset=[metric])
        e = d.loc[d["label_main"] == "core_essential", metric].to_numpy()
        n = d.loc[d["label_main"] == "high_conf_nonessential", metric].to_numpy()
        diff, low, high = bootstrap_difference(e, n)
        _, p = stats.mannwhitneyu(e, n, alternative="two-sided")
        rows.append({
            "analysis": "median_across_three_nutrient_series",
            "metric": metric,
            "n_essential": len(e),
            "n_nonessential": len(n),
            "median_essential": np.median(e),
            "median_nonessential": np.median(n),
            "median_difference_E_minus_NE": diff,
            "bootstrap_CI_low": low,
            "bootstrap_CI_high": high,
            "cliffs_delta_E_vs_NE": cliffs_delta(e, n),
            "p_value": p,
        })
    for nutrient, sub in amp_long.groupby("nutrient"):
        d = sub[sub["label_main"].isin(COLORS)].dropna(subset=["adjusted_amplitude"])
        e = d.loc[d["label_main"] == "core_essential", "adjusted_amplitude"].to_numpy()
        n = d.loc[d["label_main"] == "high_conf_nonessential", "adjusted_amplitude"].to_numpy()
        diff, low, high = bootstrap_difference(e, n)
        _, p = stats.mannwhitneyu(e, n, alternative="two-sided")
        rows.append({
            "analysis": nutrient,
            "metric": "adjusted_amplitude",
            "n_essential": len(e),
            "n_nonessential": len(n),
            "median_essential": np.median(e),
            "median_nonessential": np.median(n),
            "median_difference_E_minus_NE": diff,
            "bootstrap_CI_low": low,
            "bootstrap_CI_high": high,
            "cliffs_delta_E_vs_NE": cliffs_delta(e, n),
            "p_value": p,
        })
    comparisons = pd.DataFrame(rows)
    comparisons["fdr_bh"] = stats.false_discovery_control(comparisons["p_value"].to_numpy(), method="bh")
    comparisons.to_csv(TABLE / "growth_phase_group_comparisons.tsv", sep="\t", index=False)

    import statsmodels.formula.api as smf

    model_data = amp_long[amp_long["label_main"].isin(COLORS)].dropna(subset=["adjusted_amplitude"]).copy()
    model_data["essential"] = (model_data["label_main"] == "core_essential").astype(int)
    repeated = smf.ols("adjusted_amplitude ~ essential * C(nutrient) + ribosomal", data=model_data).fit(
        cov_type="cluster", cov_kwds={"groups": model_data["b_number"]}
    )
    model_terms = pd.DataFrame({
        "term": repeated.params.index,
        "coefficient": repeated.params.values,
        "standard_error": repeated.bse.values,
        "p_value": repeated.pvalues.values,
        "ci_low": repeated.conf_int()[0].values,
        "ci_high": repeated.conf_int()[1].values,
    })
    model_terms.to_csv(MODELS / "growth_phase_repeated_nutrient_model.tsv", sep="\t", index=False)

    relative_rows = []
    for nutrient in ["Carbon limitation", "Nitrogen limitation", "Sulfur limitation"]:
        baseline = condition_median[f"{nutrient}|3h"]
        for h in [3, 4, 6, 8, 12, 24]:
            change = condition_median[f"{nutrient}|{h}h"] - baseline
            frame = pd.DataFrame({"b_number": change.index, "relative_change": change.to_numpy()}).merge(
                mapping[["b_number", "label_main"]], on="b_number", how="left"
            )
            for label in COLORS:
                vals = frame.loc[frame["label_main"] == label, "relative_change"].dropna().to_numpy()
                relative_rows.append({
                    "nutrient": nutrient,
                    "time_h": h,
                    "label_main": label,
                    "median_relative_change": np.median(vals),
                    "q25": np.quantile(vals, 0.25),
                    "q75": np.quantile(vals, 0.75),
                })
    trajectories = pd.DataFrame(relative_rows)
    trajectories.to_csv(TABLE / "growth_phase_group_trajectories.tsv", sep="\t", index=False)

    fig, axes = plt.subplots(1, 4, figsize=(16, 4.2))
    for ax, nutrient in zip(axes[:3], ["Carbon limitation", "Nitrogen limitation", "Sulfur limitation"]):
        sub = trajectories[trajectories["nutrient"] == nutrient]
        for label, color in COLORS.items():
            q = sub[sub["label_main"] == label].sort_values("time_h")
            ax.plot(q["time_h"], q["median_relative_change"], marker="o", color=color, label=label)
            ax.fill_between(q["time_h"], q["q25"], q["q75"], color=color, alpha=0.15)
        ax.axhline(0, color="black", lw=0.7)
        ax.set_title(nutrient)
        ax.set_xlabel("Time (h)")
        ax.set_ylabel("Change from 3 h (log2 TPM)")
    box = phase[phase["label_main"].isin(COLORS)]
    sns.boxplot(data=box, x="label_main", y="adjusted_transition_amplitude", hue="label_main", palette=COLORS, legend=False, showfliers=False, ax=axes[3])
    axes[3].set_title("Adjusted 3 h → 24 h amplitude")
    axes[3].set_xlabel("")
    axes[0].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(FIG / "Figure4_growth_phase_transition.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG / "Figure4_growth_phase_transition.pdf", bbox_inches="tight")
    plt.close(fig)

    summary = {
        "samples": int(x.shape[1]),
        "genes": int(x.shape[0]),
        "nutrient_series": 3,
        "timepoints_per_series": 6,
        "condition_vectors": int(condition_median.shape[1]),
    }
    (LOGS / "growth_phase_analysis_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("\nGROWTH-PHASE COMPARISONS")
    print(comparisons.to_string(index=False))
    print("\nREPEATED NUTRIENT MODEL (essential terms)")
    print(model_terms[model_terms["term"].str.contains("essential")].to_string(index=False))


if __name__ == "__main__":
    main()
