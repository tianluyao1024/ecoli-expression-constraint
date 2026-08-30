#!/usr/bin/env python3
"""Audit package structure, publication figures, manuscript, workbook, and headline results."""
from __future__ import annotations

import json
from pathlib import Path

import fitz
from openpyxl import load_workbook
from PIL import Image
import pandas as pd

Image.MAX_IMAGE_PIXELS = None
ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "16_reproducibility_guides"

checks = []


def record(name, passed, detail):
    checks.append({"check": name, "status": "PASS" if passed else "FAIL", "detail": str(detail)})


def require(path):
    p = ROOT / path
    record(f"exists:{path}", p.is_file() and p.stat().st_size > 0, p.stat().st_size if p.exists() else "missing")
    return p


raw = [p for p in (ROOT / "01_raw_data").rglob("*") if p.is_file()]
record("raw input file count", len(raw) >= 70, len(raw))

for rel in [
    "run_all.py", "run_all.bat", "run_all.sh", "requirements.txt", "environment.yml",
    "14_submission_package/PLOS_CompBio_Manuscript.docx",
    "14_submission_package/PLOS_CompBio_Manuscript.pdf",
    "14_submission_package/PLOS_CompBio_Cover_Letter.docx",
    "14_submission_package/PLOS_CompBio_Supplementary_Data.xlsx",
    "16_reproducibility_guides/完整复现操作手册_CN.docx",
    "16_reproducibility_guides/完整复现操作手册_CN.pdf",
    "16_reproducibility_guides/新增外部验证说明_CN.docx",
    "16_reproducibility_guides/新增外部验证说明_CN.pdf",
    "16_reproducibility_guides/FILE_MANIFEST.tsv",
    "16_reproducibility_guides/DATA_SOURCE_MANIFEST.tsv",
    "10_tables/independent_crossplatform_crossspecies_replication.tsv",
    "11_scripts/21_independent_crossspecies_replication.py",
    "11_scripts/23_m3d_discrepancy_gene_repro_fitness_baselines.py",
    "11_scripts/24_priority_strengthening_analyses.py",
    "10_tables/m3d_failure_mode_pca_summary.tsv",
    "10_tables/gene_level_constraint_reproducibility.tsv",
    "10_tables/top_decile_constraint_overlap.tsv",
    "10_tables/silvis_fitness_baseline_decomposition_summary.tsv",
    "10_tables/silvis_constraint_increment_tests.tsv",
    "10_tables/platform_split_half_reliability_summary.tsv",
    "10_tables/precise_equal_condition_resampling_summary.tsv",
    "10_tables/silvis_crossfitted_residual_topk_summary.tsv",
    "10_tables/hawkins_operon_safe_quality_stratified_correlations.tsv",
    "10_tables/complex_matched_constraint_analysis.tsv",
    "10_tables/complex_stoichiometric_imbalance_analysis.tsv",
    "10_tables/statistical_mediation_noncausal.tsv",
    "10_tables/tsuru2024_direct_benchmark.tsv",
    "10_tables/crispri_assay_specific_contrasts.tsv",
    "10_tables/covariate_stratified_label_permutation_strata.tsv",
    "10_tables/p_value_numerical_underflow_notes.tsv",
    "01_raw_data/cross_species_bsubtilis/BKE_GenomeScale_deletion_library_20260830.tsv",
    "03_mapping/ecoli_bsubtilis_reciprocal_best_hits.tsv",
]:
    require(rel)

compile_errors = []
for script in sorted((ROOT / "11_scripts").glob("*.py")) + [ROOT / "run_all.py"]:
    try:
        compile(script.read_text(encoding="utf-8"), str(script), "exec")
    except Exception as exc:
        compile_errors.append(f"{script.name}: {exc}")
record("Python syntax compilation", not compile_errors, compile_errors or "all Python scripts compiled")

figure_rows = []
for group, expected in [("main", 6), ("supplementary", 14)]:
    tiffs = sorted((ROOT / "15_figures_1200dpi" / group).glob("*.tiff"))
    pdfs = sorted((ROOT / "15_figures_1200dpi" / group).glob("*_vector.pdf"))
    record(f"{group} TIFF count", len(tiffs) == expected, len(tiffs))
    record(f"{group} vector PDF count", len(pdfs) == expected and all(p.stat().st_size > 0 for p in pdfs), len(pdfs))
    for path in tiffs:
        with Image.open(path) as image:
            dpi = image.info.get("dpi", (0, 0))
            passed = abs(dpi[0] - 1200) < 0.5 and abs(dpi[1] - 1200) < 0.5
            figure_rows.append({
                "relative_path": str(path.relative_to(ROOT)), "width_px": image.width,
                "height_px": image.height, "dpi_x": dpi[0], "dpi_y": dpi[1],
                "size_bytes": path.stat().st_size, "status": "PASS" if passed else "FAIL",
            })

