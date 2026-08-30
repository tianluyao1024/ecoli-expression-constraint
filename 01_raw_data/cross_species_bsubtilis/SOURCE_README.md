# B. subtilis cross-species source record

## GSE27219 series matrix

- Source page: https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE27219
- Direct file: https://ftp.ncbi.nlm.nih.gov/geo/series/GSE27nnn/GSE27219/matrix/GSE27219_series_matrix.txt.gz
- Downloaded for this package: 2026-08-24
- SHA-256: `0fdcb7ea60c6c5385d1cf6f9083751be91e4d1cb09de0ba8e0c401713eade958`
- Content: 269 normalized log2 expression profiles.
- Analysis use: B. subtilis cross-condition expression matrix.

## GPL13149 platform annotation

- Source page: https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GPL13149
- Direct file: https://ftp.ncbi.nlm.nih.gov/geo/platforms/GPL13nnn/GPL13149/soft/GPL13149_family.soft.gz
- SHA-256: `861168df8275bbc6cacdfcb1d8ee6dc58f25c1267105badf199a31a17a50bc38`
- Analysis use: numeric probe ID to BSU locus-tag mapping.

## SubtiWiki 2013 category workbook

- Source page: https://subtiwiki.uni-goettingen.de/wiki/index.php/Essential_genes
- Direct file: https://subtiwiki.uni-goettingen.de/wiki/images/7/74/All_genes_and_their_categories.xls
- SHA-256: `d40d061f2e68b9588f9631a507eda2699cfcfcaf4c25f4905bd908b64b6dc472`
- Snapshot date embedded in workbook: 2013-03-26.
- Analysis use: SW 6.1 essential-gene category and the annotated comparison universe.

## Koo/BKE experimentally deletable-gene collection

- Source page: https://shigen.nig.ac.jp/bsub/resource/strainBkeGeneDisrupted/download
- Downloaded for this package: 2026-08-30.
- File: `BKE_GenomeScale_deletion_library_20260830.tsv`.
- SHA-256: `2f5561b6d7473a2d6cb58b69dd0d39ed715b11ed2ebd5d4d3df001963ab979f6`.
- Content: public catalogue of the BKE genome-scale single-gene deletion collection, described by Koo et al. (2017).
- Analysis use: strict B. subtilis sensitivity analysis. Genes represented in BKE are treated as experimentally deletable in the library context only; they are not relabelled as universally nonessential. Strict essential genes are 2013 SubtiWiki essentials absent from BKE, and strict nonessential genes are BKE targets absent from the 2013 essential category. Discordant calls are excluded.

The analysis uses the 102 unique `condition:` descriptions explicitly present in GEO metadata. This differs from the 104-condition study-design summary because technical replicates and synonymous condition records are collapsed by their auditable metadata value.

## RefSeq B. subtilis 168 proteome and feature table

- Assembly: GCF_000009045.1 (ASM904v1).
- Protein FASTA: `GCF_000009045.1_ASM904v1_protein.faa.gz`.
- Feature mapping: `GCF_000009045.1_ASM904v1_feature_table.txt.gz`.
- Official directory: https://ftp.ncbi.nlm.nih.gov/genomes/all/GCF/000/009/045/GCF_000009045.1_ASM904v1/
- Downloaded for this package: 2026-08-24.
- Analysis use: bidirectional DIAMOND alignment to the packaged E. coli K-12 UniProt proteome. Reciprocal best hits were retained only at E≤1e-5, amino-acid identity ≥25%, and query and subject coverage ≥50%.
- Important boundary: orthologs were defined before inspecting expression-constraint correlations; no pair was selected for concordant expression behavior.
