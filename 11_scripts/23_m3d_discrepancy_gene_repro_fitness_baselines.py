#!/usr/bin/env python3
"""Final reviewer-facing analyses: M3D discrepancy, gene-level replication, fitness baselines.

This script is deterministic and writes analysis-ready tables plus Figures S9-S11.
It deliberately reports weak or null replication without filtering by significance.
"""
from __future__ import annotations

import gzip
import os
import re
import shutil
import subprocess
import tarfile
import urllib.request
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import SplineTransformer, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "01_raw_data"
MAP = ROOT / "03_mapping"
PROCESSED = ROOT / "05_processed"
METRICS = ROOT / "06_metrics"
MODELS = ROOT / "07_models"
TABLES = ROOT / "10_tables"
FIGS = ROOT / "09_figures"
PUBSUP = ROOT / "15_figures_1200dpi" / "supplementary"
SUBFIG = ROOT / "14_submission_package" / "figures"
SEED = 2026
NCBI_BASE = "https://ftp.ncbi.nlm.nih.gov/genomes/all/GCF/000/009/045/GCF_000009045.1_ASM904v1/"
DIAMOND_URL = "https://github.com/bbuchfink/diamond/releases/download/v2.1.9/diamond-linux64.tar.gz"

for p in [MAP, MODELS, TABLES, FIGS, PUBSUP, SUBFIG]:
    p.mkdir(parents=True, exist_ok=True)


def bh(p):
    p = np.asarray(p, float)
    order = np.argsort(p)
    q = np.empty_like(p)
    q[order] = np.minimum.accumulate((p[order] * len(p) / np.arange(1, len(p) + 1))[::-1])[::-1]
    return np.minimum(q, 1.0)


def download_if_missing(url: str, target: Path):
    if target.exists() and target.stat().st_size > 0:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(target.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "Ecoli-expression-constraint-reproducibility/1.0"})
    with urllib.request.urlopen(req, timeout=120) as src, tmp.open("wb") as dst:
        shutil.copyfileobj(src, dst)
    tmp.replace(target)


def read_gene_matrix(path: Path):
    d = pd.read_csv(path, sep="\t")
    ids = d.iloc[:, 0].astype(str)
    x = d.iloc[:, 1:].apply(pd.to_numeric, errors="coerce")
    x.index = ids
    return x


def pca_scores(x: pd.DataFrame, label: str, genetic_cols: set[str] | None = None):
    # Conditions are observations; genes are standardized features within each platform.
    z = x.T.replace([np.inf, -np.inf], np.nan)
    z = z.loc[:, z.notna().sum() >= max(3, int(0.8 * len(z)))]
    z = z.fillna(z.median())
    arr = StandardScaler().fit_transform(z)
    pc = PCA(n_components=2, random_state=SEED)
    score = pc.fit_transform(arr)
    out = pd.DataFrame({"dataset": label, "condition": z.index, "PC1": score[:, 0], "PC2": score[:, 1]})
    out["explicit_genetic_perturbation"] = out.condition.isin(genetic_cols or set())
    summary = pd.DataFrame({
        "dataset": [label, label], "component": ["PC1", "PC2"],
        "explained_variance_ratio": pc.explained_variance_ratio_[:2],
        "n_conditions": len(z), "n_genes": z.shape[1],
    })
    return out, summary


