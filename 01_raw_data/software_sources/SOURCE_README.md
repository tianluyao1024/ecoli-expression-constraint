# Analysis-software source archive

## DIAMOND 2.1.9 Linux binary archive

- File: `diamond-linux64-v2.1.9.tar.gz`.
- Official release: https://github.com/bbuchfink/diamond/releases/tag/v2.1.9
- Analysis use: reciprocal-best-hit mapping between E. coli K-12 and B. subtilis 168 proteins.
- Reproduction behavior: the package includes the audited reciprocal-best-hit table, so the default full run is cross-platform. To rebuild orthologs from the two protein FASTA files, set `REBUILD_ORTHOLOGS=1`; the script first uses a DIAMOND executable on `PATH`, otherwise it extracts this archived binary on Linux. On non-Linux systems, install DIAMOND 2.1.9 or later and place it on `PATH` before requesting a rebuild.
- Citation: Buchfink B, Reuter K, Drost HG. Nat Methods. 2021;18:366–368. doi:10.1038/s41592-021-01101-x.
