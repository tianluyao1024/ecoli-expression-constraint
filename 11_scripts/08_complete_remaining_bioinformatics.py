from __future__ import annotations

import json
import math
import re
import warnings
from collections import defaultdict
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager
import numpy as np
import pandas as pd
import pdfplumber
import seaborn as sns
from scipy import stats
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler, SplineTransformer

warnings.filterwarnings("ignore")

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "01_raw_data"
EXT = RAW / "extensions"
PROC = ROOT / "05_processed"
METRICS = ROOT / "06_metrics"
MODELS = ROOT / "07_models"
VALID = ROOT / "08_validation"
FIG = ROOT / "09_figures"
TABLE = ROOT / "10_tables"
LOG = ROOT / "12_logs"
for p in [PROC, METRICS, MODELS, VALID, FIG, TABLE, LOG]:
    p.mkdir(parents=True, exist_ok=True)

SEED = 20260823
RNG = np.random.default_rng(SEED)
sns.set_theme(style="whitegrid", context="paper")
_cjk_font = Path("/tmp/ecoli_fonts/NotoSansCJKsc-Regular.otf")
if _cjk_font.exists():
    font_manager.fontManager.addfont(str(_cjk_font))
    plt.rcParams["font.family"] = "Noto Sans CJK SC"
    plt.rcParams["font.sans-serif"] = ["Noto Sans CJK SC"]
plt.rcParams["axes.unicode_minus"] = False
E_COLOR, N_COLOR, ACCENT = "#D55E00", "#0072B2", "#009E73"


def bh(pvalues):
    p = np.asarray(pvalues, float)
    out = np.full(len(p), np.nan)
    ok = np.isfinite(p)
    if not ok.any():
        return out
    x = p[ok]
    order = np.argsort(x)
    q = x[order] * len(x) / np.arange(1, len(x) + 1)
    q = np.minimum.accumulate(q[::-1])[::-1].clip(max=1)
    inv = np.empty_like(order)
    inv[order] = np.arange(len(order))
    out[np.where(ok)[0]] = q[inv]
    return out


def residualize(x, y):
    x, y = pd.Series(x), pd.Series(y)
    ok = x.notna() & y.notna()
    out = pd.Series(np.nan, index=x.index, dtype=float)
    if ok.sum() < 20:
        return out
    pipe = Pipeline([
        ("spline", SplineTransformer(n_knots=7, degree=3, include_bias=False)),
        ("scale", StandardScaler()),
        ("ridge", Ridge(alpha=1.0)),
    ])
    pipe.fit(x.loc[ok].to_numpy().reshape(-1, 1), np.log1p(y.loc[ok].clip(lower=0)))
    out.loc[ok] = np.log1p(y.loc[ok].clip(lower=0)) - pipe.predict(x.loc[ok].to_numpy().reshape(-1, 1))
    return out