def platform_discrepancy():
    precise = read_gene_matrix(PROCESSED / "precise_mg1655_condition_median.tsv.gz")
    m3d = read_gene_matrix(PROCESSED / "m3d_build6_466_experiment_gene_expression.tsv.gz")
    m3d_ng = read_gene_matrix(PROCESSED / "m3d_build6_251_no_annotated_genetic_perturbation_expression.tsv.gz")
    genetic = set(m3d.columns) - set(m3d_ng.columns)

    pca_p, ps_p = pca_scores(precise, "PRECISE RNA-seq")
    pca_m, ps_m = pca_scores(m3d, "M3D microarray", genetic)
    pd.concat([pca_p, pca_m], ignore_index=True).to_csv(TABLES / "m3d_failure_mode_pca_scores.tsv.gz", sep="\t", index=False, compression="gzip")
    pd.concat([ps_p, ps_m], ignore_index=True).to_csv(TABLES / "m3d_failure_mode_pca_summary.tsv", sep="\t", index=False)

    # Per-condition measurement spread and lower-tail compression proxy.
    spread = []
    for name, x in [("PRECISE RNA-seq", precise), ("M3D microarray", m3d), ("M3D no explicit genetic perturbation", m3d_ng)]:
        for c in x.columns:
            v = x[c].dropna().to_numpy()
            q05, q25, q75, q95 = np.quantile(v, [.05, .25, .75, .95])
            spread.append({"dataset": name, "condition": c, "q95_minus_q05": q95-q05,
                           "q25_minus_q05": q25-q05, "iqr": q75-q25,
                           "lower_tail_to_iqr": (q25-q05)/(q75-q25) if q75 > q25 else np.nan})
    spread = pd.DataFrame(spread)
    spread.to_csv(TABLES / "m3d_failure_mode_condition_dynamic_range.tsv", sep="\t", index=False)

    # Mean-variance curves use within-platform expression quantiles, avoiding unit equivalence assumptions.
    bins = []
    for name, x in [("PRECISE RNA-seq", precise), ("M3D microarray", m3d), ("M3D no explicit genetic perturbation", m3d_ng)]:
        gm = x.median(axis=1)
        gmad = x.sub(gm, axis=0).abs().median(axis=1)
        z = pd.DataFrame({"median": gm, "mad": gmad}).dropna()
        z["expression_quantile"] = pd.qcut(z["median"].rank(method="first"), 20, labels=False) + 1
        z["mad_z"] = (z.mad - z.mad.mean()) / z.mad.std(ddof=0)
        for b, g in z.groupby("expression_quantile"):
            bins.append({"dataset": name, "expression_quantile": int(b), "n_genes": len(g),
                         "median_expression": g["median"].median(), "median_mad": g.mad.median(),
                         "median_within_platform_mad_z": g.mad_z.median()})
    bins = pd.DataFrame(bins)
    bins.to_csv(TABLES / "m3d_failure_mode_mean_variance_bins.tsv", sep="\t", index=False)

    comp = pd.DataFrame([
        {"dataset": "PRECISE RNA-seq", "category": "wild-type MG1655 accepted conditions", "n_conditions": precise.shape[1]},
        {"dataset": "M3D microarray", "category": "no explicit genetic perturbation annotation", "n_conditions": m3d_ng.shape[1]},
        {"dataset": "M3D microarray", "category": "explicit genetic perturbation annotation", "n_conditions": len(genetic)},
    ])
    comp.to_csv(TABLES / "m3d_failure_mode_condition_composition.tsv", sep="\t", index=False)

    effects = pd.read_csv(TABLES / "independent_crossplatform_crossspecies_replication.tsv", sep="\t")
    effects = effects[
        effects.dataset.str.contains("PRECISE|M3D", regex=True)
        & (effects.analysis == "primary")
        & effects.metric.isin(["adjusted_mad", "adjusted_ocer"])
    ].copy()

    sns.set_theme(style="whitegrid", context="paper")
    fig, ax = plt.subplots(3, 2, figsize=(8.3, 10.2))
    for a, d, title in [(ax[0,0], pca_p, "A  PRECISE: condition PCA"), (ax[0,1], pca_m, "B  M3D: condition PCA")]:
        if title.startswith("B"):
            sns.scatterplot(data=d, x="PC1", y="PC2", hue="explicit_genetic_perturbation", palette={False:"#4C78A8", True:"#E45756"}, s=18, alpha=.65, linewidth=0, ax=a)
            a.legend(title="Explicit genetic\nperturbation", fontsize=6, title_fontsize=6)
        else:
            a.scatter(d.PC1, d.PC2, s=14, alpha=.55, color="#4C78A8", edgecolor="none")
        a.set_title(title, loc="left", fontweight="bold")
    sns.boxplot(data=spread, x="dataset", y="q95_minus_q05", hue="dataset", legend=False, showfliers=False, ax=ax[1,0], palette="Set2")
    ax[1,0].set_title("C  Per-condition gene-expression spread", loc="left", fontweight="bold")
    ax[1,0].set_xlabel(""); ax[1,0].tick_params(axis="x", rotation=22, labelsize=6)
    for name, g in bins.groupby("dataset"):
        ax[1,1].plot(g.expression_quantile, g.median_within_platform_mad_z, marker="o", ms=2.5, lw=1.1, label=name)
    ax[1,1].set_title("D  Mean–MAD relationship", loc="left", fontweight="bold")
    ax[1,1].set_xlabel("Within-platform expression quantile"); ax[1,1].set_ylabel("Median MAD z-score")
    ax[1,1].legend(fontsize=5.5)
    pivot = comp.pivot(index="dataset", columns="category", values="n_conditions").fillna(0)
    pivot.plot(kind="bar", stacked=True, color=["#72B7B2", "#E45756", "#4C78A8"], ax=ax[2,0], legend=False)
    ax[2,0].set_title("E  Condition composition", loc="left", fontweight="bold")
    ax[2,0].set_xlabel(""); ax[2,0].tick_params(axis="x", rotation=15, labelsize=7)
    ax[2,0].legend(pivot.columns, fontsize=5.2, loc="upper right", frameon=True)
    ep = effects.pivot(index="dataset", columns="metric", values="median_difference_E_minus_NE")
    ep.plot(kind="bar", color=["#4C78A8", "#F58518"], ax=ax[2,1])
    ax[2,1].axhline(0, color="black", lw=.7)
    ax[2,1].set_title("F  Adjusted group effects", loc="left", fontweight="bold")
    ax[2,1].set_ylabel("Essential − nonessential"); ax[2,1].set_xlabel("")
    ax[2,1].tick_params(axis="x", rotation=20, labelsize=6); ax[2,1].legend(title="Metric", fontsize=6, title_fontsize=6)
    fig.tight_layout()
    fig.savefig(FIGS / "FigureS9_m3d_failure_mode_analysis.pdf", bbox_inches="tight")
    fig.savefig(FIGS / "FigureS9_m3d_failure_mode_analysis.png", dpi=300, bbox_inches="tight")
    fig.savefig(PUBSUP / "FigureS9_m3d_failure_mode_analysis_1200dpi.tiff", dpi=1200, pil_kwargs={"compression":"tiff_lzw"}, bbox_inches="tight")
    fig.savefig(PUBSUP / "FigureS9_m3d_failure_mode_analysis_vector.pdf", bbox_inches="tight")
    shutil.copy2(FIGS / "FigureS9_m3d_failure_mode_analysis.png", SUBFIG / "FigureS9_m3d_failure_mode_analysis.png")
    shutil.copy2(PUBSUP / "FigureS9_m3d_failure_mode_analysis_1200dpi.tiff", SUBFIG / "FigureS9_m3d_failure_mode_analysis.tiff")
    shutil.copy2(PUBSUP / "FigureS9_m3d_failure_mode_analysis_vector.pdf", SUBFIG / "FigureS9_m3d_failure_mode_analysis.pdf")
    plt.close(fig)
    # Re-copy the verified pre-close TIFF because some Pillow/libtiff builds
    # finalize LZW state on figure close and can alter the original stream.
    shutil.copy2(SUBFIG / "FigureS9_m3d_failure_mode_analysis.tiff", PUBSUP / "FigureS9_m3d_failure_mode_analysis_1200dpi.tiff")
    return precise, m3d, m3d_ng


