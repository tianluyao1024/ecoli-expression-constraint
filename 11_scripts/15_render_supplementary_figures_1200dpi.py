#!/usr/bin/env python3
"""Rasterize the seven vector supplementary figures to LZW TIFF at 1200 dpi."""
from pathlib import Path
import tempfile
import fitz
from PIL import Image
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns

Image.MAX_IMAGE_PIXELS = None

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "15_figures_1200dpi" / "supplementary"


def render(pdf_path: Path) -> Path:
    doc = fitz.open(pdf_path)
    if len(doc) != 1:
        raise ValueError(f"Expected a one-page figure PDF: {pdf_path}")
    pix = doc[0].get_pixmap(matrix=fitz.Matrix(1200 / 72, 1200 / 72), alpha=False)
    target = OUT / (pdf_path.stem.replace("_vector", "") + "_1200dpi.tiff")
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as handle:
        temporary = Path(handle.name)
    try:
        pix.save(temporary)
        with Image.open(temporary) as image:
            image.save(target, format="TIFF", compression="tiff_lzw", dpi=(1200, 1200))
    finally:
        temporary.unlink(missing_ok=True)
    return target


def rebuild_s4_vector(pdf_path: Path) -> None:
    """Rebuild S4 from packaged tables when the historical PDF is empty."""
    genes = pd.read_csv(ROOT / "06_metrics/integrated_gene_features.tsv", sep="\t")
    complexes = pd.read_csv(ROOT / "10_tables/complex_level_coordination.tsv", sep="\t")
    q = genes[genes.label_main.isin(["core_essential", "high_conf_nonessential"])].copy()
    colors = ["#0072B2", "#D55E00"]
    fig, ax = plt.subplots(2, 2, figsize=(10, 8))
    sns.boxplot(data=q, x="label_main", y="log10_protein_abundance_ppm",
                order=["high_conf_nonessential", "core_essential"], palette=colors,
                showfliers=False, ax=ax[0, 0])
    ax[0, 0].set_xticklabels(["Nonessential", "Core essential"])
    ax[0, 0].set_title("Protein abundance (PaxDb)")
    sns.boxplot(data=q, x="in_curated_multiprotein_complex", y="adjusted_mad",
                color="#56B4E9", showfliers=False, ax=ax[0, 1])
    ax[0, 1].set_title("Complex membership and adjusted MAD")
    sample = q.dropna(subset=["log10_protein_abundance_ppm", "adjusted_mad"])
    sample = sample.sample(min(len(sample), 2000), random_state=2026)
    sns.regplot(data=sample, x="log10_protein_abundance_ppm", y="adjusted_mad",
                scatter_kws={"s": 8, "alpha": .25}, line_kws={"color": "black"}, ax=ax[1, 0])
    ax[1, 0].set_title("Protein abundance vs constraint residual")
    coord = complexes.dropna(subset=["median_pairwise_expression_spearman"])
    sns.histplot(coord, x="median_pairwise_expression_spearman", bins=25,
                 color="#009E73", ax=ax[1, 1])
    ax[1, 1].set_title("Within-complex expression coordination")
    for letter, axis in zip("ABCD", ax.flat):
        axis.text(-.12, 1.08, letter, transform=axis.transAxes, fontweight="bold")
    fig.tight_layout()
    fig.savefig(pdf_path, bbox_inches="tight")
    plt.close(fig)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    # Later analysis steps add S8-S14 to this directory; this renderer owns
    # only the seven figures copied by 12_build_plos_publication_figures.py.
    vector_pdfs = sorted(OUT.glob("FigureS[1-7]_*_vector.pdf"))
    if len(vector_pdfs) != 7:
        raise RuntimeError("Run 12_build_plos_publication_figures.py first; seven vector supplementary PDFs are required.")
    s4 = OUT / "FigureS4_protein_and_complex_mechanisms_vector.pdf"
    if not s4.exists() or s4.stat().st_size == 0:
        rebuild_s4_vector(s4)
    for pdf in vector_pdfs:
        out = render(pdf)
        print(out.relative_to(ROOT))
    for leftover in OUT.glob("FigureS*_1200dpi.png"):
        leftover.unlink()


if __name__ == "__main__":
    main()