def poly_residual(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    X = np.column_stack([np.ones(len(x)), x, x**2, x**3])
    ok = np.isfinite(X).all(axis=1) & np.isfinite(y)
    out = np.full(len(x), np.nan)
    beta = np.linalg.lstsq(X[ok], np.log1p(np.clip(y[ok], 0, None)), rcond=None)[0]
    out[ok] = np.log1p(np.clip(y[ok], 0, None)) - X[ok] @ beta
    return out


def compare(frame, metric, label="label_main", e="core_essential", n="high_conf_nonessential"):
    a = frame.loc[frame[label].eq(e), metric].dropna().to_numpy(float)
    b = frame.loc[frame[label].eq(n), metric].dropna().to_numpy(float)
    if min(len(a), len(b)) < 3:
        return None
    u, p = stats.mannwhitneyu(a, b, alternative="two-sided")
    return {
        "metric": metric, "n_essential": len(a), "n_nonessential": len(b),
        "median_essential": np.median(a), "median_nonessential": np.median(b),
        "difference_E_minus_NE": np.median(a) - np.median(b),
        "mannwhitney_u": u, "p_value": p,
    }


def load_base():
    base = pd.read_csv(METRICS / "integrated_gene_features.tsv", sep="\t")
    gi = pd.read_csv(RAW / "precise_mg1655/gene_info_updated.csv").rename(columns={"Unnamed: 0": "b_number"})
    gi["midpoint"] = (gi.start + gi.end) / 2
    return base, gi


def independent_essentiality(base):
    """Parse Goodall Table S2 by fixed PDF column positions to recover Keio/PEC/TraDIS calls."""
    pdf = RAW / "essentiality/PMC5821084/mbo001183726st2.pdf"
    starts = [53, 120, 191, 245, 313, 378, 442]
    groups = ["tradis_only", "keio_only", "pec_only", "tradis_keio", "tradis_pec", "keio_pec", "all_three"]
    calls = defaultdict(set)
    if pdf.exists():
        with pdfplumber.open(pdf) as doc:
            for page in doc.pages:
                words = page.extract_words()
                lines = defaultdict(list)
                for w in words:
                    if w["top"] < 100 and page.page_number == 1:
                        continue
                    lines[round(w["top"], 1)].append(w)
                for _, ws in lines.items():
                    ws = sorted(ws, key=lambda z: z["x0"])
                    for w in ws:
                        token = re.sub(r"[^A-Za-z0-9_-]", "", w["text"])
                        if not re.match(r"^[A-Za-z][A-Za-z0-9_-]{1,10}$", token):
                            continue
                        idx = int(np.argmin([abs(w["x0"] - s) for s in starts]))
                        if abs(w["x0"] - starts[idx]) <= 3:
                            calls[groups[idx]].add(token.lower())
    else:
        # The publication supplement is not required for offline reruns because the
        # package preserves the parsed binary calls together with their provenance.
        preparsed = RAW / "essentiality/Goodall_TableS2_parsed_independent_calls.tsv"
        parsed = pd.read_csv(preparsed, sep="\t")
        parsed["gene_name"] = parsed.gene_name.astype(str).str.lower()
        calls["tradis_only"] = set(parsed.loc[parsed.TraDIS_TableS2.eq(1), "gene_name"])
        calls["keio_only"] = set(parsed.loc[parsed.Keio_TableS2.eq(1), "gene_name"])
        calls["pec_only"] = set(parsed.loc[parsed.PEC_W3110_TableS2.eq(1), "gene_name"])
    # Remove heading residues if any.
    banned = {"table", "tradis", "keio", "pec", "all"}
    # The offline parsed table records source-level calls directly, so some
    # overlap-only categories may be absent. Treat those categories as empty
    # rather than requiring a PDF-derived key to exist.
    calls = {k: {x for x in calls.get(k, set()) if x not in banned} for k in groups}
    tradis = calls["tradis_only"] | calls["tradis_keio"] | calls["tradis_pec"] | calls["all_three"]
    keio = calls["keio_only"] | calls["tradis_keio"] | calls["keio_pec"] | calls["all_three"]
    pec = calls["pec_only"] | calls["tradis_pec"] | calls["keio_pec"] | calls["all_three"]
    out = base[["b_number", "gene_name", "label_main", "adjusted_mad", "adjusted_ocer", "median_expr"]].copy()
    name = out.gene_name.astype(str).str.lower()
    for source, genes in [("TraDIS_TableS2", tradis), ("Keio_TableS2", keio), ("PEC_W3110_TableS2", pec)]:
        out[source] = name.isin(genes).astype(int)
    out.to_csv(VALID / "independent_essentiality_gene_calls.tsv", sep="\t", index=False)

    rows = []
    tested = out.copy()
    for source in ["TraDIS_TableS2", "Keio_TableS2", "PEC_W3110_TableS2"]:
        tested["independent_label"] = np.where(tested[source].eq(1), "independent_essential", "other_gene")
        for metric in ["adjusted_mad", "adjusted_ocer"]:
            c = compare(tested, metric, "independent_label", "independent_essential", "other_gene")
            c.update({"source": source, "n_called_essential": int(tested[source].sum())})
            rows.append(c)
        core = tested.label_main.eq("core_essential")
        indep = tested[source].eq(1)
        a, b = int((core & indep).sum()), int((~core & indep).sum())
        c0, d = int((core & ~indep).sum()), int((~core & ~indep).sum())
        odds, p = stats.fisher_exact([[a, b], [c0, d]])
        rows.append({"source": source, "metric": "agreement_with_core_label", "n_called_essential": int(indep.sum()),
                     "n_essential": a + c0, "n_nonessential": b + d, "median_essential": a / max(a + c0, 1),
                     "median_nonessential": b / max(b + d, 1), "difference_E_minus_NE": np.nan,
                     "odds_ratio": odds, "p_value": p})

    # The Silvis 2021 supplementary CRISPRi-library sheet carries an
    # ``Essentiality.Category`` annotation.  It is used as a separately
    # named curated-label sensitivity analysis, not attributed to the B.
    # subtilis Koo deletion collection and not treated as an independent
    # perturbation outcome.
    lib = pd.read_excel(RAW / "crispri/PMC8510551/mbio.02561-21-st001.xlsx", sheet_name="E. coli CRISPRi library ", header=4)
    lib = lib.rename(columns={"Gene.Name": "gene_name", "Essentiality.Category": "koo_category"})
    lib["gene_name"] = lib.gene_name.astype(str).str.lower()
    lib["koo_essential"] = lib.koo_category.astype(str).str.startswith("essential").astype(int)
    bkoo = base.copy()
    bkoo["gene_name_lower"] = bkoo.gene_name.astype(str).str.lower()
    lib = lib.rename(columns={"gene_name": "gene_name_lower"})
    koo = bkoo.merge(lib[["gene_name_lower", "koo_category", "koo_essential"]].drop_duplicates("gene_name_lower"), on="gene_name_lower", how="inner")
    koo["independent_label"] = np.where(koo.koo_essential.eq(1), "independent_essential", "other_gene")
    for metric in ["adjusted_mad", "adjusted_ocer"]:
        c = compare(koo, metric, "independent_label", "independent_essential", "other_gene")
        c.update({"source": "Silvis2021_library_essentiality_category", "n_called_essential": int(koo.koo_essential.sum())})
        rows.append(c)
    res = pd.DataFrame(rows)
    res["fdr_bh"] = bh(res.p_value)
    res.to_csv(TABLE / "independent_essentiality_validation.tsv", sep="\t", index=False)
    return res, out


def operon_context(gi, base):
    d = gi[["b_number", "start", "end", "strand"]].merge(
        base[["b_number", "label_main", "gene_length", "operon"]], on="b_number", how="left")
    d["operon"] = d.operon.fillna(d.b_number)
    rows = []
    for op, q in d.groupby("operon"):
        q = q.sort_values("start", ascending=(q.strand.iloc[0] != "-"))
        q = q.reset_index(drop=True)
        for i, r in q.iterrows():
            downstream = q.iloc[i + 1:]
            rows.append({"b_number": r.b_number, "operon_size": len(q), "operon_position": i + 1,
                         "operon_relative_position": i / max(len(q) - 1, 1),
                         "downstream_core_essential_count": int(downstream.label_main.eq("core_essential").sum()),
                         "has_downstream_core_essential": int(downstream.label_main.eq("core_essential").any())})
    return pd.DataFrame(rows)


def crispri_guide_hierarchy(base, gi):
    import statsmodels.formula.api as smf
    ctx = operon_context(gi, base)
    h = pd.read_excel(RAW / "crispri/Hawkins2020_TableS3_fitness.xlsx", sheet_name="relative fitness (eco data)")
    h = h.rename(columns={"locus_tag": "b_number", "relative fitness (mean)": "relative_fitness",
                          "relative fitness (predicted)": "predicted_relative_fitness",
                          "family_retained": "family_retained"})
    h = h[h.relative_fitness.notna()].copy()
    h["mismatch_count"] = [sum(a != b for a, b in zip(str(v), str(o))) for v, o in zip(h.variant, h.original)]
    h["fitness_loss"] = 1 - h.relative_fitness
    h["pam"] = h.pam.astype(str)
    h = h.merge(base[["b_number", "adjusted_mad", "adjusted_ocer", "median_expr", "gene_length", "label_main"]], on="b_number", how="left")
    h = h.merge(ctx, on="b_number", how="left")
    h["offset_fraction"] = h.offset / h.gene_length.clip(lower=1)
    for c in ["adjusted_mad", "adjusted_ocer", "median_expr", "offset_fraction", "operon_relative_position"]:
        h[f"z_{c}"] = (h[c] - h[c].mean()) / h[c].std(ddof=0)
    h.to_csv(PROC / "Hawkins2020_guide_operon_context.tsv.gz", sep="\t", index=False, compression="gzip")

    formulas = {
        "constraint_operon_guide": "fitness_loss ~ z_adjusted_mad + z_adjusted_ocer + z_median_expr + mismatch_count + offset_fraction + C(pam) + family_retained + operon_relative_position + has_downstream_core_essential",
        "plus_predicted_guide_activity_sensitivity": "fitness_loss ~ z_adjusted_mad + z_adjusted_ocer + z_median_expr + predicted_relative_fitness + mismatch_count + offset_fraction + C(pam) + family_retained + operon_relative_position + has_downstream_core_essential",
    }
    rows = []
    for model_name, formula in formulas.items():
        required = ["fitness_loss", "b_number", "z_adjusted_mad", "z_adjusted_ocer", "z_median_expr",
                    "mismatch_count", "offset_fraction", "pam", "family_retained", "operon_relative_position",
                    "has_downstream_core_essential"]
        if "predicted_relative_fitness" in formula:
            required.append("predicted_relative_fitness")
        hh = h.dropna(subset=required).copy()
        try:
            mod = smf.mixedlm(formula, data=hh, groups=hh["b_number"]).fit(reml=False, method="powell", maxiter=300, disp=False)
            kind = "random_intercept_gene"
        except Exception:
            mod = smf.ols(formula, data=hh).fit(cov_type="cluster", cov_kwds={"groups": hh.loc[smf.ols(formula, data=hh).data.row_labels, "b_number"]})
            kind = "cluster_robust_fallback"
        ci = mod.conf_int()
        for term in mod.params.index:
            rows.append({"model": model_name, "fit_type": kind, "term": term, "coefficient": mod.params[term],
                         "standard_error": mod.bse[term], "p_value": mod.pvalues[term],
                         "ci_low": ci.loc[term, 0], "ci_high": ci.loc[term, 1], "n_guides": len(hh),
                         "n_genes": hh.b_number.nunique()})
    out = pd.DataFrame(rows)
    out["fdr_bh"] = bh(out.p_value)
    out.to_csv(MODELS / "crispri_guide_operon_hierarchical_models.tsv", sep="\t", index=False)
    return out, h


def growth_rate_and_ori(base, gi):
    import statsmodels.formula.api as smf
    meta = pd.read_csv(PROC / "precise_mg1655_metadata_584.tsv", sep="\t")
    expr = pd.read_csv(PROC / "precise_mg1655_log2tpm_584_samples.tsv.gz", sep="\t", index_col=0)
    meta["growth_rate"] = pd.to_numeric(meta["Growth Rate (1/hr)"], errors="coerce")
    use = meta.loc[meta.growth_rate.notna() & meta.pmg_id.isin(expr.columns)].copy()
    X = expr.loc[:, use.pmg_id].T
    rates = use.set_index("pmg_id").loc[X.index, "growth_rate"]
    projects = use.set_index("pmg_id").loc[X.index, "project"]
    # Remove project means, then remove a cubic global growth-rate curve gene by gene.
    Xp = X - X.groupby(projects).transform("mean")
    r = rates.to_numpy(float)
    design = np.column_stack([np.ones(len(r)), r, r**2, r**3])
    betas = np.linalg.lstsq(design, Xp.to_numpy(), rcond=None)[0]
    residual = Xp.to_numpy() - design @ betas
    residual_mad = np.median(np.abs(residual - np.median(residual, axis=0)), axis=0)
    growth_slope = betas[1]
    gf = pd.DataFrame({"b_number": X.columns, "growth_project_adjusted_mad": residual_mad,
                       "linear_growth_rate_slope": growth_slope, "n_growth_rate_samples": len(X)})

    genome = 4_641_652
    ori = 3_925_744
    g = gi[["b_number", "midpoint", "start", "end", "strand"]].copy()
    circular = np.abs(g.midpoint - ori)
    circular = np.minimum(circular, genome - circular)
    g["oriC_distance_bp"] = circular
    g["oriC_to_terminus_fraction"] = circular / (genome / 2)
    d = base.merge(gf, on="b_number", how="left").merge(g, on="b_number", how="left")
    d["adjusted_growth_project_mad"] = residualize(d.median_expr, d.growth_project_adjusted_mad)
    d.to_csv(METRICS / "growth_rate_oriC_gene_features.tsv", sep="\t", index=False)
    rows = []
    for metric in ["adjusted_growth_project_mad", "linear_growth_rate_slope", "oriC_to_terminus_fraction"]:
        c = compare(d, metric)
        if c:
            c["analysis"] = "group_comparison"
            rows.append(c)
    z = d[d.label_main.isin(["core_essential", "high_conf_nonessential"])].copy()
    z["essential"] = z.label_main.eq("core_essential").astype(int)
    z["log_length"] = np.log1p(z.gene_length)
    for outcome in ["adjusted_mad", "adjusted_ocer", "adjusted_growth_project_mad"]:
        if z[outcome].notna().sum() < 20:
            continue
        formula = f"{outcome} ~ essential + median_expr + I(median_expr**2) + oriC_to_terminus_fraction + log_length + ribosomal"
        mod = smf.ols(formula, data=z).fit(cov_type="cluster", cov_kwds={"groups": z.loc[smf.ols(formula, data=z).data.row_labels, "operon"]})
        for term in ["essential", "oriC_to_terminus_fraction"]:
            rows.append({"analysis": "operon_clustered_model", "metric": outcome, "term": term,
                         "coefficient": mod.params[term], "standard_error": mod.bse[term], "p_value": mod.pvalues[term],
                         "ci_low": mod.conf_int().loc[term, 0], "ci_high": mod.conf_int().loc[term, 1], "n": int(mod.nobs)})
    out = pd.DataFrame(rows)
    out["fdr_bh"] = bh(out.p_value)
    out.to_csv(TABLE / "growth_rate_oriC_adjustment_results.tsv", sep="\t", index=False)
    return out, d


def condition_proteome(base):
    d = pd.read_excel(EXT / "Schmidt2016_supp_tables.xlsx", sheet_name="Table S6", header=2)
    condition_cols = list(d.columns[7:29])
    p = d[["Gene", "Bnumber"] + condition_cols].copy()
    p["b_number"] = p.Bnumber.astype(str).str.extract(r"(b\d{4})", expand=False)
    p = p.dropna(subset=["b_number"]).drop_duplicates("b_number").set_index("b_number")
    mat = p[condition_cols].apply(pd.to_numeric, errors="coerce")
    logp = np.log2(mat.clip(lower=0) + 1)
    feat = pd.DataFrame({
        "b_number": logp.index,
        "protein_median_log2_copies": logp.median(axis=1),
        "protein_mad_22_conditions": logp.sub(logp.median(axis=1), axis=0).abs().median(axis=1),
        "protein_ocer_22_conditions": logp.quantile(.95, axis=1) - logp.quantile(.05, axis=1),
        "protein_n_conditions": logp.notna().sum(axis=1),
    }).reset_index(drop=True)
    feat["adjusted_protein_mad"] = residualize(feat.protein_median_log2_copies, feat.protein_mad_22_conditions)
    feat["adjusted_protein_ocer"] = residualize(feat.protein_median_log2_copies, feat.protein_ocer_22_conditions)
    out = base.merge(feat, on="b_number", how="left")
    out.to_csv(METRICS / "Schmidt2016_condition_proteome_constraints.tsv", sep="\t", index=False)
    rows = []
    for metric in ["adjusted_protein_mad", "adjusted_protein_ocer"]:
        c = compare(out, metric)
        c["analysis"] = "essential_vs_nonessential"
        rows.append(c)
    for rna, protein in [("adjusted_mad", "adjusted_protein_mad"), ("adjusted_ocer", "adjusted_protein_ocer")]:
        q = out[[rna, protein]].dropna()
        rho, pv = stats.spearmanr(q[rna], q[protein])
        rows.append({"analysis": "RNA_protein_constraint_concordance", "metric": f"{rna}_vs_{protein}", "n_essential": len(q),
                     "median_essential": rho, "difference_E_minus_NE": np.nan, "p_value": pv})
    res = pd.DataFrame(rows)
    res["fdr_bh"] = bh(res.p_value)
    res.to_csv(TABLE / "condition_proteome_constraint_results.tsv", sep="\t", index=False)
    return res, out, logp


def conditional_randomization(base, n_perm=2000):
    z = base[base.label_main.isin(["core_essential", "high_conf_nonessential"])].copy().reset_index(drop=True)
    z["y"] = z.label_main.eq("core_essential").astype(int)
    z["operon_size"] = z.groupby("operon").b_number.transform("size")
    numeric = ["median_expr", "log10_protein_abundance_ppm", "gene_length", "operon_size", "in_curated_multiprotein_complex", "pangenome_core", "n_unique_regulators"]
    categorical = ["COG"]
    pre = ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), numeric),
        ("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))]), categorical),
    ])
    pipe = Pipeline([("pre", pre), ("model", LogisticRegression(max_iter=3000, class_weight="balanced", C=.5))])
    pipe.fit(z[numeric + categorical], z.y)
    z["propensity"] = pipe.predict_proba(z[numeric + categorical])[:, 1]
    z["prop_bin"] = pd.qcut(z.propensity, 30, duplicates="drop")
    z["stratum"] = z.prop_bin.astype(str) + "|" + z.in_curated_multiprotein_complex.astype(str) + "|" + z.pangenome_core.astype(str)
    strata = (z.groupby(["stratum", "prop_bin", "in_curated_multiprotein_complex", "pangenome_core"], observed=True)
               .agg(n_genes=("b_number", "size"), n_core_essential=("y", "sum"), propensity_min=("propensity", "min"), propensity_max=("propensity", "max"))
               .reset_index())
    strata["n_high_conf_nonessential"] = strata["n_genes"] - strata["n_core_essential"]
    strata["stratification_definition"] = (
        "30-bin fitted propensity score (median RNA, protein abundance, gene length, operon size, complex membership, pangenome core, regulator degree, COG) x complex membership x pangenome core"
    )
    strata.to_csv(TABLE / "covariate_stratified_label_permutation_strata.tsv", sep="\t", index=False)
    rows, summary = [], []
    for metric in ["adjusted_mad", "adjusted_ocer"]:
        obs = z.loc[z.y.eq(1), metric].median() - z.loc[z.y.eq(0), metric].median()
        vals = np.empty(n_perm)
        for i in range(n_perm):
            yp = z.groupby("stratum", observed=True).y.transform(lambda x: RNG.permutation(x.to_numpy()))
            vals[i] = z.loc[yp.eq(1), metric].median() - z.loc[yp.eq(0), metric].median()
        rows.extend({"iteration": i + 1, "metric": metric, "covariate_stratified_permuted_difference": v} for i, v in enumerate(vals))
        summary.append({"metric": metric, "observed_difference": obs, "null_mean": vals.mean(), "null_sd": vals.std(ddof=1),
                        "z_score": (obs - vals.mean()) / vals.std(ddof=1),
                        "empirical_two_sided_p": (1 + np.sum(np.abs(vals - vals.mean()) >= abs(obs - vals.mean()))) / (n_perm + 1),
                        "n_genes": len(z), "n_strata": z.stratum.nunique(), "n_permutations": n_perm})
    pd.DataFrame(rows).to_csv(MODELS / "multivariable_conditional_randomization.tsv.gz", sep="\t", index=False, compression="gzip")
    out = pd.DataFrame(summary)
    out.to_csv(TABLE / "multivariable_conditional_randomization_summary.tsv", sep="\t", index=False)
    return out


