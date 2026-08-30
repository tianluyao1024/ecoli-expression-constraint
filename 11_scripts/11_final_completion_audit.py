#!/usr/bin/env python3
"""Machine-readable completion and sanity audit for the final package."""

from pathlib import Path
import hashlib

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
checks = []


def add(name, condition, detail):
    checks.append({"check": name, "status": "PASS" if bool(condition) else "FAIL", "detail": detail})


def table(path):
    return pd.read_csv(ROOT / path, sep="\t")


expected = [
    "10_tables/independent_essentiality_validation.tsv",
    "07_models/crispri_guide_operon_hierarchical_models.tsv",
    "10_tables/growth_rate_oriC_adjustment_results.tsv",
    "10_tables/condition_proteome_constraint_results.tsv",
    "10_tables/multivariable_conditional_randomization_summary.tsv",
    "10_tables/hierarchical_project_condition_bootstrap_summary.tsv",
    "10_tables/expression_variance_decomposition_results.tsv",
    "10_tables/post_transcriptional_layer_results.tsv",
    "10_tables/network_centrality_results.tsv",
    "10_tables/cross_strain_constraint_validation.tsv",
    "10_tables/direct_human_protein_homology_screen_all_genes.tsv",
    "10_tables/drug_target_bioinformatic_prioritization_proxies.tsv",
    "09_figures/Figure11_remaining_high_priority_extensions.png",
    "09_figures/Figure12_multilayer_mechanism_and_crossstrain.png",
    "09_figures/Figure13_direct_human_homology_and_target_ranking.png",
    "13_report/大肠杆菌必需基因表达约束_穷尽式全生信分析终版报告与执行教程.docx",
]
for rel in expected:
    p = ROOT / rel
    add("file:" + rel, p.exists() and p.stat().st_size > 100, f"bytes={p.stat().st_size if p.exists() else 0}")

d = table("10_tables/independent_essentiality_validation.tsv")
q = d[d.metric.isin(["adjusted_mad", "adjusted_ocer"])]
add("independent_labels_all_negative", len(q) == 8 and q.difference_E_minus_NE.lt(0).all(), f"negative={q.difference_E_minus_NE.lt(0).sum()}/8")

d = table("07_models/crispri_guide_operon_hierarchical_models.tsv")
add("guide_random_intercept", d.fit_type.eq("random_intercept_gene").all(), f"n_guides={int(d.n_guides.max())}; n_genes={int(d.n_genes.max())}")

d = table("10_tables/multivariable_conditional_randomization_summary.tsv")
add("conditional_randomization", d.empirical_two_sided_p.le(1/2001 + 1e-9).all(), f"permutations={int(d.n_permutations.min())}")

d = table("10_tables/hierarchical_project_condition_bootstrap_summary.tsv")
add("hierarchical_bootstrap", d.ci_high.lt(0).all() and d.fraction_negative.eq(1).all(), f"iterations={int(d.n_bootstrap.min())}")

d = table("10_tables/condition_proteome_constraint_results.tsv")
q = d[d.analysis.eq("essential_vs_nonessential")]
add("condition_proteome", len(q) == 2 and q.difference_E_minus_NE.lt(0).all(), "22-condition protein constraints negative")

d = table("10_tables/cross_strain_constraint_validation.tsv")
q = d[d.analysis.eq("essential_vs_nonessential")]
add("cross_strain", len(q) == 4 and q.difference_E_minus_NE.lt(0).all(), "MG1655 and BW25113 MAD/OCER negative")

d = table("10_tables/direct_human_homology_screen_summary.tsv")
add("direct_human_screen", int(d.n.sum()) == 4630 and int(d.n_close_human_homolog.sum()) == 603, "4305 all genes + 325 candidates")

d = table("10_tables/drug_target_bioinformatic_prioritization_proxies.tsv")
add("drug_ranking_unique", len(d) == 325 and d.b_number.nunique() == 325, "325 unique core-essential candidates")
add("drug_ranking_human_columns", {"target_score_with_human_filter", "close_human_homolog", "human_uniprot"}.issubset(d.columns), "direct homology columns present")

report = ROOT / expected[-1]
if report.exists():
    digest = hashlib.sha256(report.read_bytes()).hexdigest()
    add("report_sha256", len(digest) == 64, digest)

out = pd.DataFrame(checks)
out.to_csv(ROOT / "12_logs/analysis_completion_audit.tsv", sep="\t", index=False)
print(out.to_string(index=False))
if out.status.ne("PASS").any():
    raise SystemExit(1)