def ensure_diamond() -> Path:
    found = shutil.which("diamond")
    if found:
        return Path(found)
    cache = ROOT / "01_raw_data" / "software_sources"
    archive = cache / "diamond-linux64-v2.1.9.tar.gz"
    download_if_missing(DIAMOND_URL, archive)
    tool_dir = ROOT / ".analysis_tools" / "diamond-2.1.9"
    binary = tool_dir / "diamond"
    if not binary.exists():
        tool_dir.mkdir(parents=True, exist_ok=True)
        with tarfile.open(archive, "r:gz") as tf:
            member = next(m for m in tf.getmembers() if Path(m.name).name == "diamond")
            member.name = "diamond"
            tf.extract(member, tool_dir)
        binary.chmod(0o755)
    return binary


def parse_ecoli_fasta_gene_map(fasta: Path, features: pd.DataFrame):
    gene_to_b = features.dropna(subset=["gene_name"]).groupby("gene_name").b_number.agg(list).to_dict()
    out = {}
    with fasta.open() as fh:
        for line in fh:
            if line.startswith(">"):
                seqid = line[1:].split()[0]
                m = re.search(r"\bGN=([^ ]+)", line)
                if m and len(gene_to_b.get(m.group(1), [])) == 1:
                    out[seqid] = gene_to_b[m.group(1)][0]
    return out


