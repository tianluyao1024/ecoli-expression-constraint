from __future__ import annotations

import json
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import RidgeCV
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "01_raw_data/crispri"
PROC = ROOT / "05_processed"
METRICS = ROOT / "06_metrics"
MODELS = ROOT / "07_models"
VALID = ROOT / "08_validation"
TABLE = ROOT / "10_tables"
FIG = ROOT / "09_figures"
LOGS = ROOT / "12_logs"
for d in [PROC, METRICS, MODELS, VALID, TABLE, FIG, LOGS]:
    d.mkdir(parents=True, exist_ok=True)

RNG = np.random.default_rng(2026)
sns.set_theme(style="whitegrid", context="paper")


def build_hawkins_endpoint() -> tuple[pd.DataFrame, pd.DataFrame]:
    path = RAW / "Hawkins2020_TableS3_fitness.xlsx"
    guides = pd.read_excel(path, sheet_name="relative fitness (eco data)")
    guides = guides.rename(columns={
        "locus_tag": "b_number",
        "relative fitness (mean)": "relative_fitness",
        "relative fitness (stddev)": "relative_fitness_sd",
        "relative fitness (predicted)": "activity_proxy_raw",
    })
    for c in ["relative_fitness", "relative_fitness_sd", "activity_proxy_raw"]:
        guides[c] = pd.to_numeric(guides[c], errors="coerce")
    guides = guides[
        guides["b_number"].astype(str).str.match(r"^b\d{4}$")
        & guides["relative_fitness"].notna()
        & guides["activity_proxy_raw"].notna()
        & guides["family_retained"].fillna(False).astype(bool)
    ].copy()
    # The source column is labelled "predicted relative fitness", but it is the
    # guide-efficacy/activity proxy: higher values correspond to stronger CRISPRi
    # and are negatively correlated with observed cellular relative fitness.
    guides["activity_proxy"] = guides["activity_proxy_raw"].clip(0, 1)
    guides.to_csv(PROC / "Hawkins2020_ecoli_guides_clean.tsv.gz", sep="\t", index=False, compression="gzip")

    rows = []
    for b, sub in guides.groupby("b_number"):
        weak = sub.loc[sub["activity_proxy"] <= 0.30, "relative_fitness"].to_numpy()
        strong = sub.loc[sub["activity_proxy"] >= 0.80, "relative_fitness"].to_numpy()
        if len(sub) < 20 or len(weak) < 3 or len(strong) < 3 or sub["activity_proxy"].max() - sub["activity_proxy"].min() < 0.5:
            continue
        slope, intercept, r, p, se = stats.linregress(sub["activity_proxy"], sub["relative_fitness"])
        bins = pd.cut(sub["activity_proxy"], bins=np.linspace(0, 1, 11), include_lowest=True)
        curve = sub.groupby(bins, observed=True).agg(activity=("activity_proxy", "median"), fitness=("relative_fitness", "median")).dropna()
        auc_loss = np.trapezoid(1 - curve["fitness"], curve["activity"]) if len(curve) >= 3 else np.nan
        rows.append({
            "b_number": b,
            "gene_name_hawkins": sub["gene"].dropna().astype(str).mode().iat[0] if sub["gene"].notna().any() else "",
            "n_guides": len(sub),
            "n_weak_guides": len(weak),
            "n_strong_guides": len(strong),
            "activity_range": sub["activity_proxy"].max() - sub["activity_proxy"].min(),
            "fitness_weak_median": np.median(weak),
            "fitness_strong_median": np.median(strong),
            "hawkins_strong_loss": np.median(weak) - np.median(strong),
            "hawkins_slope_sensitivity": -slope,
            "hawkins_slope_r": r,
            "hawkins_slope_p": p,
            "hawkins_auc_loss": auc_loss,
        })
    endpoint = pd.DataFrame(rows)
    endpoint.to_csv(METRICS / "Hawkins2020_gene_dosage_sensitivity.tsv", sep="\t", index=False)
    return guides, endpoint


def build_silvis_endpoint(mapping: pd.DataFrame) -> pd.DataFrame:
    path = RAW / "PMC8510551/mbio.02561-21-st002.xlsx"
    d = pd.read_excel(path, sheet_name="Pooled growth")
    d = d.rename(columns={"Gene": "gene_name", "Spacer.ID": "spacer_id", "RF.mean_u": "rf_uninduced", "RF.mean_i": "rf_induced"})
    for c in ["rf_uninduced", "rf_induced"]:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    name_map = mapping.dropna(subset=["gene_name"]).drop_duplicates("gene_name").set_index("gene_name")["b_number"]
    d["b_number"] = d["gene_name"].map(name_map)
    d["silvis_induced_loss"] = 1 - d["rf_induced"]
    d["silvis_induction_specific_loss"] = d["rf_uninduced"] - d["rf_induced"]
    d.to_csv(PROC / "Silvis2021_pooled_growth_clean.tsv", sep="\t", index=False)
    endpoint = d.dropna(subset=["b_number", "rf_induced"]).groupby("b_number", as_index=False).agg(
        gene_name_silvis=("gene_name", "first"),
        n_spacers=("spacer_id", "count"),
        rf_uninduced=("rf_uninduced", "median"),
        rf_induced=("rf_induced", "median"),
        silvis_induced_loss=("silvis_induced_loss", "median"),
        silvis_induction_specific_loss=("silvis_induction_specific_loss", "median"),
    )
    endpoint.to_csv(METRICS / "Silvis2021_gene_dosage_sensitivity.tsv", sep="\t", index=False)
    return endpoint


