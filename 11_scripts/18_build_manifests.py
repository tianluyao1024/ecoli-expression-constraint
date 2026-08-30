#!/usr/bin/env python3
"""Build per-file and raw-data provenance manifests for the complete package."""
from __future__ import annotations

import ast
import csv
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUIDE = ROOT / "16_reproducibility_guides"

SOURCE_INFO = {
    "precise_mg1655": ("PRECISE-MG1655 transcriptome compendium", "https://zenodo.org/records/15665275", "Primary 584-sample RNA expression matrix, sample metadata, and gene annotation."),
    "gse226643": ("Growth-transition transcriptome", "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE226643", "Nutrient-limited 3-24 h transition trajectories and operon/gene annotation."),
    "essentiality": ("Goodall 2018 essential genome", "https://pmc.ncbi.nlm.nih.gov/articles/PMC5821084/", "Conservative core-essential/nonessential labels and independent TraDIS/Keio/PEC calls."),
    "crispri": ("Hawkins 2020 and Silvis 2021 CRISPRi", "https://pmc.ncbi.nlm.nih.gov/articles/PMC7704046/ ; https://pmc.ncbi.nlm.nih.gov/articles/PMC8510551/", "External repression-fitness endpoints, guide metadata, and curated essentiality categories."),
    "protein_abundance": ("PaxDb 6.1", "https://pax-db.org/download", "Baseline integrated E. coli protein abundance."),
    "protein_complexes": ("Complex Portal", "https://www.ebi.ac.uk/complexportal/download", "Curated multiprotein-complex membership and stoichiometric annotations."),
    "mechanism": ("PRECISE/iModulon/RegulonDB-derived annotations", "https://zenodo.org/records/15665275", "Regulatory network, iModulons, pangenome classes, GO, KEGG, and protein mappings."),
    "extensions": ("Schmidt, Morgan, Moffitt, Gupta, PRECISE278, UniProt", "https://www.nature.com/articles/nbt.3418 ; https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE90056 ; https://elifesciences.org/articles/13065 ; https://www.nature.com/articles/s41467-024-49920-8 ; https://github.com/SBRG/precise-db ; https://www.uniprot.org/proteomes", "Protein constraints, translation efficiency, turnover, cross-strain replication, and human-homology screening."),
    "independent_ecoli_m3d": ("M3D E. coli Build 6", "http://m3d.mssm.edu/", "Independent Affymetrix platform replication using 466 averaged experiments and a 251-experiment metadata subset."),
    "cross_species_bsubtilis": ("B. subtilis GSE27219, SubtiWiki 2013, and RefSeq ASM904v1", "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE27219 ; https://subtiwiki.uni-goettingen.de/wiki/index.php/Essential_genes ; https://www.ncbi.nlm.nih.gov/datasets/genome/GCF_000009045.1/", "Cross-species expression-constraint replication, fixed essential-gene labels, and reciprocal-best-hit protein mapping."),
    "software_sources": ("DIAMOND 2.1.9 release archive", "https://github.com/bbuchfink/diamond/releases/tag/v2.1.9", "Auditable protein-alignment executable source archive for optional ortholog rebuilding."),
}

KNOWN = {
    "README_中文.md": "Original Chinese overview of the exhaustive bioinformatics analysis and its central conclusions.",
    "run_all.py": "Cross-platform orchestrator that executes the analysis scripts in dependency order and records a combined log.",
    "run_all.sh": "Linux/macOS entry point that launches run_all.py.",
    "run_all.bat": "Windows entry point that launches run_all.py, preferring the packaged virtual environment.",
    "setup_windows.bat": "Windows virtual-environment creation and dependency-installation helper.",
    "setup_linux_macos.sh": "Linux/macOS virtual-environment creation and dependency-installation helper.",
    "requirements.txt": "Pinned Python package requirements for pip-based installation.",
    "environment.yml": "Conda environment specification for Python 3.12 reproduction.",
    "PLOS_CompBio_Manuscript.docx": "Editable PLOS Computational Biology manuscript with author-owned placeholders highlighted.",
    "PLOS_CompBio_Manuscript.pdf": "Rendered review copy of the PLOS Computational Biology manuscript.",
    "PLOS_CompBio_Cover_Letter.docx": "Editable cover letter for PLOS Computational Biology.",
    "PLOS_CompBio_Cover_Letter.pdf": "Rendered cover-letter review copy.",
    "PLOS_CompBio_Supporting_Information.docx": "Editable supporting-information text.",
    "PLOS_CompBio_Supporting_Information.pdf": "Rendered supporting-information text.",
    "PLOS_CompBio_Supplementary_Data.xlsx": "S1 Data workbook containing primary effects, models, validation, prediction, and mechanism summaries.",
    "PLOS_CompBio_Submission_Checklist_CN.pdf": "Chinese author checklist for final PLOS submission.",
}