def reciprocal_best_hits(features: pd.DataFrame):
    cached = MAP / "ecoli_bsubtilis_reciprocal_best_hits.tsv"
    if cached.exists() and os.environ.get("REBUILD_ORTHOLOGS", "0") != "1":
        return pd.read_csv(cached, sep="\t")
    rawdir = RAW / "cross_species_bsubtilis"
    faa_gz = rawdir / "GCF_000009045.1_ASM904v1_protein.faa.gz"
    ft_gz = rawdir / "GCF_000009045.1_ASM904v1_feature_table.txt.gz"
    download_if_missing(NCBI_BASE + faa_gz.name, faa_gz)
    download_if_missing(NCBI_BASE + ft_gz.name, ft_gz)
    ecoli_faa = RAW / "extensions" / "ecoli_K12_proteome.fasta"
    diamond = ensure_diamond()
    work = ROOT / ".analysis_tools" / "rbh_work"
    work.mkdir(parents=True, exist_ok=True)
    bsub_faa = work / "bsub.faa"
    if not bsub_faa.exists():
        with gzip.open(faa_gz, "rb") as src, bsub_faa.open("wb") as dst:
            shutil.copyfileobj(src, dst)
    cmds = [
        [str(diamond), "makedb", "--quiet", "--in", str(ecoli_faa), "-d", str(work / "ecoli")],
        [str(diamond), "makedb", "--quiet", "--in", str(bsub_faa), "-d", str(work / "bsub")],
        [str(diamond), "blastp", "--quiet", "-q", str(bsub_faa), "-d", str(work / "ecoli"), "-o", str(work / "b2e.tsv"), "--outfmt", "6", "qseqid", "sseqid", "pident", "length", "qlen", "slen", "evalue", "bitscore", "--max-target-seqs", "1", "--evalue", "1e-5"],
        [str(diamond), "blastp", "--quiet", "-q", str(ecoli_faa), "-d", str(work / "bsub"), "-o", str(work / "e2b.tsv"), "--outfmt", "6", "qseqid", "sseqid", "pident", "length", "qlen", "slen", "evalue", "bitscore", "--max-target-seqs", "1", "--evalue", "1e-5"],
    ]
    for c in cmds:
        subprocess.run(c, check=True)
    cols = ["qseqid", "sseqid", "pident", "length", "qlen", "slen", "evalue", "bitscore"]
    b2e = pd.read_csv(work / "b2e.tsv", sep="\t", names=cols)
    e2b = pd.read_csv(work / "e2b.tsv", sep="\t", names=cols)
    e2b_best = dict(zip(e2b.qseqid, e2b.sseqid))
    b2e = b2e[b2e.apply(lambda r: e2b_best.get(r.sseqid) == r.qseqid, axis=1)].copy()
    b2e["qcov"] = b2e.length / b2e.qlen
    b2e["scov"] = b2e.length / b2e.slen
    b2e = b2e[(b2e.pident >= 25) & (b2e.qcov >= .5) & (b2e.scov >= .5)]
    ft = pd.read_csv(ft_gz, sep="\t", compression="gzip", dtype=str)
    ft.columns = [c.lstrip("# ") for c in ft.columns]
    acc_to_bsu = ft.loc[(ft["feature"] == "CDS") & ft.product_accession.notna(), ["product_accession", "locus_tag", "symbol"]].drop_duplicates("product_accession")
    ecoli_map = parse_ecoli_fasta_gene_map(ecoli_faa, features)
    b2e["b_number"] = b2e.sseqid.map(ecoli_map)
    b2e = b2e.merge(acc_to_bsu, left_on="qseqid", right_on="product_accession", how="left")
    b2e["BSU_number"] = b2e.locus_tag.str.replace("_", "", regex=False)
    out = b2e.rename(columns={"pident":"percent_identity", "length":"alignment_length", "evalue":"e_value", "bitscore":"bit_score"})[
        ["b_number", "BSU_number", "symbol", "sseqid", "qseqid", "percent_identity", "alignment_length", "qlen", "slen", "qcov", "scov", "e_value", "bit_score"]
    ].dropna(subset=["b_number", "BSU_number"]).drop_duplicates(["b_number", "BSU_number"])
    out.to_csv(cached, sep="\t", index=False)
    return out