def hierarchical_bootstrap(base, n_boot=500):
    expr = pd.read_csv(PROC / "precise_mg1655_condition_median.tsv.gz", sep="\t", index_col=0)
    meta = pd.read_csv(PROC / "precise_mg1655_condition_metadata.tsv", sep="\t")
    meta = meta[meta.condition_key.isin(expr.columns)].copy()
    project_to_cols = {p: q.condition_key.tolist() for p, q in meta.groupby("project")}
    projects = np.array(sorted(project_to_cols))
    labels = base.set_index("b_number").reindex(expr.index).label_main
    e = labels.eq("core_essential").to_numpy()
    n = labels.eq("high_conf_nonessential").to_numpy()
    arr = expr.to_numpy(float)
    col_idx = {c: i for i, c in enumerate(expr.columns)}
    rows = []
    for i in range(n_boot):
        sampled_projects = RNG.choice(projects, size=len(projects), replace=True)
        idx = []
        for p in sampled_projects:
            cols = project_to_cols[p]
            sampled_cols = RNG.choice(cols, size=len(cols), replace=True)
            idx.extend(col_idx[c] for c in sampled_cols)
        x = arr[:, idx]
        med = np.nanmedian(x, axis=1)
        mad = np.nanmedian(np.abs(x - med[:, None]), axis=1)
        ocer = np.nanquantile(x, .95, axis=1) - np.nanquantile(x, .05, axis=1)
        am = poly_residual(med, mad)
        ao = poly_residual(med, ocer)
        rows.append({"iteration": i + 1, "adjusted_mad_difference": np.nanmedian(am[e]) - np.nanmedian(am[n]),
                     "adjusted_ocer_difference": np.nanmedian(ao[e]) - np.nanmedian(ao[n])})
    out = pd.DataFrame(rows)
    out.to_csv(MODELS / "hierarchical_project_condition_bootstrap.tsv", sep="\t", index=False)
    summary = []
    for c in ["adjusted_mad_difference", "adjusted_ocer_difference"]:
        v = out[c]
        summary.append({"metric": c, "n_bootstrap": n_boot, "median": v.median(), "ci_low": v.quantile(.025),
                        "ci_high": v.quantile(.975), "fraction_negative": (v < 0).mean()})
    s = pd.DataFrame(summary)
    s.to_csv(TABLE / "hierarchical_project_condition_bootstrap_summary.tsv", sep="\t", index=False)
    return s, out


