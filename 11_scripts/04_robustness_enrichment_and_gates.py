#!/usr/bin/env python3
"""Robustness checks, functional enrichment, and explicit decision gates."""

from pathlib import Path
import json
import importlib.util

import numpy as np
import pandas as pd
from scipy.stats import fisher_exact, mannwhitneyu, spearmanr
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import RidgeCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import OneHotEncoder, SplineTransformer, StandardScaler
import matplotlib.pyplot as plt
import seaborn as sns
import statsmodels.formula.api as smf


ROOT = Path(__file__).resolve().parents[1]
METRIC = ROOT / "06_metrics"
MODEL = ROOT / "07_models"
VALID = ROOT / "08_validation"
FIG = ROOT / "09_figures"
TABLE = ROOT / "10_tables"
LOG = ROOT / "12_logs"

for p in [MODEL, FIG, TABLE, LOG]:
    p.mkdir(exist_ok=True)


def bh(pvalues):
    p = np.asarray(pvalues, float)
    order = np.argsort(p)
    ranked = p[order]
    adjusted = np.minimum.accumulate((ranked * len(p) / np.arange(1, len(p) + 1))[::-1])[::-1]
    out = np.empty_like(adjusted)
    out[order] = np.minimum(adjusted, 1)
    return out


def spline_residual(d, metric):
    ok = d[["median_expr", metric]].notna().all(axis=1)
    pipe = make_pipeline(
        SplineTransformer(n_knots=8, degree=3, include_bias=False),
        StandardScaler(),
        RidgeCV(alphas=np.logspace(-4, 4, 81)),
    )
    y = np.log1p(d.loc[ok, metric].to_numpy())
    pipe.fit(d.loc[ok, ["median_expr"]], y)
    out = pd.Series(np.nan, index=d.index)
    out.loc[ok] = y - pipe.predict(d.loc[ok, ["median_expr"]])
    return out


def alternative_metric_checks(primary):
    d = primary.copy()
    for metric in ["iqr", "ocer_q90_q10"]:
        d[f"adjusted_{metric}"] = spline_residual(d, metric)
    rows = []
    for metric in ["iqr", "ocer_q90_q10", "adjusted_iqr", "adjusted_ocer_q90_q10"]:
        e = d.loc[d.label_main.eq("core_essential"), metric].dropna()
        n = d.loc[d.label_main.eq("high_conf_nonessential"), metric].dropna()
        rows.append({
            "metric": metric,
            "n_essential": len(e),
            "n_nonessential": len(n),
            "median_essential": e.median(),
            "median_nonessential": n.median(),
            "median_difference_E_minus_NE": e.median() - n.median(),
            "mann_whitney_p": mannwhitneyu(e, n, alternative="two-sided").pvalue,
        })
    out = pd.DataFrame(rows)
    out["fdr_bh"] = bh(out.mann_whitney_p)
    return d, out


def functional_enrichment(primary):
    d = primary[primary.label_main.isin(["core_essential", "high_conf_nonessential"])].copy()
    d["lowest_constraint_decile"] = d.adjusted_mad <= d.adjusted_mad.quantile(0.10)
    rows = []
    # Essentiality enrichment in the most constrained decile.
    for label, mask in [("core essential genes", d.label_main.eq("core_essential"))]:
        a = int((d.lowest_constraint_decile & mask).sum())
        b = int((d.lowest_constraint_decile & ~mask).sum())
        c = int((~d.lowest_constraint_decile & mask).sum())
        e = int((~d.lowest_constraint_decile & ~mask).sum())
        odds, p = fisher_exact([[a, b], [c, e]])
        rows.append({"analysis": "lowest adjusted-MAD decile", "category": label,
                     "inside_category": a, "inside_other": b, "outside_category": c,
                     "outside_other": e, "odds_ratio": odds, "p_value": p})
    # COG enrichment in the most constrained decile.
    for cog in sorted(d.COG.fillna("No COG annotation").unique()):
        mask = d.COG.fillna("No COG annotation").eq(cog)
        a = int((d.lowest_constraint_decile & mask).sum())
        b = int((d.lowest_constraint_decile & ~mask).sum())
        c = int((~d.lowest_constraint_decile & mask).sum())
        e = int((~d.lowest_constraint_decile & ~mask).sum())
        odds, p = fisher_exact([[a, b], [c, e]])
        rows.append({"analysis": "lowest adjusted-MAD decile", "category": cog,
                     "inside_category": a, "inside_other": b, "outside_category": c,
                     "outside_other": e, "odds_ratio": odds, "p_value": p})
    out = pd.DataFrame(rows)
    out["fdr_bh"] = bh(out.p_value)
    return out


