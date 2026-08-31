# E. coli expression constraint: reproducible source data and code

This repository is the public, source-only reproducibility resource for the study. It is designed so that a new user can regenerate the derived analyses, tables, reports, and figures from the included source-level inputs and analysis code.

It deliberately does **not** contain precomputed models, processed result tables, figures, manuscript files, reviewer material, or submission ZIP files. Those outputs are created by the workflow and are ignored by Git to prevent accidental publication of derived artifacts.

## Start here

1. Read the full newcomer tutorial: [GETTING_STARTED.md](docs/GETTING_STARTED.md).
2. Use **Python 3.11** to create an isolated environment.
3. Run the input and environment preflight before any analysis.
4. Run the complete workflow from the repository root:

```bash
python run_all.py
```

The workflow creates its derived outputs in `05_processed/` through `16_reproducibility_guides/`. It records console output in `12_logs/reproduction_console.log` and creates input/source checksums at steps 22–24.

## What is in this repository

| Location | Purpose |
| --- | --- |
| `01_raw_data/` | Source-level expression, annotation, CRISPRi, protein, and independent-validation inputs used by the workflow. |
| `11_scripts/` | Numbered, author-written analysis and document-generation scripts. |
| `run_all.py` | Cross-platform step runner; use `--list-steps` to view the dependency order. |
| `requirements.txt`, `environment.yml` | Python 3.11 environment specifications. |
| `setup_windows.bat`, `setup_linux_macos.sh` | Optional setup helpers. |
| `MANIFEST_RAW_CODE.tsv` | Inventory of the public source data and code release. |
| `docs/` | Step-by-step reproduction and archive-release guidance. |

## Software required

- Python **3.11**
- Packages pinned in `requirements.txt` (or `environment.yml`)
- [DIAMOND](https://github.com/bbuchfink/diamond) 2.1+ for the operating system when rebuilding ortholog/homology analyses (steps 8 and 14)

The repository retains the DIAMOND 2.1.9 Linux release archive as an auditable software source. On Windows and macOS, install the matching DIAMOND executable and either add it to `PATH` or set `DIAMOND_BIN`; the tutorial gives copy-paste commands.

## Exact archived versions and citation

The frozen GitHub release and Zenodo archive used for the current submission are version **v1.2.1**, DOI [10.5281/zenodo.22170328](https://doi.org/10.5281/zenodo.22170328). Use a GitHub release tag or its Zenodo record—not the moving `main` branch—when an exact immutable version is required.

For a clear distinction between the development branch, a GitHub release, and a frozen Zenodo record, see [release and Zenodo guidance](docs/RELEASE_AND_ZENODO.md).

## Scope and redistribution

Author-written code is licensed under the [MIT License](LICENSE). Source data were obtained from public third-party resources and remain subject to their original licences, terms, and attribution requirements. See the data-source manifest produced by the workflow and the source-specific files under `01_raw_data/` before redistributing them.