def variance_decomposition(base):
    expr = pd.read_csv(PROC / "precise_mg1655_log2tpm_584_samples.tsv.gz", sep="\t", index_col=0)
    meta = pd.read_csv(PROC / "precise_mg1655_metadata_584.tsv", sep="\t").set_index("pmg_id").loc[expr.columns]
    meta["condition_key"] = meta.project.astype(str) + ":" + meta.condition.astype(str)
    x = expr.to_numpy(float)
    grand = x.mean(axis=1)
    sst = ((x - grand[:, None]) ** 2).sum(axis=1)
    ssp = np.zeros(len(expr)); ssc = np.zeros(len(expr)); ssr = np.zeros(len(expr))
    project_mean = {}
    for p, ids in meta.groupby("project").groups.items():
        idx = [expr.columns.get_loc(c) for c in ids]
        m = x[:, idx].mean(axis=1); project_mean[p] = m
        ssp += len(idx) * (m - grand) ** 2
    for c, ids in meta.groupby("condition_key").groups.items():
        idx = [expr.columns.get_loc(s) for s in ids]
        p = meta.loc[ids[0], "project"]
        m = x[:, idx].mean(axis=1)
        ssc += len(idx) * (m - project_mean[p]) ** 2
        ssr += ((x[:, idx] - m[:, None]) ** 2).sum(axis=1)
    out = pd.DataFrame({"b_number": expr.index, "project_variance_fraction": ssp / sst,
                        "condition_within_project_fraction": ssc / sst, "replicate_residual_fraction": ssr / sst,
                        "total_sum_squares": sst})
    out = base.merge(out, on="b_number", how="left")
    out.to_csv(METRICS / "expression_variance_decomposition.tsv", sep="\t", index=False)
    rows = []
    for metric in ["project_variance_fraction", "condition_within_project_fraction", "replicate_residual_fraction"]:
        c = compare(out, metric); c["analysis"] = "essential_vs_nonessential"; rows.append(c)
    res = pd.DataFrame(rows); res["fdr_bh"] = bh(res.p_value)
    res.to_csv(TABLE / "expression_variance_decomposition_results.tsv", sep="\t", index=False)
    return res, out


