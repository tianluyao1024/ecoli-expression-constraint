#!/usr/bin/env python3
"""Add a direct E. coli-versus-human protein homology screen to drug-target ranking.

Inputs are the DIAMOND tabular output produced from UniProt reference proteomes and
the project gene metadata.  A "close human homolog" is deliberately defined by a
transparent, conservative screen (E <= 1e-5, identity >= 30%, query coverage >=
50%).  This is a prioritization proxy, not a toxicity or selectivity experiment.
"""

from pathlib import Path
import os
import shutil
import subprocess

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from matplotlib import font_manager

ROOT = Path(__file__).resolve().parents[1]
PROC = ROOT / "05_processed"
TABLE = ROOT / "10_tables"
FIG = ROOT / "09_figures"
RAW = ROOT / "01_raw_data" / "precise_mg1655" / "gene_info_updated.csv"


def ensure_diamond_output() -> None:
    """Run the direct search when the packaged tabular result is absent."""
    out = PROC / "ecoli_vs_human_diamond.tsv"
    if out.exists() and out.stat().st_size > 0:
        return
    diamond = os.environ.get("DIAMOND_BIN") or shutil.which("diamond")
    if not diamond:
        raise RuntimeError("DIAMOND not found. Install it or set DIAMOND_BIN=/path/to/diamond")
    ext = ROOT / "01_raw_data" / "extensions"
    human = ext / "human_reference_proteome_uniprot_static.fasta"
    ecoli = ext / "ecoli_K12_proteome.fasta"
    if not human.exists() or not ecoli.exists():
        raise FileNotFoundError("Uncompressed UniProt FASTA inputs are required in 01_raw_data/extensions")
    db = PROC / "human_reference_static"
    subprocess.run([diamond, "makedb", "--in", str(human), "--db", str(db)], check=True)
    subprocess.run([
        diamond, "blastp", "--query", str(ecoli), "--db", str(db) + ".dmnd", "--out", str(out),
        "--sensitive", "--max-target-seqs", "1", "--evalue", "1e-3", "--query-cover", "30",
        "--subject-cover", "30", "--outfmt", "6", "qseqid", "sseqid", "pident", "length",
        "qlen", "slen", "qcovhsp", "scovhsp", "evalue", "bitscore",
    ], check=True)


def accession(text: str) -> str:
    parts = str(text).split("|")
    return parts[1] if len(parts) >= 3 else parts[0]