def subgroup_correlations(path, dataset, outcome):
    d = pd.read_csv(path, sep="\t")
    subsets = {
        "all genes": d,
        "ribosomal genes excluded": d[~d.ribosomal.fillna(False).astype(bool)],
        "core essential genes only": d[d.label_main.eq("core_essential")],
        "high-confidence nonessential genes only": d[d.label_main.eq("high_conf_nonessential")],
    }
    rows = []
    for subset, s in subsets.items():
        for predictor in ["median_expr", "adjusted_mad", "adjusted_ocer", "adjusted_transition_amplitude"]:
            z = s[[outcome, predictor]].dropna()
            if len(z) < 20:
                continue
            rho, p = spearmanr(z[outcome], z[predictor])
            rows.append({"dataset": dataset, "outcome": outcome, "subset": subset,
                         "predictor": predictor, "n": len(z), "spearman_rho": rho, "p_value": p})
    return pd.DataFrame(rows)


def clustered_regressions(path, dataset, outcome):
    d = pd.read_csv(path, sep="\t")
    d["log_gene_length"] = np.log1p(d.gene_length)
    d["ribosomal"] = d.ribosomal.fillna(False).astype(int)
    d["COG"] = d.COG.fillna("No COG annotation")
    d["operon"] = d.operon.fillna(d.b_number)
    specs = {
        "baseline": f"{outcome} ~ median_expr + log_gene_length + ribosomal + C(COG)",
        "baseline_plus_adjusted_MAD": f"{outcome} ~ median_expr + adjusted_mad + log_gene_length + ribosomal + C(COG)",
        "baseline_plus_adjusted_OCER": f"{outcome} ~ median_expr + adjusted_ocer + log_gene_length + ribosomal + C(COG)",
        "full_constraint_model": f"{outcome} ~ median_expr + adjusted_mad + adjusted_ocer + adjusted_transition_amplitude + log_gene_length + ribosomal + C(COG)",
    }
    rows = []
    for name, formula in specs.items():
        cols = [outcome, "median_expr", "log_gene_length", "ribosomal", "COG", "operon"]
        for c in ["adjusted_mad", "adjusted_ocer", "adjusted_transition_amplitude"]:
            if c in formula:
                cols.append(c)
        s = d[cols].dropna().copy()
        fit = smf.ols(formula, data=s).fit(cov_type="cluster", cov_kwds={"groups": s.operon})
        for term in ["median_expr", "adjusted_mad", "adjusted_ocer", "adjusted_transition_amplitude"]:
            if term in fit.params:
                rows.append({"dataset": dataset, "outcome": outcome, "model": name, "term": term,
                             "n": int(fit.nobs), "coefficient": fit.params[term],
                             "standard_error": fit.bse[term], "p_value": fit.pvalues[term],
                             "ci_low": fit.conf_int().loc[term, 0], "ci_high": fit.conf_int().loc[term, 1],
                             "r_squared": fit.rsquared, "adjusted_r_squared": fit.rsquared_adj})
    return pd.DataFrame(rows)