def post_transcriptional_layers(base):
    b = base.copy()
    b["gene_name_lower"] = b.gene_name.astype(str).str.lower()
    # mRNA decay (Moffitt et al. tau-seq): use untreated wild-type replicates.
    rna = pd.read_excel(EXT / "Moffitt2016_tau_seq.xlsx", sheet_name=0)
    rna = rna[rna.Sample.astype(str).str.startswith("WT -kas")].copy()
    rna["mRNA_half_life_min"] = np.log(2) / pd.to_numeric(rna["Decay rate (1/min)"], errors="coerce")
    rna = rna.groupby("Gene name", as_index=False).agg(mRNA_half_life_min=("mRNA_half_life_min", "median"),
                                                        mRNA_decay_replicates=("mRNA_half_life_min", "count"))
    rna = rna.rename(columns={"Gene name": "gene_name_lower"})
    rna["gene_name_lower"] = rna.gene_name_lower.astype(str).str.lower()

    # Translation efficiency from matched ribosome-footprint (f) and mRNA (m) libraries.
    te0 = pd.read_csv(EXT / "GSE90056_normalizedcounts.txt.gz", sep="\t", index_col=0)
    fcols = [c for c in te0.columns if "_f_" in c]
    tes = []
    for f in fcols:
        m = f.replace("_f_", "_m_")
        if m in te0:
            tes.append(np.log2((te0[f] + .5) / (te0[m] + .5)).rename(f.replace("_f_", "_TE_")))
    te = pd.concat(tes, axis=1)
    tef = pd.DataFrame({"gene_name_lower": te.index.astype(str).str.lower(), "median_translation_efficiency": te.median(axis=1),
                        "translation_efficiency_mad": te.sub(te.median(axis=1), axis=0).abs().median(axis=1),
                        "translation_efficiency_ocer": te.quantile(.95, axis=1) - te.quantile(.05, axis=1),
                        "translation_efficiency_n_pairs": te.notna().sum(axis=1)}).reset_index(drop=True)

    # Protein half-life across 13 WT conditions.
    ph = pd.read_excel(EXT / "Gupta2024_protein_turnover.xlsx", sheet_name="TableS1", header=4)
    ph["gene_name_lower"] = ph["Gene names "].astype(str).str.split().str[0].str.lower()
    wt_mean = [c for c in ph.columns if str(c).endswith("_mean") and not any(k in str(c) for k in ["clpP", "lon", "hslV", "Triple", "smpB"])]
    vals = ph[wt_mean].apply(pd.to_numeric, errors="coerce")
    phf = pd.DataFrame({"gene_name_lower": ph.gene_name_lower, "protein_half_life_median_hr": vals.median(axis=1),
                        "protein_half_life_mad_hr": vals.sub(vals.median(axis=1), axis=0).abs().median(axis=1),
                        "protein_half_life_n_conditions": vals.notna().sum(axis=1)}).drop_duplicates("gene_name_lower")

    out = b.merge(rna, on="gene_name_lower", how="left").merge(tef, on="gene_name_lower", how="left").merge(phf, on="gene_name_lower", how="left")
    out["adjusted_te_mad"] = residualize(out.median_translation_efficiency, out.translation_efficiency_mad)
    out.to_csv(METRICS / "post_transcriptional_stability_features.tsv", sep="\t", index=False)
    rows = []
    metrics = ["mRNA_half_life_min", "median_translation_efficiency", "adjusted_te_mad", "protein_half_life_median_hr", "protein_half_life_mad_hr"]
    for metric in metrics:
        c = compare(out, metric)
        if c: c["analysis"] = "essential_vs_nonessential"; rows.append(c)
    for metric in metrics:
        q = out[["adjusted_mad", metric]].dropna()
        if len(q) >= 20:
            rho, p = stats.spearmanr(q.adjusted_mad, q[metric])
            rows.append({"analysis": "association_with_RNA_constraint", "metric": metric, "n_essential": len(q),
                         "median_essential": rho, "difference_E_minus_NE": np.nan, "p_value": p})
    res = pd.DataFrame(rows); res["fdr_bh"] = bh(res.p_value)
    res.to_csv(TABLE / "post_transcriptional_layer_results.tsv", sep="\t", index=False)
    return res, out