def overlap_stats(a: pd.Series, b: pd.Series, fraction=.10):
    z = pd.concat([a.rename("a"), b.rename("b")], axis=1).dropna()
    n = len(z); k = max(1, int(np.ceil(n * fraction)))
    sa = set(z.nsmallest(k, "a").index); sb = set(z.nsmallest(k, "b").index)
    ov = len(sa & sb); expected = k*k/n
    p = stats.hypergeom.sf(ov-1, n, k, k)
    return n, k, ov, ov/len(sa|sb), ov/expected, p


def gene_level_repro(features: pd.DataFrame):
    p = features.set_index("b_number")
    m = pd.read_csv(METRICS / "m3d_build6_expression_constraint_metrics.tsv", sep="\t").set_index("b_number")
    mn = pd.read_csv(METRICS / "m3d_build6_no_annotated_genetic_perturbation_metrics.tsv", sep="\t").set_index("b_number")
    b = pd.read_csv(METRICS / "gse27219_bsubtilis_expression_constraint_metrics.tsv", sep="\t").set_index("BSU_number")
    rbh = reciprocal_best_hits(features)
    rows, overlaps = [], []

    comparisons = [("PRECISE vs M3D all", p, m, "b_number"), ("PRECISE vs M3D no explicit genetic perturbation", p, mn, "b_number")]
    cross = rbh.set_index("b_number").join(p[["adjusted_mad", "adjusted_ocer"]].add_prefix("ecoli_"), how="inner")
    cross = cross.join(b[["adjusted_mad", "adjusted_ocer"]].add_prefix("bsub_"), on="BSU_number", how="inner")
    cross.to_csv(PROCESSED / "ecoli_bsubtilis_rbh_constraint_metrics.tsv", sep="\t")
    for name, x, y, _ in comparisons:
        for metric in ["adjusted_mad", "adjusted_ocer"]:
            z = x[[metric]].join(y[[metric]], lsuffix="_precise", rsuffix="_external", how="inner").dropna()
            rho, pv = stats.spearmanr(z.iloc[:,0], z.iloc[:,1])
            rows.append({"comparison": name, "metric": metric, "n_pairs": len(z), "spearman_rho": rho, "p_value": pv})
            n,k,ov,jac,fold,hp=overlap_stats(z.iloc[:,0], z.iloc[:,1])
            overlaps.append({"comparison":name,"metric":metric,"n_pairs":n,"top_decile_size_each":k,"observed_overlap":ov,"jaccard":jac,"fold_over_random":fold,"hypergeometric_p":hp})
    for metric in ["adjusted_mad", "adjusted_ocer"]:
        z = cross[[f"ecoli_{metric}", f"bsub_{metric}"]].dropna()
        rho,pv=stats.spearmanr(z.iloc[:,0],z.iloc[:,1])
        name="PRECISE E. coli vs B. subtilis RBH"
        rows.append({"comparison":name,"metric":metric,"n_pairs":len(z),"spearman_rho":rho,"p_value":pv})
        n,k,ov,jac,fold,hp=overlap_stats(z.iloc[:,0],z.iloc[:,1])
        overlaps.append({"comparison":name,"metric":metric,"n_pairs":n,"top_decile_size_each":k,"observed_overlap":ov,"jaccard":jac,"fold_over_random":fold,"hypergeometric_p":hp})
    corr=pd.DataFrame(rows); corr["fdr_bh"]=bh(corr.p_value)
    ov=pd.DataFrame(overlaps); ov["fdr_bh"]=bh(ov.hypergeometric_p)
    corr.to_csv(TABLES / "gene_level_constraint_reproducibility.tsv",sep="\t",index=False)
    ov.to_csv(TABLES / "top_decile_constraint_overlap.tsv",sep="\t",index=False)

    sns.set_theme(style="whitegrid",context="paper")
    fig,ax=plt.subplots(2,2,figsize=(8.3,7.3))
    z1=p[["adjusted_mad"]].join(m[["adjusted_mad"]],lsuffix="_p",rsuffix="_m").dropna()
    z2=p[["adjusted_ocer"]].join(m[["adjusted_ocer"]],lsuffix="_p",rsuffix="_m").dropna()
    for a,z,title in [(ax[0,0],z1,"A  PRECISE vs M3D: adjusted MAD"),(ax[0,1],z2,"B  PRECISE vs M3D: adjusted OCER")]:
        a.hexbin(z.iloc[:,0],z.iloc[:,1],gridsize=35,mincnt=1,cmap="viridis",bins="log")
        rho=stats.spearmanr(z.iloc[:,0],z.iloc[:,1]).statistic
        a.set_title(title,loc="left",fontweight="bold");a.set_xlabel("PRECISE");a.set_ylabel("M3D");a.text(.03,.94,f"n={len(z):,}; ρ={rho:.3f}",transform=a.transAxes,va="top")
    for a,metric,title in [(ax[1,0],"adjusted_mad","C  E. coli–B. subtilis RBH: MAD"),(ax[1,1],"adjusted_ocer","D  Top-decile overlap")]:
        if metric=="adjusted_mad":
            z=cross[["ecoli_adjusted_mad","bsub_adjusted_mad"]].dropna()
            a.hexbin(z.iloc[:,0],z.iloc[:,1],gridsize=28,mincnt=1,cmap="magma",bins="log")
            rho=stats.spearmanr(z.iloc[:,0],z.iloc[:,1]).statistic
            a.set_xlabel("E. coli adjusted MAD");a.set_ylabel("B. subtilis adjusted MAD");a.text(.03,.94,f"n={len(z):,}; ρ={rho:.3f}",transform=a.transAxes,va="top")
        else:
            q=ov.copy(); q["label"]=q.comparison.str.replace("PRECISE E. coli vs ","",regex=False).str.replace("PRECISE vs ","",regex=False)+"\n"+q.metric.str.replace("adjusted_","")
            sns.barplot(data=q,x="fold_over_random",y="label",color="#4C78A8",ax=a)
            a.axvline(1,color="black",lw=.8,ls="--");a.set_xlabel("Observed overlap / random expectation");a.set_ylabel("")
        a.set_title(title,loc="left",fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGS/"FigureS10_gene_level_constraint_reproducibility.pdf",bbox_inches="tight")
    fig.savefig(FIGS/"FigureS10_gene_level_constraint_reproducibility.png",dpi=300,bbox_inches="tight")
    fig.savefig(PUBSUP/"FigureS10_gene_level_constraint_reproducibility_1200dpi.tiff",dpi=1200,pil_kwargs={"compression":"tiff_lzw"},bbox_inches="tight")
    fig.savefig(PUBSUP/"FigureS10_gene_level_constraint_reproducibility_vector.pdf",bbox_inches="tight")
    shutil.copy2(FIGS/"FigureS10_gene_level_constraint_reproducibility.png",SUBFIG/"FigureS10_gene_level_constraint_reproducibility.png")
    shutil.copy2(PUBSUP/"FigureS10_gene_level_constraint_reproducibility_1200dpi.tiff",SUBFIG/"FigureS10_gene_level_constraint_reproducibility.tiff")
    shutil.copy2(PUBSUP/"FigureS10_gene_level_constraint_reproducibility_vector.pdf",SUBFIG/"FigureS10_gene_level_constraint_reproducibility.pdf")
    plt.close(fig)
    shutil.copy2(SUBFIG/"FigureS10_gene_level_constraint_reproducibility.tiff",PUBSUP/"FigureS10_gene_level_constraint_reproducibility_1200dpi.tiff")
    return corr,ov