fig_audit = pd.DataFrame(figure_rows)
fig_audit.to_csv(GUIDE / "FIGURE_1200DPI_AUDIT.tsv", sep="\t", index=False)
record("all TIFF metadata equals 1200 dpi", fig_audit.status.eq("PASS").all(), f"{len(fig_audit)} figures")

manuscript = fitz.open(ROOT / "14_submission_package/PLOS_CompBio_Manuscript.pdf")
record("manuscript page count", 25 <= len(manuscript) <= 40, len(manuscript))

workbook = load_workbook(ROOT / "14_submission_package/PLOS_CompBio_Supplementary_Data.xlsx", read_only=True, data_only=False)
expected_sheets = {"README", "Primary_Effects", "Multivariable", "Independent_Labels", "Growth_Transition", "Protein_CrossStrain", "CRISPRi_Correlations", "CRISPRi_Meta", "Prediction", "Mechanisms", "Independent_Replication", "M3D_Discrepancy", "Gene_Reproducibility", "Fitness_Baselines", "Reliability_Resampling", "Silvis_Increment", "Hawkins_Strata", "Mechanism_Strengthening", "Literature_Comparison", "Source_Data_Fig1", "Source_Data_Fig2", "Source_Data_Fig3", "Source_Data_Fig4", "Source_Data_Fig5", "Source_Data_Fig6", "Reviewer_Remediation", "Data_Dictionary"}
record("S1 Data workbook sheets", set(workbook.sheetnames) == expected_sheets, workbook.sheetnames)
workbook.close()

primary = pd.read_csv(ROOT / "10_tables/primary_group_comparisons.tsv", sep="\t")
primary_main = primary[primary.analysis.eq("all_high_confidence_labels")]
mad = primary_main[primary_main.metric.eq("adjusted_mad")].iloc[0]
ocer = primary_main[primary_main.metric.eq("adjusted_ocer")].iloc[0]
record("adjusted MAD direction", mad.median_difference_E_minus_NE < 0, mad.median_difference_E_minus_NE)
record("adjusted OCER direction", ocer.median_difference_E_minus_NE < 0, ocer.median_difference_E_minus_NE)

labels = pd.read_csv(ROOT / "04_labels/essential_gene_master.tsv", sep="\t")
counts = labels.label_main.value_counts().to_dict()
record("core essential count", counts.get("core_essential") == 325, counts.get("core_essential"))
record("high-confidence nonessential count", counts.get("high_conf_nonessential") == 3401, counts.get("high_conf_nonessential"))

external = pd.read_csv(ROOT / "10_tables/independent_crossplatform_crossspecies_replication.tsv", sep="\t")
bsub = external[(external.dataset.eq("B. subtilis GSE27219")) & external.analysis.eq("primary")]
record("B. subtilis adjusted MAD replication", float(bsub.loc[bsub.metric.eq("adjusted_mad"), "p_value"].iloc[0]) < 0.05 and float(bsub.loc[bsub.metric.eq("adjusted_mad"), "cliffs_delta_E_vs_NE"].iloc[0]) < 0, bsub.loc[bsub.metric.eq("adjusted_mad"), ["cliffs_delta_E_vs_NE", "p_value"]].to_dict("records"))
record("B. subtilis adjusted OCER replication", float(bsub.loc[bsub.metric.eq("adjusted_ocer"), "p_value"].iloc[0]) < 0.05 and float(bsub.loc[bsub.metric.eq("adjusted_ocer"), "cliffs_delta_E_vs_NE"].iloc[0]) < 0, bsub.loc[bsub.metric.eq("adjusted_ocer"), ["cliffs_delta_E_vs_NE", "p_value"]].to_dict("records"))
strict_bsub = external[(external.dataset.eq("B. subtilis GSE27219")) & external.analysis.eq("Koo_BKE_experimental_sensitivity")]
record("B. subtilis BKE strict adjusted MAD sensitivity", len(strict_bsub.loc[strict_bsub.metric.eq("adjusted_mad")]) == 1 and float(strict_bsub.loc[strict_bsub.metric.eq("adjusted_mad"), "p_value"].iloc[0]) < 0.05 and float(strict_bsub.loc[strict_bsub.metric.eq("adjusted_mad"), "cliffs_delta_E_vs_NE"].iloc[0]) < 0, strict_bsub.to_dict("records"))
record("B. subtilis BKE strict adjusted OCER sensitivity", len(strict_bsub.loc[strict_bsub.metric.eq("adjusted_ocer")]) == 1 and float(strict_bsub.loc[strict_bsub.metric.eq("adjusted_ocer"), "p_value"].iloc[0]) < 0.05 and float(strict_bsub.loc[strict_bsub.metric.eq("adjusted_ocer"), "cliffs_delta_E_vs_NE"].iloc[0]) < 0, strict_bsub.to_dict("records"))