def network_centrality(base):
    # Build a directed TRN and an undirected complex co-membership graph.
    trn = pd.read_csv(RAW / "mechanism/TRN_updated.csv")
    name_map = base.dropna(subset=["gene_name"]).drop_duplicates("gene_name").copy()
    name_map["gene_name_lower"] = name_map.gene_name.astype(str).str.lower()
    name_to_b = name_map.set_index("gene_name_lower").b_number.to_dict()
    trn["target"] = trn.gene_id.astype(str).str.extract(r"(b\d{4})", expand=False)
    trn["source"] = trn.regulator.astype(str).str.lower().map(name_to_b)
    trn = trn.dropna(subset=["source", "target"])
    nodes = base.b_number.tolist()
    node_set = set(nodes)
    adj_out = defaultdict(set); adj_in = defaultdict(set); und = defaultdict(set)
    for s, t in trn[["source", "target"]].itertuples(index=False):
        if s in node_set and t in node_set:
            adj_out[s].add(t); adj_in[t].add(s); und[s].add(t); und[t].add(s)
    cm = pd.read_csv(PROC / "ComplexPortal_gene_memberships.tsv", sep="\t")
    for _, q in cm.groupby("complex_id"):
        genes = [g for g in q.b_number.dropna().unique().tolist() if g in node_set]
        if len(genes) > 50: genes = genes[:50]
        for i, a in enumerate(genes):
            for b in genes[i + 1:]: und[a].add(b); und[b].add(a)

    # PageRank on directed TRN.
    pr = {n: 1 / len(nodes) for n in nodes}; damping = .85
    for _ in range(100):
        dangling = sum(pr[n] for n in nodes if not adj_out[n]) / len(nodes)
        new = {n: (1 - damping) / len(nodes) + damping * dangling for n in nodes}
        for s in nodes:
            if adj_out[s]:
                share = damping * pr[s] / len(adj_out[s])
                for t in adj_out[s]: new[t] = new.get(t, 0) + share
        if max(abs(new[n] - pr[n]) for n in nodes) < 1e-10: break
        pr = new

    # Approximate undirected betweenness by Brandes on 128 deterministic sources.
    sources = RNG.choice(nodes, size=min(128, len(nodes)), replace=False)
    bet = dict.fromkeys(nodes, 0.0)
    for s in sources:
        stack = []; pred = defaultdict(list); sigma = dict.fromkeys(nodes, 0.0); sigma[s] = 1.0
        dist = {s: 0}; queue = [s]
        for v in queue:
            stack.append(v)
            for w in und[v]:
                if w not in dist: dist[w] = dist[v] + 1; queue.append(w)
                if dist[w] == dist[v] + 1: sigma[w] += sigma[v]; pred[w].append(v)
        delta = dict.fromkeys(stack, 0.0)
        while stack:
            w = stack.pop()
            for v in pred[w]: delta[v] += (sigma[v] / sigma[w]) * (1 + delta[w])
            if w != s: bet[w] += delta[w]
    scale = len(nodes) / len(sources)
    feat = pd.DataFrame({"b_number": nodes, "trn_indegree": [len(adj_in[n]) for n in nodes],
                         "trn_outdegree": [len(adj_out[n]) for n in nodes], "trn_pagerank": [pr[n] for n in nodes],
                         "integrated_network_degree": [len(und[n]) for n in nodes],
                         "approx_betweenness_128_sources": [bet[n] * scale for n in nodes]})
    out = base.merge(feat, on="b_number", how="left")
    out.to_csv(METRICS / "network_centrality_features.tsv", sep="\t", index=False)
    rows = []
    for metric in feat.columns[1:]:
        c = compare(out, metric); c["analysis"] = "essential_vs_nonessential"; rows.append(c)
    res = pd.DataFrame(rows); res["fdr_bh"] = bh(res.p_value)
    res.to_csv(TABLE / "network_centrality_results.tsv", sep="\t", index=False)
    return res, out