def make_gate_table(primary_group, match_summary, mv, growth, corr, cv, lopo):
    getp = lambda metric: primary_group.loc[primary_group.metric.eq(metric)].iloc[0]
    rows = []
    for metric in ["adjusted_mad", "adjusted_ocer"]:
        r = getp(metric)
        m = match_summary.loc[match_summary.metric.eq(metric)].iloc[0]
        mod = mv[mv.outcome.eq(metric)].iloc[0]
        passed = (r.median_difference_E_minus_NE < 0 and r.bootstrap_CI_high < 0 and r.p_value < .05
                  and m.fraction_effect_below_zero >= .90 and mod.coefficient < 0 and mod.p_value < .05)
        rows.append({"gate": "A: essential genes retain narrower cross-condition variation after adjustment",
                     "evidence_component": metric, "decision": "PASS" if passed else "FAIL",
                     "plain_reason": f"E-NE median difference={r.median_difference_E_minus_NE:.4f}; bootstrap 95% CI [{r.bootstrap_CI_low:.4f}, {r.bootstrap_CI_high:.4f}]; matched negative fraction={m.fraction_effect_below_zero:.3f}; multivariable beta={mod.coefficient:.4f}."})
    for nutrient in ["Nitrogen limitation", "Sulfur limitation"]:
        r = growth[(growth.analysis.eq(nutrient)) & (growth.metric.eq("adjusted_amplitude"))].iloc[0]
        passed = r.median_difference_E_minus_NE < 0 and r.bootstrap_CI_high < 0 and r.fdr_bh < .05
        rows.append({"gate": "B: phase-transition constraint is visible under nutrient stress",
                     "evidence_component": nutrient, "decision": "PASS" if passed else "FAIL",
                     "plain_reason": f"E-NE median difference={r.median_difference_E_minus_NE:.4f}; bootstrap 95% CI [{r.bootstrap_CI_low:.4f}, {r.bootstrap_CI_high:.4f}]; FDR={r.fdr_bh:.3g}."})
    for dataset, outcome in [("Silvis2021", "silvis_induced_loss"), ("Hawkins2020", "hawkins_strong_loss")]:
        cs = corr[(corr.dataset.eq(dataset)) & (corr.outcome.eq(outcome)) & corr.predictor.isin(["adjusted_mad", "adjusted_ocer"])]
        vs = cv[(cv.dataset.eq(dataset)) & cv.outcome.eq(outcome) & cv.metric.eq("delta_r2_full_minus_baseline")].iloc[0]
        passed = (len(cs) == 2 and (cs.fdr_bh < .05).all() and (cs.spearman_rho < 0).all()
                  and vs["median"] > 0 and vs.fraction_positive >= .80)
        rows.append({"gate": "C: expression constraints add predictive information for CRISPRi fitness loss",
                     "evidence_component": dataset, "decision": "PASS" if passed else "FAIL",
                     "plain_reason": f"adjusted metric rhos={', '.join(f'{x:.3f}' for x in cs.spearman_rho)}; median cross-validated delta R2={vs['median']:.4f}; positive splits={vs.fraction_positive:.3f}."})
    # Leave-one-project-out is a project-level robustness statement, not a separate gate.
    for metric in ["mad", "ocer"]:
        s = lopo[lopo.metric.eq(metric)]
        rows.append({"gate": "Robustness: no single PRECISE project drives the raw group difference",
                     "evidence_component": metric, "decision": "PASS" if (s.median_difference_E_minus_NE < 0).all() else "FAIL",
                     "plain_reason": f"negative in {(s.median_difference_E_minus_NE < 0).sum()}/{len(s)} leave-one-project-out runs; range [{s.median_difference_E_minus_NE.min():.4f}, {s.median_difference_E_minus_NE.max():.4f}]."})
    return pd.DataFrame(rows)


def figure_enrichment(enrich, subgroup):
    sns.set_theme(style="whitegrid", context="talk")
    e = enrich[(enrich.category.ne("core essential genes")) & (enrich.fdr_bh < .05)].copy()
    e = e[np.isfinite(e.odds_ratio) & (e.odds_ratio > 0)]
    e = e.sort_values("odds_ratio").tail(10)
    fig, axes = plt.subplots(1, 2, figsize=(18, 7), gridspec_kw={"width_ratios": [1.45, 1]})
    axes[0].barh(e.category, np.log2(e.odds_ratio), color="#4472C4")
    axes[0].axvline(0, color="black", lw=1)
    axes[0].set_xlabel("log2 odds ratio in lowest adjusted-MAD decile")
    axes[0].set_title("Functional enrichment among most constrained genes", fontsize=14)
    s = subgroup[(subgroup.subset.eq("ribosomal genes excluded")) & subgroup.predictor.isin(["adjusted_mad", "adjusted_ocer"])]
    sns.barplot(data=s, x="spearman_rho", y="dataset", hue="predictor", ax=axes[1], palette=["#ED7D31", "#70AD47"])
    axes[1].axvline(0, color="black", lw=1)
    axes[1].set_title("CRISPRi validation after excluding ribosomal genes", fontsize=14)
    axes[1].set_xlabel("Spearman rho with fitness loss")
    axes[1].set_ylabel("")
    fig.tight_layout()
    fig.savefig(FIG / "Figure6_robustness_and_enrichment.png", dpi=240, bbox_inches="tight")
    fig.savefig(FIG / "Figure6_robustness_and_enrichment.pdf", bbox_inches="tight")
    plt.close(fig)


