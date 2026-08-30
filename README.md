# E. coli expression-constraint: raw-data-and-code reproduction

This release contains only source-level inputs and author-written code. It intentionally contains no processed outputs, metrics, models, tables, figures, reports, manuscripts, or submission files. All such artifacts are created by running the workflow.

## Reproduce

Use Python 3.11. Create an environment from `requirements.txt` (or `environment.yml`), install DIAMOND 2.1+ for the host operating system, and put it on `PATH` (or set `DIAMOND_BIN`). Then run:

```bash
python run_all.py
```

Step 2 recreates the E. coli identifier mapping and essentiality labels from source annotations and Goodall supplementary workbooks. Step 13 recreates the B. subtilis labels, and step 14 recalculates reciprocal-best-hit orthologs with DIAMOND. The runner then creates `05_processed` through `16_reproducibility_guides` from the bundled source inputs. `DATA_SOURCE_MANIFEST.tsv`, created at workflow step 22, records every input checksum and source provenance.

## Scope and redistribution

The package contains publicly obtained source-level research inputs and author-generated code. No manuscript, publication figure, derived result table, or precomputed model is included. Author code is MIT licensed; third-party source data retain their original terms.