def cross_strain_validation(base):
    expr = pd.read_csv(EXT / "PRECISE278_log_tpm.csv", index_col=0)
    meta = pd.read_csv(EXT / "PRECISE278_metadata.csv", index_col=0)
    rows, gene_rows = [], []
    for strain in ["MG1655", "BW25113"]:
        cols = meta.index[meta.Strain.eq(strain)].intersection(expr.columns)
        x = expr.loc[:, cols]
        med = x.median(axis=1); mad = x.sub(med, axis=0).abs().median(axis=1); ocer = x.quantile(.95, axis=1) - x.quantile(.05, axis=1)
        q = pd.DataFrame({"b_number": x.index, f"{strain}_median_expr": med, f"{strain}_mad": mad, f"{strain}_ocer": ocer})
        q[f"{strain}_adjusted_mad"] = residualize(q[f"{strain}_median_expr"], q[f"{strain}_mad"])
        q[f"{strain}_adjusted_ocer"] = residualize(q[f"{strain}_median_expr"], q[f"{strain}_ocer"])
        gene_rows.append(q.set_index("b_number"))
        z = base.merge(q, on="b_number", how="inner")
        for metric in [f"{strain}_adjusted_mad", f"{strain}_adjusted_ocer"]:
            c = compare(z, metric); c.update({"strain": strain, "n_samples": len(cols), "analysis": "essential_vs_nonessential"}); rows.append(c)
    both = pd.concat(gene_rows, axis=1).reset_index()
    both = base.merge(both, on="b_number", how="left")
    for suffix in ["adjusted_mad", "adjusted_ocer"]:
        q = both[[f"MG1655_{suffix}", f"BW25113_{suffix}"]].dropna()
        rho, p = stats.spearmanr(q.iloc[:, 0], q.iloc[:, 1])
        rows.append({"strain": "MG1655_vs_BW25113", "n_samples": len(q), "analysis": "gene_level_concordance",
                     "metric": suffix, "n_essential": len(q), "median_essential": rho, "difference_E_minus_NE": np.nan, "p_value": p})
    both.to_csv(VALID / "PRECISE278_cross_strain_constraints.tsv", sep="\t", index=False)
    out = pd.DataFrame(rows); out["fdr_bh"] = bh(out.p_value)
    out.to_csv(TABLE / "cross_strain_constraint_validation.tsv", sep="\t", index=False)
    return out, both


def drug_target_proxies(base, gi, network, post, protein):
    em = pd.read_csv(RAW / "mechanism/emapper_annotations.txt", sep="\t", comment="#", header=None, low_memory=False)
    em = em.iloc[:, :21]
    em.columns = ["b_number", "seed_ortholog", "evalue", "score", "ortholog_groups", "max_level", "cog_cat", "description", "preferred_name", "GOs", "EC", "KEGG_ko", "KEGG_pathway", "KEGG_module", "KEGG_reaction", "KEGG_rclass", "BRITE", "KEGG_TC", "CAZy", "BiGG", "PFAMs"]
    d = base.merge(gi[["b_number", "strand"]], on="b_number", how="left")
    d = d.merge(network[["b_number", "integrated_network_degree", "trn_pagerank"]], on="b_number", how="left")
    d = d.merge(post[["b_number", "mRNA_half_life_min", "median_translation_efficiency", "protein_half_life_median_hr"]], on="b_number", how="left")
    d = d.merge(protein[["b_number", "adjusted_protein_mad", "adjusted_protein_ocer"]], on="b_number", how="left")
    d = d.merge(em[["b_number", "EC", "KEGG_ko", "KEGG_pathway", "PFAMs", "ortholog_groups"]], on="b_number", how="left")
    text = (d.gene_product.fillna("") + " " + d.function_description.fillna("")).str.lower()
    d["enzyme_or_ATPase_proxy"] = (d.EC.fillna("-").ne("-") | text.str.contains("enzyme|kinase|synthetase|synthase|atpase|protease|polymerase")).astype(int)
    d["membrane_or_envelope_proxy"] = text.str.contains("membrane|periplasm|lipopolysaccharide|cell wall|transporter").astype(int)
    # eggNOG was run with bacterial taxonomic scope, so it cannot establish lack of a human homolog.
    d["bacteria_restricted_orthology_proxy"] = np.nan
    d["low_human_similarity_evidence"] = "not_assessed_requires_direct_sequence_search"
    # Rank only core essentials; score uses transparent, interpretable evidence proxies.
    q = d[d.label_main.eq("core_essential")].copy()
    q["constraint_rank"] = q.adjusted_mad.rank(pct=True, ascending=False).fillna(.5)
    q["crispri_rank"] = q.silvis_induced_loss.rank(pct=True).fillna(.5)
    q["protein_constraint_rank"] = q.adjusted_protein_mad.rank(pct=True, ascending=False).fillna(.5)
    q["network_rank"] = q.integrated_network_degree.rank(pct=True).fillna(.5)
    q["target_prioritization_score"] = (0.25 * q.constraint_rank + 0.20 * q.crispri_rank + 0.15 * q.protein_constraint_rank +
                                          0.10 * q.network_rank + 0.15 * q.enzyme_or_ATPase_proxy + 0.05 * q.membrane_or_envelope_proxy +
                                          0.10 * q.pangenome_core)
    q["evidence_boundary"] = "bioinformatic prioritization only; no pocket, inhibitor, permeability, toxicity or infection validation"
    keep = ["b_number", "gene_name", "gene_product", "target_prioritization_score", "adjusted_mad", "adjusted_ocer",
            "silvis_induced_loss", "adjusted_protein_mad", "integrated_network_degree", "enzyme_or_ATPase_proxy",
            "membrane_or_envelope_proxy", "pangenome_core", "bacteria_restricted_orthology_proxy", "EC", "KEGG_ko",
            "KEGG_pathway", "PFAMs", "low_human_similarity_evidence", "evidence_boundary"]
    q = q.sort_values("target_prioritization_score", ascending=False)[keep]
    q.to_csv(TABLE / "drug_target_bioinformatic_prioritization_proxies.tsv", sep="\t", index=False)
    return q