def main():
    primary = pd.read_csv(METRIC / "primary_expression_metrics.tsv", sep="\t")
    primary_alt, alternative = alternative_metric_checks(primary)
    enrichment = functional_enrichment(primary)
    subgroup = pd.concat([
        subgroup_correlations(VALID / "Hawkins2020_with_expression_constraints.tsv", "Hawkins2020", "hawkins_strong_loss"),
        subgroup_correlations(VALID / "Silvis2021_with_expression_constraints.tsv", "Silvis2021", "silvis_induced_loss"),
    ], ignore_index=True)
    subgroup["fdr_bh"] = subgroup.groupby(["dataset", "subset"])["p_value"].transform(lambda x: bh(x))
    regressions = pd.concat([
        clustered_regressions(VALID / "Hawkins2020_with_expression_constraints.tsv", "Hawkins2020", "hawkins_strong_loss"),
        clustered_regressions(VALID / "Silvis2021_with_expression_constraints.tsv", "Silvis2021", "silvis_induced_loss"),
    ], ignore_index=True)
    # Repeat the prediction test without ribosomal genes. Ribosomal genes are a
    # biologically special, highly expressed class and can dominate global trends.
    spec = importlib.util.spec_from_file_location("crispri_module", ROOT / "11_scripts/03_crispri_validation.py")
    crispri_module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(crispri_module)
    h_all = pd.read_csv(VALID / "Hawkins2020_with_expression_constraints.tsv", sep="\t")
    s_all = pd.read_csv(VALID / "Silvis2021_with_expression_constraints.tsv", sep="\t")
    h_nr = h_all[~h_all.ribosomal.fillna(False).astype(bool)].copy()
    s_nr = s_all[~s_all.ribosomal.fillna(False).astype(bool)].copy()
    cv_nr = pd.concat([
        crispri_module.repeated_grouped_prediction(h_nr, "Hawkins2020_nonribosomal", "hawkins_strong_loss"),
        crispri_module.repeated_grouped_prediction(s_nr, "Silvis2021_nonribosomal", "silvis_induced_loss"),
    ], ignore_index=True)
    cv_nr_summary = crispri_module.summarize_prediction(cv_nr)
    primary_group = pd.read_csv(TABLE / "primary_group_comparisons.tsv", sep="\t")
    match_summary = pd.read_csv(TABLE / "expression_matching_summary.tsv", sep="\t")
    mv = pd.read_csv(MODEL / "multivariable_clustered_models.tsv", sep="\t")
    growth = pd.read_csv(TABLE / "growth_phase_group_comparisons.tsv", sep="\t")
    corr = pd.read_csv(TABLE / "crispri_constraint_correlations.tsv", sep="\t")
    cv = pd.read_csv(TABLE / "crispri_grouped_cv_summary.tsv", sep="\t")
    lopo = pd.read_csv(MODEL / "leave_one_project_out.tsv", sep="\t")
    gates = make_gate_table(primary_group, match_summary, mv, growth, corr, cv, lopo)

    primary_alt.to_csv(METRIC / "primary_expression_metrics_with_alternatives.tsv", sep="\t", index=False)
    alternative.to_csv(TABLE / "alternative_variability_metrics.tsv", sep="\t", index=False)
    enrichment.to_csv(TABLE / "functional_enrichment_low_constraint_decile.tsv", sep="\t", index=False)
    subgroup.to_csv(TABLE / "crispri_subgroup_correlations.tsv", sep="\t", index=False)
    regressions.to_csv(MODEL / "crispri_clustered_regressions.tsv", sep="\t", index=False)
    cv_nr.to_csv(MODEL / "crispri_nonribosomal_grouped_cv_200_splits.tsv", sep="\t", index=False)
    cv_nr_summary.to_csv(TABLE / "crispri_nonribosomal_grouped_cv_summary.tsv", sep="\t", index=False)
    gates.to_csv(TABLE / "go_no_go_decision_gates.tsv", sep="\t", index=False)
    figure_enrichment(enrichment, subgroup)

    summary = {
        "alternative_metrics_all_negative": bool((alternative.median_difference_E_minus_NE < 0).all()),
        "leave_one_project_out_negative_mad": int((lopo[lopo.metric.eq("mad")].median_difference_E_minus_NE < 0).sum()),
        "leave_one_project_out_negative_ocer": int((lopo[lopo.metric.eq("ocer")].median_difference_E_minus_NE < 0).sum()),
        "decision_counts": gates.decision.value_counts().to_dict(),
    }
    (LOG / "robustness_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (LOG / "robustness_analysis_run.log").write_text(
        "ALTERNATIVE METRICS\n" + alternative.to_string(index=False) +
        "\n\nDECISION GATES\n" + gates.to_string(index=False) +
        "\n\nTOP ENRICHMENTS\n" + enrichment.sort_values("p_value").head(12).to_string(index=False) + "\n",
        encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print("\nDECISION GATES")
    print(gates.to_string(index=False))
    print("\nCLUSTERED CRISPRI REGRESSIONS (constraint terms)")
    print(regressions[regressions.term.str.startswith("adjusted")].to_string(index=False))


if __name__ == "__main__":
    main()
