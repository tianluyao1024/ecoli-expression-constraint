# Getting started: reproduce this study from source data and code

This guide is for a new user who has never used this repository. It describes a full, local regeneration of derived outputs from the included source-level data and author-written scripts.

## Before you start

You need:

- Python **3.11**;
- a writable local folder with sufficient storage for generated outputs;
- an internet connection only if your platform needs a DIAMOND executable that is not already installed; and
- DIAMOND 2.1 or later for steps 8 and 14 (the full workflow calls both).

Do not run the workflow inside a cloud-synchronised or read-only folder. It creates output directories next to the source data.

## 1. Obtain an exact copy

For an immutable copy used in the submission, open the GitHub **Releases** page or the linked Zenodo record and download that tagged version. For development or inspection, either clone the repository or use GitHub's **Code → Download ZIP**.

```bash
git clone https://github.com/tianluyao1024/ecoli-expression-constraint.git
cd ecoli-expression-constraint
```

Check that `01_raw_data`, `11_scripts`, `run_all.py`, and `requirements.txt` are present before continuing.

## 2. Create a Python 3.11 environment

### Windows (PowerShell)

From the repository root, verify the requested interpreter and create a virtual environment:

```powershell
py -3.11 --version
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

You do not need to activate the environment when using the explicit `.venv\Scripts\python.exe` commands above. Alternatively, run `setup_windows.bat` from Command Prompt; it performs the same installation using the Windows Python 3.11 launcher.

### macOS or Linux (Terminal)

```bash
python3.11 --version
python3.11 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
```

Alternatively, run `bash setup_linux_macos.sh`. If `python3.11` is unavailable, install Python 3.11 first; do not silently substitute a different major/minor version for a formal reproduction run.

### Conda alternative

If you use Conda or Mamba, the pinned environment is also available:

```bash
conda env create -f environment.yml
conda activate ecoli-expression-constraint
```

## 3. Install or point to DIAMOND

The full workflow uses DIAMOND for the direct human-homology screen and reciprocal-best-hit ortholog rebuilding. On Linux, the source archive is retained in `01_raw_data/software_sources/`. On every platform, the simplest reliable option is to install DIAMOND 2.1+ and expose its executable to the workflow.

First confirm that it is available:

```bash
diamond version
```

If the executable is not on `PATH`, set `DIAMOND_BIN` for the current terminal session instead.

Windows PowerShell:

```powershell
$env:DIAMOND_BIN = "C:\path\to\diamond.exe"
& $env:DIAMOND_BIN version
```

macOS or Linux:

```bash
export DIAMOND_BIN=/path/to/diamond
"$DIAMOND_BIN" version
```

Use the executable supplied for your operating system from the [official DIAMOND releases](https://github.com/bbuchfink/diamond/releases). Do not replace source data with files downloaded from an unrelated mirror.

## 4. Run a safe preflight first

The preflight checks that Python packages import and all required source inputs are present. It does not run the scientific analysis.

Windows:

```powershell
.\.venv\Scripts\python.exe run_all.py --from-step 0 --to-step 0
```

macOS or Linux:

```bash
.venv/bin/python run_all.py --from-step 0 --to-step 0
```

Expected final message: `Input preflight passed: 19 required files found.`

To inspect, without running, the numbered workflow stages:

```bash
python run_all.py --list-steps
```

## 5. Run the complete workflow

From the repository root:

```bash
python run_all.py
```

On Windows, `run_all.bat` automatically uses `.venv\Scripts\python.exe` if the virtual environment exists. On macOS/Linux, `run_all.sh` uses `.venv/bin/python` when available.

The runner executes steps 0–24 in order. It does not delete existing output directories. Console output is written to `12_logs/reproduction_console.log`, which is the first file to inspect if a step fails.

## 6. Resume after an interruption

Identify the last successful step in `12_logs/reproduction_console.log`, then re-run from the next step. For example, if step 13 completed:

```bash
python run_all.py --from-step 14
```

Do not start at an arbitrary later step on a fresh clone: numbered scripts use outputs created by their earlier dependencies.

The command below is only for re-running the priority-strengthening analysis after steps 0–14 already exist:

```bash
python run_all.py --from-step 15 --to-step 15
```

## 7. Find and verify the regenerated outputs

After a successful complete run, look in:

| Directory | Contents |
| --- | --- |
| `05_processed/` | Generated processed matrices and analysis intermediates. |
| `10_tables/` | Generated analytical tables. |
| `13_report/` | Generated reports and publication-facing documents. |
| `15_figures_1200dpi/` | Regenerated high-resolution figure files. |
| `12_logs/reproduction_console.log` | Full execution log. |

Steps 22–24 create source/data manifests, an audit, and SHA-256 checksums. For a complete run, their successful log messages are the workflow-level verification record. These generated materials are intentionally not committed to the public source repository.

## Common problems

| Symptom | What to do |
| --- | --- |
| `py -3.11` or `python3.11` is not found | Install Python 3.11, reopen the terminal, and repeat Step 2. |
| A package import fails in preflight | Confirm you used the virtual environment's Python and reinstall `requirements.txt`. |
| `DIAMOND not found` | Install DIAMOND 2.1+ or set `DIAMOND_BIN` as shown above, then resume from the failed step. |
| A later step fails immediately on a fresh checkout | Begin at step 0; later stages require files produced earlier. |
| Windows cannot write outputs | Move the repository to a local writable path without restrictive permissions and run again. |

## What this repository does and does not claim to distribute

The repository contains source-level inputs, metadata/mapping files, environment specifications, author-written analysis code, and documentation sufficient to regenerate the workflow's derived artifacts. It excludes manuscripts, submission files, precomputed results, models, reports, tables, and figures. Third-party data retain their original terms; see the source-specific documentation and generated provenance manifest before reuse.

For release and Zenodo archiving instructions, see [RELEASE_AND_ZENODO.md](RELEASE_AND_ZENODO.md).