def make_figures(independent, guide, ori, proteome, condrand, boot, var, post, net, cross, drug):
    fig, axes = plt.subplots(2, 3, figsize=(14, 8.5))
    ax = axes[0, 0]
    z = independent[independent.metric.isin(["adjusted_mad", "adjusted_ocer"])].copy()
    z["label"] = z.source.str.replace("_TableS2", "", regex=False) + " / " + z.metric.str.replace("adjusted_", "")
    sns.barplot(z, y="label", x="difference_E_minus_NE", color=E_COLOR, ax=ax); ax.axvline(0, color="black", lw=1); ax.set_title("独立必需性标签验证")
    ax = axes[0, 1]
    terms = guide[guide.term.isin(["z_adjusted_mad", "z_adjusted_ocer", "has_downstream_core_essential"])].copy()
    terms["model_short"] = terms.model.map({"constraint_operon_guide": "基础模型", "plus_predicted_guide_activity_sensitivity": "+guide活性"})
    sns.pointplot(terms, y="term", x="coefficient", hue="model_short", dodge=.35, ax=ax)
    ax.axvline(0, color="black", lw=1); ax.set_title("CRISPRi guide/操纵子模型")
    ax.legend(title="", fontsize=7, loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2, frameon=False)
    ax = axes[0, 2]
    z = proteome[proteome.analysis.eq("essential_vs_nonessential")]
    sns.barplot(z, x="metric", y="difference_E_minus_NE", color=ACCENT, ax=ax); ax.axhline(0, color="black", lw=1); ax.tick_params(axis="x", rotation=25); ax.set_title("22条件蛋白表达约束")
    ax = axes[1, 0]
    sns.barplot(condrand, x="metric", y="z_score", color=N_COLOR, ax=ax); ax.axhline(-1.96, ls="--", color="black"); ax.set_title("多变量条件随机化")
    ax = axes[1, 1]
    z = boot.copy(); sns.pointplot(z, y="metric", x="median", color=E_COLOR, ax=ax)
    for i, r in z.reset_index(drop=True).iterrows(): ax.plot([r.ci_low, r.ci_high], [i, i], color="black")
    ax.axvline(0, color="black", lw=1); ax.set_title("项目—条件分层bootstrap")
    ax = axes[1, 2]
    top = drug.head(12).sort_values("target_prioritization_score")
    sns.barplot(top, y="gene_name", x="target_prioritization_score", color="#CC79A7", ax=ax); ax.set_title("靶点优先级（仅生信代理）")
    fig.tight_layout(); fig.savefig(FIG / "Figure11_remaining_high_priority_extensions.png", dpi=300); fig.savefig(FIG / "Figure11_remaining_high_priority_extensions.pdf"); plt.close(fig)

    fig, axes = plt.subplots(2, 3, figsize=(14, 8.5))
    panels = [(var, "expression_variance_decomposition", axes[0, 0]), (post, "post_transcriptional_layers", axes[0, 1]),
              (net, "network_centrality", axes[0, 2]), (cross, "cross_strain", axes[1, 0])]
    for data, title, ax in panels:
        q = data[data.analysis.str.contains("essential|gene_level", na=False)].copy()
        if "difference_E_minus_NE" in q:
            q = q[q.difference_E_minus_NE.notna()].head(8)
            sns.barplot(q, y="metric", x="difference_E_minus_NE", color=N_COLOR, ax=ax); ax.axvline(0, color="black", lw=1)
        ax.set_title(title)
    ax = axes[1, 1]
    q = ori[ori.analysis.eq("group_comparison")]
    sns.barplot(q, y="metric", x="difference_E_minus_NE", color=ACCENT, ax=ax); ax.axvline(0, color="black", lw=1); ax.set_title("生长速率与oriC")
    ax = axes[1, 2]
    z = drug.copy(); sns.scatterplot(z, x="adjusted_mad", y="silvis_induced_loss", hue="enzyme_or_ATPase_proxy", size="integrated_network_degree", ax=ax, legend=False); ax.set_title("约束—CRISPRi—可成药性代理")
    fig.tight_layout(); fig.savefig(FIG / "Figure12_multilayer_mechanism_and_crossstrain.png", dpi=300); fig.savefig(FIG / "Figure12_multilayer_mechanism_and_crossstrain.pdf"); plt.close(fig)


def main():
    base, gi = load_base()
    independent, independent_calls = independent_essentiality(base)
    guide, guide_data = crispri_guide_hierarchy(base, gi)
    ori, ori_gene = growth_rate_and_ori(base, gi)
    proteome, protein_gene, protein_matrix = condition_proteome(base)
    condrand = conditional_randomization(base, n_perm=2000)
    boot, boot_raw = hierarchical_bootstrap(base, n_boot=500)
    var, var_gene = variance_decomposition(base)
    post, post_gene = post_transcriptional_layers(base)
    net, net_gene = network_centrality(base)
    cross, cross_gene = cross_strain_validation(base)
    drug = drug_target_proxies(base, gi, net_gene, post_gene, protein_gene)
    make_figures(independent, guide, ori, proteome, condrand, boot, var, post, net, cross, drug)

    summary = {
        "independent_sources": independent.source.dropna().unique().tolist(),
        "guide_n": int(len(guide_data)), "guide_genes": int(guide_data.b_number.nunique()),
        "growth_rate_samples": int(ori_gene.n_growth_rate_samples.dropna().max()),
        "proteome_genes": int(protein_gene.adjusted_protein_mad.notna().sum()),
        "conditional_randomization_permutations": 2000, "hierarchical_bootstrap_iterations": 500,
        "mRNA_half_life_genes": int(post_gene.mRNA_half_life_min.notna().sum()),
        "translation_efficiency_genes": int(post_gene.median_translation_efficiency.notna().sum()),
        "protein_half_life_genes": int(post_gene.protein_half_life_median_hr.notna().sum()),
        "cross_strain_genes": int(cross_gene[["MG1655_adjusted_mad", "BW25113_adjusted_mad"]].dropna().shape[0]),
        "drug_proxy_candidates": int(len(drug)),
    }
    (LOG / "complete_remaining_bioinformatics_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