def correlation_table(data: pd.DataFrame, dataset: str, outcomes: list[str], predictors: list[str]) -> pd.DataFrame:
    rows = []
    for outcome in outcomes:
        for predictor in predictors:
            d = data[[outcome, predictor]].dropna()
            rho, p = stats.spearmanr(d[predictor], d[outcome])
            rows.append({"dataset": dataset, "outcome": outcome, "predictor": predictor, "n": len(d), "spearman_rho": rho, "p_value": p})
    result = pd.DataFrame(rows)
    result["fdr_bh"] = stats.false_discovery_control(result["p_value"].to_numpy(), method="bh")
    return result


def ridge_pipeline(numeric_features: list[str], categorical_features: list[str]) -> Pipeline:
    pre = ColumnTransformer([
        ("num", Pipeline([("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), numeric_features),
        ("cat", Pipeline([("impute", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), categorical_features),
    ])
    return Pipeline([("pre", pre), ("ridge", RidgeCV(alphas=np.logspace(-3, 3, 31)))])


def repeated_grouped_prediction(data: pd.DataFrame, dataset: str, outcome: str, n_splits: int = 200) -> pd.DataFrame:
    baseline_num = ["median_expr", "log_gene_length", "ribosomal"]
    full_num = baseline_num + ["adjusted_mad", "adjusted_ocer", "transition_amplitude_24h"]
    categorical = ["COG"]
    required = list(dict.fromkeys([outcome, "operon", "b_number"] + full_num + categorical))
    d = data[required].replace([np.inf, -np.inf], np.nan).dropna(subset=[outcome, "b_number"]).copy()
    d["COG"] = d["COG"].fillna("No COG annotation")
    d["operon"] = d["operon"].fillna(d["b_number"].map(lambda x: f"singleton_{x}"))
    d = d.dropna(subset=["adjusted_mad", "adjusted_ocer", "transition_amplitude_24h", "median_expr", "log_gene_length", "ribosomal"])
    splitter = GroupShuffleSplit(n_splits=n_splits, test_size=0.20, random_state=2026)
    rows = []
    for split_id, (train, test) in enumerate(splitter.split(d, groups=d["operon"]), 1):
        y_train = d.iloc[train][outcome]
        y_test = d.iloc[test][outcome]
        result = {"dataset": dataset, "outcome": outcome, "split": split_id, "n_train": len(train), "n_test": len(test)}
        for model_name, num in [("baseline", baseline_num), ("full", full_num)]:
            model = ridge_pipeline(num, categorical)
            features = num + categorical
            model.fit(d.iloc[train][features], y_train)
            pred = model.predict(d.iloc[test][features])
            result[f"{model_name}_r2"] = r2_score(y_test, pred)
            result[f"{model_name}_rmse"] = mean_squared_error(y_test, pred) ** 0.5
            result[f"{model_name}_mae"] = mean_absolute_error(y_test, pred)
            result[f"{model_name}_spearman"] = stats.spearmanr(y_test, pred).statistic
        result["delta_r2_full_minus_baseline"] = result["full_r2"] - result["baseline_r2"]
        result["delta_rmse_baseline_minus_full"] = result["baseline_rmse"] - result["full_rmse"]
        result["delta_mae_baseline_minus_full"] = result["baseline_mae"] - result["full_mae"]
        result["delta_spearman_full_minus_baseline"] = result["full_spearman"] - result["baseline_spearman"]
        rows.append(result)
    return pd.DataFrame(rows)


def summarize_prediction(cv: pd.DataFrame) -> pd.DataFrame:
    metrics = [
        "baseline_r2", "full_r2", "delta_r2_full_minus_baseline",
        "baseline_rmse", "full_rmse", "delta_rmse_baseline_minus_full",
        "baseline_mae", "full_mae", "delta_mae_baseline_minus_full",
        "baseline_spearman", "full_spearman", "delta_spearman_full_minus_baseline",
    ]
    rows = []
    for (dataset, outcome), sub in cv.groupby(["dataset", "outcome"]):
        for metric in metrics:
            values = sub[metric].dropna().to_numpy()
            rows.append({
                "dataset": dataset,
                "outcome": outcome,
                "metric": metric,
                "n_splits": len(values),
                "median": np.median(values),
                "q025": np.quantile(values, 0.025),
                "q975": np.quantile(values, 0.975),
                "fraction_positive": np.mean(values > 0),
            })
    return pd.DataFrame(rows)


def main() -> None:
    mapping = pd.read_csv(ROOT / "03_mapping/gene_mapping.tsv", sep="\t")
    primary = pd.read_csv(ROOT / "06_metrics/primary_expression_metrics.tsv", sep="\t")
    phase = pd.read_csv(ROOT / "06_metrics/GSE226643_transition_metrics.tsv", sep="\t")
    phase_keep = ["b_number", "transition_amplitude_24h", "adjusted_transition_amplitude"]
    features = primary.merge(phase[phase_keep], on="b_number", how="left", validate="one_to_one")
    features["log_gene_length"] = np.log1p(features["gene_length"])

    guides, hawkins = build_hawkins_endpoint()
    silvis = build_silvis_endpoint(mapping)
    hawkins_full = hawkins.merge(features, on="b_number", how="left", validate="one_to_one")
    silvis_full = silvis.merge(features, on="b_number", how="left", validate="one_to_one")
    hawkins_full.to_csv(VALID / "Hawkins2020_with_expression_constraints.tsv", sep="\t", index=False)
    silvis_full.to_csv(VALID / "Silvis2021_with_expression_constraints.tsv", sep="\t", index=False)

    predictors = ["median_expr", "mad", "ocer", "adjusted_mad", "adjusted_ocer", "transition_amplitude_24h", "adjusted_transition_amplitude"]
    corr_h = correlation_table(hawkins_full, "Hawkins2020", ["hawkins_strong_loss", "hawkins_slope_sensitivity", "hawkins_auc_loss"], predictors)
    corr_s = correlation_table(silvis_full, "Silvis2021", ["silvis_induced_loss", "silvis_induction_specific_loss"], predictors)
    correlations = pd.concat([corr_h, corr_s], ignore_index=True)
    correlations.to_csv(TABLE / "crispri_constraint_correlations.tsv", sep="\t", index=False)

    cv_h = repeated_grouped_prediction(hawkins_full, "Hawkins2020", "hawkins_strong_loss")
    cv_s = repeated_grouped_prediction(silvis_full, "Silvis2021", "silvis_induced_loss")
    cv = pd.concat([cv_h, cv_s], ignore_index=True)
    cv.to_csv(MODELS / "crispri_grouped_cv_200_splits.tsv", sep="\t", index=False)
    cv_summary = summarize_prediction(cv)
    cv_summary.to_csv(TABLE / "crispri_grouped_cv_summary.tsv", sep="\t", index=False)

    fig, axes = plt.subplots(2, 2, figsize=(11, 8.5))
    sns.regplot(data=hawkins_full, x="adjusted_mad", y="hawkins_strong_loss", scatter_kws={"s": 18, "alpha": 0.55}, line_kws={"color": "black"}, ax=axes[0, 0])
    rho_h = stats.spearmanr(hawkins_full["adjusted_mad"], hawkins_full["hawkins_strong_loss"], nan_policy="omit").statistic
    axes[0, 0].set_title(f"A  Hawkins: adjusted MAD vs strong-guide loss\nSpearman ρ={rho_h:.3f}")
    sns.regplot(data=silvis_full, x="adjusted_mad", y="silvis_induced_loss", scatter_kws={"s": 18, "alpha": 0.55, "color": "#009E73"}, line_kws={"color": "black"}, ax=axes[0, 1])
    rho_s = stats.spearmanr(silvis_full["adjusted_mad"], silvis_full["silvis_induced_loss"], nan_policy="omit").statistic
    axes[0, 1].set_title(f"B  Silvis: adjusted MAD vs induced loss\nSpearman ρ={rho_s:.3f}")
    sns.histplot(cv_h["delta_r2_full_minus_baseline"], bins=35, color="#E69F00", ax=axes[1, 0])
    axes[1, 0].axvline(0, color="black", ls="--", lw=1)
    axes[1, 0].set_title("C  Hawkins grouped CV: ΔR²")
    sns.histplot(cv_s["delta_r2_full_minus_baseline"], bins=35, color="#56B4E9", ax=axes[1, 1])
    axes[1, 1].axvline(0, color="black", ls="--", lw=1)
    axes[1, 1].set_title("D  Silvis grouped CV: ΔR²")
    fig.tight_layout()
    fig.savefig(FIG / "Figure5_crispri_external_validation.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG / "Figure5_crispri_external_validation.pdf", bbox_inches="tight")
    plt.close(fig)

    summary = {
        "hawkins_guides_after_qc": int(len(guides)),
        "hawkins_genes_with_robust_endpoint": int(len(hawkins)),
        "hawkins_genes_merged_with_expression": int(hawkins_full["median_expr"].notna().sum()),
        "silvis_gene_rows": int(len(silvis)),
        "silvis_genes_merged_with_expression": int(silvis_full["median_expr"].notna().sum()),
    }
    (LOGS / "crispri_validation_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("\nPRIMARY CORRELATIONS")
    print(correlations[
        ((correlations["dataset"] == "Hawkins2020") & (correlations["outcome"] == "hawkins_strong_loss"))
        | ((correlations["dataset"] == "Silvis2021") & (correlations["outcome"] == "silvis_induced_loss"))
    ].to_string(index=False))
    print("\nGROUPED CV SUMMARY (delta metrics)")
    print(cv_summary[cv_summary["metric"].str.startswith("delta")].to_string(index=False))


if __name__ == "__main__":
    main()