gene_repro = pd.read_csv(ROOT / "10_tables/gene_level_constraint_reproducibility.tsv", sep="\t")
record("all gene-level rank correlations positive", gene_repro.spearman_rho.gt(0).all(), gene_repro[["comparison", "metric", "spearman_rho"]].to_dict("records"))
rbh = pd.read_csv(ROOT / "03_mapping/ecoli_bsubtilis_reciprocal_best_hits.tsv", sep="\t")
record("strict cross-species RBH count", len(rbh) == 844, len(rbh))
increment = pd.read_csv(ROOT / "10_tables/silvis_constraint_increment_tests.tsv", sep="\t")
strict = increment[(increment.new_model.eq("M3_expression_essentiality_constraint")) & (increment.baseline_model.eq("M1_expression_plus_essentiality")) & increment.metric.eq("spearman")].iloc[0]
oof_increment = pd.read_csv(ROOT / "10_tables/silvis_oof_operon_cluster_bootstrap.tsv", sep="\t")
oof_strict = oof_increment[oof_increment.metric.eq("full_minus_baseline_spearman")]
record("Silvis increment uses fold-fitted features and operon-cluster inference", len(oof_strict) == 1 and strict.get("inference", "").startswith("descriptive repeated GroupShuffleSplit"), {"descriptive_split_summary": strict.to_dict(), "oof_cluster_bootstrap": oof_strict.to_dict("records")})

reliability = pd.read_csv(ROOT / "10_tables/platform_split_half_reliability_summary.tsv", sep="\t")
record("all split-half reliabilities exceed 0.90", reliability.reliability_median.gt(0.90).all(), reliability[["dataset", "metric", "reliability_median"]].to_dict("records"))
equal_count = pd.read_csv(ROOT / "10_tables/precise_equal_condition_resampling_summary.tsv", sep="\t")
record("equal-count PRECISE effects remain negative", equal_count.median_effect.gt(-1e9).all() and equal_count.median_effect.lt(0).all() and equal_count.fraction_negative_effect.eq(1).all(), equal_count.to_dict("records"))
hawkins = pd.read_csv(ROOT / "10_tables/hawkins_operon_safe_quality_stratified_correlations.tsv", sep="\t")
safe = hawkins[(hawkins.subset.eq("strict_operon_safe")) & (hawkins.outcome.eq("hawkins_strong_loss"))].iloc[0]
record("Hawkins strict operon-safe association is positive", safe.spearman_rho > 0 and safe.fdr_bh < 0.05, safe.to_dict())

tsuru = pd.read_csv(ROOT / "10_tables/tsuru2024_direct_benchmark.tsv", sep="\t")
record("Tsuru direct metric benchmark is positive", (tsuru.loc[tsuru.analysis.eq("metric_rank_concordance"), "estimate"] > 0).all(), tsuru.to_dict("records"))
underflow = pd.read_csv(ROOT / "10_tables/p_value_numerical_underflow_notes.tsv", sep="\t")
record("numerical P-value underflow is documented", len(underflow) > 0 and underflow.display_interpretation.str.contains("not P = 0", regex=False).all(), underflow.to_dict("records"))

p_zero = []
for path in (ROOT / "10_tables").glob("*.tsv"):
    table = pd.read_csv(path, sep="\t")
    for col in table.columns:
        if "p_value" in col.casefold() or col.casefold().startswith("p_") or "fdr" in col.casefold():
            if pd.to_numeric(table[col], errors="coerce").eq(0).any():
                p_zero.append(f"{path.name}:{col}")
record("no numeric P or FDR values equal zero", not p_zero, p_zero or "none")

def is_runtime_artifact(path):
    parts = path.relative_to(ROOT).parts
    return (
        any(part.startswith(".venv") for part in parts)
        or "node_modules" in parts
        or ".matplotlib_cache" in parts
        or "__pycache__" in parts
        or parts[:2] == ("13_report", "logs")
    )


zero_files = [
    str(p.relative_to(ROOT)) for p in ROOT.rglob("*")
    if p.is_file() and not is_runtime_artifact(p) and p.stat().st_size == 0
]
record("no zero-byte files", not zero_files, zero_files or "none")

overall = "PASS" if all(c["status"] == "PASS" for c in checks) else "FAIL"
payload = {"overall_status": overall, "checks": checks}
(GUIDE / "FINAL_PACKAGE_AUDIT.json").write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
lines = [f"OVERALL STATUS: {overall}", ""] + [f"{c['status']}\t{c['check']}\t{c['detail']}" for c in checks]
(GUIDE / "FINAL_PACKAGE_AUDIT.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
raise SystemExit(0 if overall == "PASS" else 1)
