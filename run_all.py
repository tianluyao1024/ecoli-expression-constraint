#!/usr/bin/env python3
"""Cross-platform orchestrator for the complete E. coli analysis.

The script never deletes results. Existing outputs are overwritten only by the
same deterministic analysis step. Use --from-step to resume after interruption.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
import subprocess
import sys
from datetime import datetime

ROOT = Path(__file__).resolve().parent
LOG = ROOT / "12_logs" / "reproduction_console.log"

STEPS = [
    (0, "environment and input preflight", "11_scripts/16_check_environment.py"),
    (1, "source schema audit", "11_scripts/00_inspect_sources.py"),
    (2, "primary expression constraints", "11_scripts/01_primary_expression_analysis.py"),
    (3, "growth-transition analysis", "11_scripts/02_growth_phase_analysis.py"),
    (4, "CRISPRi validation", "11_scripts/03_crispri_validation.py"),
    (5, "robustness, enrichment, and gates", "11_scripts/04_robustness_enrichment_and_gates.py"),
    (6, "mechanistic extensions and grouped prediction", "11_scripts/06_full_bioinformatics_extension.py"),
    (7, "independent labels and remaining extensions", "11_scripts/08_complete_remaining_bioinformatics.py"),
    (8, "direct human-homology screen", "11_scripts/09_direct_human_homology_screen.py"),
    (9, "Chinese base report", "11_scripts/05_build_chinese_report.py"),
    (10, "Chinese extended report", "11_scripts/07_build_extended_final_report.py"),
    (11, "Chinese exhaustive report", "11_scripts/10_build_exhaustive_final_report.py"),
    (12, "completion audit", "11_scripts/11_final_completion_audit.py"),
    (13, "independent E. coli platform and B. subtilis cross-species replication", "11_scripts/21_independent_crossspecies_replication.py"),
    (14, "M3D discrepancy, gene-level reproducibility, and strict fitness baselines", "11_scripts/23_m3d_discrepancy_gene_repro_fitness_baselines.py"),
    (15, "priority strengthening: reliability, equal-count resampling, residual prediction, operon risk, and mechanisms", "11_scripts/24_priority_strengthening_analyses.py"),
    (16, "reviewer remediation: Tsuru benchmark, assay contrast, and P-value QA", "11_scripts/25_reviewer_remediation_analyses.py"),
    (17, "PLOS publication figures at 1200 dpi", "11_scripts/12_build_plos_publication_figures.py"),
    (18, "supplementary figures S1-S7 at 1200 dpi", "11_scripts/15_render_supplementary_figures_1200dpi.py"),
    (19, "editable PLOS manuscript and submission documents", "11_scripts/13_build_plos_documents.py"),
    (20, "beginner guide for external and priority strengthening analyses", "11_scripts/22_build_external_validation_guide.py"),
    (21, "searchable Chinese PDFs with portable CID font", "11_scripts/25_generate_chinese_pdfs.py"),
    (22, "per-file and data-source manifests", "11_scripts/18_build_manifests.py"),
    (23, "final package audit", "11_scripts/19_final_package_audit.py"),
    (24, "complete package SHA-256 checksums", "11_scripts/20_write_package_checksums.py"),
]


def parse_args():
    p = argparse.ArgumentParser(description="Reproduce all analyses in dependency order.")
    p.add_argument("--from-step", type=int, default=0, help="resume at this numbered step")
    p.add_argument("--to-step", type=int, default=24, help="stop after this numbered step")
    p.add_argument("--list-steps", action="store_true", help="print steps without running")
    return p.parse_args()


def main():
    args = parse_args()
    # Child scripts may emit Unicode present in source spreadsheets. Keep the
    # pipe encoding deterministic and prevent a legacy Windows console code
    # page from aborting the orchestrator while it mirrors output to screen.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    if args.list_steps:
        for number, name, script in STEPS:
            print(f"{number:02d}  {name}: {script}")
        return 0
    (ROOT / "12_logs").mkdir(exist_ok=True)
    env = os.environ.copy()
    env.setdefault("MPLCONFIGDIR", str(ROOT / ".matplotlib_cache"))
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUTF8"] = "1"
    Path(env["MPLCONFIGDIR"]).mkdir(exist_ok=True)
    with LOG.open("a", encoding="utf-8") as log:
        stamp = datetime.now().isoformat(timespec="seconds")
        log.write(f"\n===== reproduction started {stamp}; Python {sys.version} =====\n")
        for number, name, script in STEPS:
            if number < args.from_step or number > args.to_step:
                continue
            command = [sys.executable, str(ROOT / script)]
            print(f"\n[{number:02d}/24] {name}")
            log.write(f"\n--- step {number}: {name} ---\n")
            log.flush()
            process = subprocess.Popen(
                command, cwd=ROOT, env=env, text=True,
                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                encoding="utf-8", errors="replace",
            )
            assert process.stdout is not None
            for line in process.stdout:
                print(line, end="")
                log.write(line)
            code = process.wait()
            log.flush()
            if code != 0:
                print(f"Step {number} failed with exit code {code}. See {LOG}", file=sys.stderr)
                return code
        log.write(f"===== reproduction completed {datetime.now().isoformat(timespec='seconds')} =====\n")
    print("\nAll selected steps completed. Key outputs: 10_tables, 13_report, 15_figures_1200dpi.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