STAGE = {
    "00_docs": ("documentation", "Reference documentation retained from the analysis project."),
    "01_raw_data": ("raw_input", "Unmodified or source-level public input used by one or more analysis steps."),
    "02_metadata": ("metadata", "Project-level metadata and auxiliary descriptors."),
    "03_mapping": ("mapping", "Gene-identifier, annotation, function, and operon mapping derived from source annotations."),
    "04_labels": ("labels", "Conservative essentiality labels used by the primary comparison."),
    "05_processed": ("processed", "Cleaned, harmonized, or merged data produced from raw inputs."),
    "06_metrics": ("metrics", "Gene-level expression, transition, CRISPRi, protein, or integrated feature metrics."),
    "07_models": ("models", "Regression, matching, permutation, cross-validation, and out-of-fold prediction outputs."),
    "08_validation": ("validation", "Independent dataset harmonization and external-validation tables."),
    "09_figures": ("analysis_figure", "Original analysis figure; PDF is vector and PNG is the review raster."),
    "10_tables": ("result_table", "Publication-facing statistical summary or mechanistic result table."),
    "11_scripts": ("code", "Executable source code for data processing, analysis, figures, reports, or package auditing."),
    "12_logs": ("log", "Run log, schema audit, checksum, or machine-readable analysis summary."),
    "13_report": ("report", "Chinese analysis report and detailed execution tutorial."),
    "14_submission_package": ("submission", "PLOS Computational Biology manuscript, letter, supporting files, and journal-ready figures."),
    "15_figures_1200dpi": ("publication_figure", "True 1200 dpi LZW TIFF plus vector PDF for publication production."),
    "16_reproducibility_guides": ("guide", "Beginner-oriented instructions, manifests, and provenance documentation."),
}


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def script_description(path: Path) -> str | None:
    if path.suffix != ".py":
        return None
    try:
        doc = ast.get_docstring(ast.parse(path.read_text(encoding="utf-8")))
        if doc:
            return doc.strip().splitlines()[0]
    except Exception:
        pass
    return None


def describe(path: Path) -> tuple[str, str, str]:
    rel = path.relative_to(ROOT)
    top = rel.parts[0]
    role, generic = STAGE.get(top, ("project_file", "Project file retained for reproduction."))
    if path.name in KNOWN:
        description = KNOWN[path.name]
    elif top == "01_raw_data":
        source_key = rel.parts[1] if len(rel.parts) > 1 else "raw data"
        source = SOURCE_INFO.get(source_key, (source_key, "", "Public source input."))
        description = f"Source-level file from {source[0]}; {source[2]}"
    elif top == "11_scripts":
        description = script_description(path) or f"Executable analysis utility: {path.stem.replace('_', ' ')}."
    elif top == "09_figures" or top == "15_figures_1200dpi":
        description = f"{generic} Figure identifier: {path.stem}."
    elif path.suffix.lower() in {".tsv", ".csv", ".xlsx"}:
        description = f"{generic} Content identifier: {path.stem.replace('_', ' ')}."
    elif path.suffix.lower() in {".json", ".txt", ".log"}:
        description = f"{generic} Record identifier: {path.stem.replace('_', ' ')}."
    elif path.suffix.lower() in {".docx", ".pdf", ".md"}:
        description = f"{generic} Document identifier: {path.stem.replace('_', ' ')}."
    else:
        description = generic
    producer = {
        "raw_input": "public source / packaged input",
        "mapping": "01_primary_expression_analysis.py",
        "labels": "01_primary_expression_analysis.py",
        "processed": "analysis scripts 01-09, 21, 23, and 24",
        "metrics": "analysis scripts 01-09, 21, 23, and 24",
        "models": "analysis scripts 01-09, 21, 23, and 24",
        "validation": "analysis scripts 03, 04, 06, and 08",
        "analysis_figure": "analysis scripts 01-10, 21, 23, and 24",
        "result_table": "analysis scripts 01-09, 21, 23, and 24",
        "report": "report builders 05, 07, and 10",
        "publication_figure": "scripts 12, 15, 21, 23, and 24",
        "submission": "submission builders and authoring workflow",
        "code": "project source",
        "log": "run_all.py and analysis scripts",
        "guide": "reproducibility packaging workflow",
    }.get(role, "project workflow")
    return role, producer, description


def main():
    GUIDE.mkdir(parents=True, exist_ok=True)
    data_manifest = GUIDE / "DATA_SOURCE_MANIFEST.tsv"
    raw_files = sorted((ROOT / "01_raw_data").rglob("*"))
    with data_manifest.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["relative_path", "size_bytes", "sha256", "source_name", "official_source_page", "analysis_use", "included_status"])
        for path in raw_files:
            if not path.is_file():
                continue
            key = path.relative_to(ROOT / "01_raw_data").parts[0]
            name, url, use = SOURCE_INFO.get(key, (key, "", "Auxiliary public source input."))
            writer.writerow([path.relative_to(ROOT), path.stat().st_size, sha256(path), name, url, use, "included_in_package"])

    manifest = GUIDE / "FILE_MANIFEST.tsv"
    excluded = {manifest, ROOT / "PACKAGE_SHA256SUMS.txt", ROOT / "PACKAGE_SHA256SUMS_FULL.txt"}
    def is_runtime_artifact(path):
        parts = path.relative_to(ROOT).parts
        return (
            any(part.startswith(".venv") for part in parts)
            or ".matplotlib_cache" in parts
            or "__pycache__" in parts
            or parts[:2] == ("13_report", "logs")
        )

    files = [p for p in ROOT.rglob("*") if p.is_file() and p not in excluded and not is_runtime_artifact(p)]
    with manifest.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerow(["relative_path", "size_bytes", "sha256", "role", "generated_by_or_origin", "description"])
        for path in sorted(files):
            role, producer, description = describe(path)
            writer.writerow([path.relative_to(ROOT), path.stat().st_size, sha256(path), role, producer, description])
    print(f"Wrote {manifest.relative_to(ROOT)} with {len(files)} file rows")
    print(f"Wrote {data_manifest.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