def main() -> None:
    ensure_diamond_output()
    sns.set_theme(style="whitegrid", context="paper")
    font_path = Path("/tmp/ecoli_fonts/NotoSansCJKsc-Regular.otf")
    if font_path.exists():
        font_manager.fontManager.addfont(str(font_path))
        plt.rcParams["font.family"] = "Noto Sans CJK SC"
        plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC"]
    plt.rcParams["axes.unicode_minus"] = False
    cols = ["qseqid", "sseqid", "pident", "alignment_length", "qlen", "slen",
            "qcovhsp", "scovhsp", "evalue", "bitscore"]
    hits = pd.read_csv(PROC / "ecoli_vs_human_diamond.tsv", sep="\t", names=cols)
    hits["ecoli_uniprot"] = hits.qseqid.map(accession)
    hits["human_uniprot"] = hits.sseqid.map(accession)
    hits["close_human_homolog"] = (
        hits.evalue.le(1e-5) & hits.pident.ge(30) & hits.qcovhsp.ge(50)
    ).astype(int)

    gene = pd.read_csv(RAW).rename(columns={"Unnamed: 0": "b_number", "uniprot": "ecoli_uniprot"})
    gene = gene[["b_number", "gene_name", "ecoli_uniprot"]]
    mapped = gene.merge(hits.drop(columns="qseqid"), on="ecoli_uniprot", how="left")
    mapped["close_human_homolog"] = mapped.close_human_homolog.fillna(0).astype(int)
    mapped["no_close_human_homolog"] = 1 - mapped.close_human_homolog
    mapped["human_homology_screen"] = np.where(
        mapped.close_human_homolog.eq(1),
        "close_homolog_by_prespecified_threshold",
        np.where(mapped.human_uniprot.notna(), "weak_or_partial_hit_only", "no_hit_at_search_threshold"),
    )
    mapped.to_csv(TABLE / "direct_human_protein_homology_screen_all_genes.tsv", sep="\t", index=False)

    rank_path = TABLE / "drug_target_bioinformatic_prioritization_proxies.tsv"
    rank = pd.read_csv(rank_path, sep="\t")
    keep = ["b_number", "ecoli_uniprot", "human_uniprot", "pident", "qcovhsp", "scovhsp",
            "evalue", "bitscore", "close_human_homolog", "no_close_human_homolog",
            "human_homology_screen"]
    rank = rank.drop(columns=[c for c in keep[1:] if c in rank.columns], errors="ignore")
    rank = rank.merge(mapped[keep], on="b_number", how="left")
    rank["close_human_homolog"] = rank.close_human_homolog.fillna(0).astype(int)
    rank["no_close_human_homolog"] = 1 - rank.close_human_homolog
    rank["low_human_similarity_evidence"] = rank.human_homology_screen.fillna("unmapped_ecoli_protein")
    rank["target_score_with_human_filter"] = (
        0.95 * rank.target_prioritization_score + 0.05 * rank.no_close_human_homolog
    )
    rank["evidence_boundary"] = (
        "bioinformatic prioritization plus direct sequence screen only; no pocket, inhibitor, "
        "permeability, toxicity, microbiome-selectivity or infection-model validation"
    )
    rank = rank.sort_values(["target_score_with_human_filter", "target_prioritization_score"], ascending=False)
    rank.to_csv(rank_path, sep="\t", index=False)

    summary = pd.DataFrame([
        {"population": "all_mapped_K12_proteins", "n": len(mapped),
         "n_close_human_homolog": int(mapped.close_human_homolog.sum()),
         "fraction_close_human_homolog": float(mapped.close_human_homolog.mean())},
        {"population": "core_essential_drug_proxy_candidates", "n": len(rank),
         "n_close_human_homolog": int(rank.close_human_homolog.sum()),
         "fraction_close_human_homolog": float(rank.close_human_homolog.mean())},
    ])
    summary.to_csv(TABLE / "direct_human_homology_screen_summary.tsv", sep="\t", index=False)

    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))
    plot = summary.copy()
    plot["percent"] = 100 * plot.fraction_close_human_homolog
    sns.barplot(data=plot, x="population", y="percent", color="#0072B2", ax=axes[0])
    axes[0].tick_params(axis="x", labelrotation=0)
    axes[0].set_xticks([0, 1], ["K-12 全蛋白", "核心必需候选"])
    axes[0].set_ylabel("具有近缘人源同源蛋白的比例 (%)")
    axes[0].set_xlabel("")
    top = rank.head(20).sort_values("target_score_with_human_filter")
    colors = np.where(top.close_human_homolog.eq(1), "#D55E00", "#009E73")
    axes[1].barh(top.gene_name, top.target_score_with_human_filter, color=colors)
    axes[1].set_xlabel("加入人源同源性过滤后的综合优先级")
    axes[1].set_ylabel("基因")
    axes[1].set_title("绿色：无近缘人源同源；橙色：有近缘同源")
    fig.suptitle("直接蛋白序列同源性筛查与候选药靶优先级", fontsize=13, weight="bold")
    fig.tight_layout()
    fig.savefig(FIG / "Figure13_direct_human_homology_and_target_ranking.png", dpi=300, bbox_inches="tight")
    fig.savefig(FIG / "Figure13_direct_human_homology_and_target_ranking.pdf", bbox_inches="tight")
    plt.close(fig)

    print(summary.to_string(index=False))
    print("\nTop 20 candidates after direct human-homology filter:")
    print(rank[["b_number", "gene_name", "target_score_with_human_filter", "close_human_homolog",
                "human_uniprot", "pident", "qcovhsp"]].head(20).to_string(index=False))


if __name__ == "__main__":
    main()
