#!/usr/bin/env python3
"""Fail-fast checks for Python packages and the raw inputs used by the pipeline."""
from pathlib import Path
import importlib
import platform
import sys

ROOT = Path(__file__).resolve().parents[1]
MODULES = ["numpy", "pandas", "scipy", "sklearn", "statsmodels", "matplotlib", "seaborn", "openpyxl", "docx", "pdfplumber", "PIL", "fitz"]
INPUTS = [
    "01_raw_data/precise_mg1655/log_tpm.csv",
    "01_raw_data/precise_mg1655/log_tpm_final.csv",
    "01_raw_data/precise_mg1655/sample_table_final.csv",
    "01_raw_data/precise_mg1655/gene_info_updated.csv",
    "01_raw_data/essentiality/mbo001183726st1.xlsx",
    "01_raw_data/essentiality/mbo001183726st4.xlsx",
    "01_raw_data/gse226643/raw_data/log_tpm_new.csv",
    "01_raw_data/crispri/Hawkins2020_TableS3_fitness.xlsx",
    "01_raw_data/crispri/PMC8510551/mbio.02561-21-st001.xlsx",
    "01_raw_data/crispri/PMC8510551/mbio.02561-21-st002.xlsx",
    "01_raw_data/extensions/Schmidt2016_supp_tables.xlsx",
    "01_raw_data/extensions/GSE90056_normalizedcounts.txt.gz",
    "01_raw_data/extensions/ecoli_K12_proteome.fasta",
    "01_raw_data/extensions/human_reference_proteome_uniprot_static.fasta",
    "01_raw_data/independent_ecoli_m3d/E_coli_v4_Build_6.tar.gz",
    "01_raw_data/cross_species_bsubtilis/GSE27219_series_matrix.txt.gz",
    "01_raw_data/cross_species_bsubtilis/GCF_000009045.1_ASM904v1_protein.faa.gz",
    "01_raw_data/cross_species_bsubtilis/GCF_000009045.1_ASM904v1_feature_table.txt.gz",
    "01_raw_data/software_sources/diamond-linux64-v2.1.9.tar.gz",
]

print(f"Python: {sys.version.split()[0]} | OS: {platform.platform()}")
if sys.version_info < (3, 10):
    raise SystemExit("Python 3.10 or newer is required; Python 3.12 is recommended.")
failed = []
for name in MODULES:
    try:
        module = importlib.import_module(name)
        print(f"IMPORT OK  {name} {getattr(module, '__version__', '')}")
    except Exception as exc:
        failed.append(f"{name}: {exc}")
missing = [rel for rel in INPUTS if not (ROOT / rel).is_file()]
if failed or missing:
    for item in failed:
        print("IMPORT FAIL", item)
    for item in missing:
        print("INPUT MISSING", item)
    raise SystemExit(1)
print(f"Input preflight passed: {len(INPUTS)} required files found.")