def fold_adjustment(train: pd.DataFrame, test: pd.DataFrame, outcome: str):
    """Training-fold-only spline residualization for the Silvis validation."""
    ok_train = train[["median_expr", outcome]].notna().all(axis=1) & train[outcome].ge(0)
    ok_test = test[["median_expr", outcome]].notna().all(axis=1) & test[outcome].ge(0)
    pipe = Pipeline([
        ("spline", SplineTransformer(n_knots=8, degree=3, include_bias=False)),
        ("scale", StandardScaler()),
        ("ridge", Ridge(alpha=10.0)),
    ])
    x_train = train.loc[ok_train, ["median_expr"]].to_numpy(float)
    y_train = np.log1p(train.loc[ok_train, outcome].to_numpy(float))
    pipe.fit(x_train, y_train)
    train_resid = pd.Series(np.nan, index=train.index, dtype=float)
    test_resid = pd.Series(np.nan, index=test.index, dtype=float)
    train_resid.loc[ok_train] = y_train - pipe.predict(x_train)
    if ok_test.any():
        x_test = test.loc[ok_test, ["median_expr"]].to_numpy(float)
        y_test = np.log1p(test.loc[ok_test, outcome].to_numpy(float))
        test_resid.loc[ok_test] = y_test - pipe.predict(x_test)
    return train_resid, test_resid


