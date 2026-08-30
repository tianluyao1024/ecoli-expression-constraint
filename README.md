# E. coli expression-constraint analysis

Reproducible analysis code for *Observed expression variability of essential Escherichia coli genes is reduced across conditions, whereas its association with CRISPRi fitness is assay dependent*. The strict Silvis validation fits abundance adjustment inside each training fold and uses operon-cluster bootstrap uncertainty for out-of-fold increments.

## Scope

This repository contains analysis code, fixed workflow instructions, environment specifications, and metadata needed to run the workflow. It intentionally excludes manuscripts, submission materials, result tables, and figures.

The public archive contains a source-data manifest and acquisition provenance. Third-party source files are obtained from their original repositories under their own terms rather than being redistributed here.

## Quick start

Use Python 3.11. Install dependencies from `requirements.txt`, place the data folders from the Zenodo archive alongside this repository as described in `README_START_HERE_CN.md`, then run:

```bash
python run_all.py
```

## License

The author-generated code is released under the MIT License. Third-party data remain subject to their original source terms.