def add_fold_constraint_features(train: pd.DataFrame, test: pd.DataFrame):
    train = train.copy(); test = test.copy()
    for raw, target in [("mad", "fold_adjusted_mad"), ("ocer", "fold_adjusted_ocer")]:
        train[target], test[target] = fold_adjustment(train, test, raw)
    return train, test


def fitness_baselines(features: pd.DataFrame, n_splits=200):
    z=features[features.label_main.isin(["core_essential","high_conf_nonessential"])].copy()
    z=z.dropna(subset=["silvis_induced_loss","median_expr","mad","ocer","operon"]).reset_index(drop=True)
    z["essentiality_binary"]=(z.label_main=="core_essential").astype(int)
    static_feature_sets={
        "M0_expression": ["median_expr"],
        "M1_expression_plus_essentiality": ["median_expr","essentiality_binary"],
        "M2_expression_plus_constraint": ["median_expr","fold_adjusted_mad","fold_adjusted_ocer"],
        "M3_expression_essentiality_constraint": ["median_expr","essentiality_binary","fold_adjusted_mad","fold_adjusted_ocer"],
        "M4_full_mechanistic": ["median_expr","essentiality_binary","fold_adjusted_mad","fold_adjusted_ocer","gene_length","ribosomal","log10_protein_abundance_ppm","n_unique_regulators","imodulon_max_abs_z","in_curated_multiprotein_complex","pangenome_core"],
    }
    cv=GroupShuffleSplit(n_splits=n_splits,test_size=.25,random_state=SEED)
    rows=[]
    for split,(tr,te) in enumerate(cv.split(z,groups=z.operon),1):
        train,test=add_fold_constraint_features(z.loc[tr], z.loc[te])
        for name,cols in static_feature_sets.items():
            pipe=Pipeline([("impute",SimpleImputer(strategy="median",add_indicator=True)),("scale",StandardScaler()),("ridge",Ridge(alpha=10.0))])
            pipe.fit(train[cols],train["silvis_induced_loss"])
            pred=pipe.predict(test[cols]); y=test["silvis_induced_loss"].to_numpy()
            rows.append({"split":split,"model":name,"n_train":len(tr),"n_test":len(te),"spearman":stats.spearmanr(y,pred).statistic,"r2":r2_score(y,pred),"rmse":mean_squared_error(y,pred)**.5,"mae":mean_absolute_error(y,pred)})
    out=pd.DataFrame(rows); out.to_csv(MODELS/"silvis_fitness_baseline_decomposition_200_splits.tsv",sep="\t",index=False)
    summ=[]
    for (model),g in out.groupby("model"):
        for metric in ["spearman","r2","rmse","mae"]:
            summ.append({"model":model,"metric":metric,"median":g[metric].median(),"q025":g[metric].quantile(.025),"q975":g[metric].quantile(.975),"n_splits":len(g),"n_genes":len(z)})
    summ=pd.DataFrame(summ);summ.to_csv(TABLES/"silvis_fitness_baseline_decomposition_summary.tsv",sep="\t",index=False)
    wide=out.pivot(index="split",columns="model",values=["spearman","r2","rmse","mae"])
    tests=[]
    comparisons=[("M2_expression_plus_constraint","M0_expression"),("M3_expression_essentiality_constraint","M1_expression_plus_essentiality"),("M4_full_mechanistic","M1_expression_plus_essentiality")]
    for new,base in comparisons:
        for metric in ["spearman","r2","rmse","mae"]:
            delta=wide[(metric,new)]-wide[(metric,base)]
            if metric in ["rmse","mae"]: delta=-delta
            tests.append({"new_model":new,"baseline_model":base,"metric":metric,"improvement_definition":"higher correlation/R2 or lower error","median_improvement":delta.median(),"q025":delta.quantile(.025),"q975":delta.quantile(.975),"fraction_splits_improved":(delta>0).mean(),"inference":"descriptive repeated GroupShuffleSplit distribution; no split-level P value"})
    tests=pd.DataFrame(tests);tests.to_csv(TABLES/"silvis_constraint_increment_tests.tsv",sep="\t",index=False)

    sns.set_theme(style="whitegrid",context="paper")
    fig,ax=plt.subplots(1,2,figsize=(8.3,3.8))
    order=list(static_feature_sets)
    sns.boxplot(data=out,x="model",y="spearman",order=order,showfliers=False,color="#72B7B2",ax=ax[0])
    ax[0].set_title("A  Operon-grouped Silvis prediction",loc="left",fontweight="bold");ax[0].set_xlabel("");ax[0].set_ylabel("Held-out Spearman ρ");ax[0].tick_params(axis="x",rotation=28,labelsize=6)
    q=tests[(tests.metric=="spearman")].copy();q["comparison"]=q.new_model.str.slice(0,2)+" vs "+q.baseline_model.str.slice(0,2)
    lo=q.median_improvement-q.q025;hi=q.q975-q.median_improvement
    ax[1].errorbar(q.median_improvement,q.comparison,xerr=np.vstack([lo,hi]),fmt="o",color="#E45756",capsize=3)
    ax[1].axvline(0,color="black",lw=.8);ax[1].set_xlabel("Median paired improvement in Spearman ρ");ax[1].set_ylabel("")
    ax[1].set_title("B  Increment beyond matched baseline",loc="left",fontweight="bold")
    fig.tight_layout()
    fig.savefig(FIGS/"FigureS11_silvis_fitness_baseline_decomposition.pdf",bbox_inches="tight")
    fig.savefig(FIGS/"FigureS11_silvis_fitness_baseline_decomposition.png",dpi=300,bbox_inches="tight")
    fig.savefig(PUBSUP/"FigureS11_silvis_fitness_baseline_decomposition_1200dpi.tiff",dpi=1200,pil_kwargs={"compression":"tiff_lzw"},bbox_inches="tight")
    fig.savefig(PUBSUP/"FigureS11_silvis_fitness_baseline_decomposition_vector.pdf",bbox_inches="tight")
    shutil.copy2(FIGS/"FigureS11_silvis_fitness_baseline_decomposition.png",SUBFIG/"FigureS11_silvis_fitness_baseline_decomposition.png")
    shutil.copy2(PUBSUP/"FigureS11_silvis_fitness_baseline_decomposition_1200dpi.tiff",SUBFIG/"FigureS11_silvis_fitness_baseline_decomposition.tiff")
    shutil.copy2(PUBSUP/"FigureS11_silvis_fitness_baseline_decomposition_vector.pdf",SUBFIG/"FigureS11_silvis_fitness_baseline_decomposition.pdf")
    plt.close(fig)
    shutil.copy2(SUBFIG/"FigureS11_silvis_fitness_baseline_decomposition.tiff",PUBSUP/"FigureS11_silvis_fitness_baseline_decomposition_1200dpi.tiff")
    return summ,tests


def main():
    print("1/3 M3D discrepancy analysis")
    platform_discrepancy()
    features=pd.read_csv(METRICS/"integrated_gene_features.tsv",sep="\t")
    print("2/3 gene-level reproducibility and reciprocal-best-hit mapping")
    corr,ov=gene_level_repro(features)
    print(corr.to_string(index=False))
    print("3/3 Silvis fitness baseline decomposition")
    summ,tests=fitness_baselines(features)
    print(summ[summ.metric.isin(["spearman","rmse"])].to_string(index=False))
    print("All final reviewer-facing analyses completed.")


if __name__ == "__main__":
    main()
