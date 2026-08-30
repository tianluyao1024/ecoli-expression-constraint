from pathlib import Path
import math
import shutil
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '15_figures_1200dpi' / 'main'
SUPP_OUT = ROOT / '15_figures_1200dpi' / 'supplementary'
OUT.mkdir(parents=True, exist_ok=True)
SUPP_OUT.mkdir(parents=True, exist_ok=True)

BLUE = '#1F77B4'
ORANGE = '#D97706'
TEAL = '#168B7A'
PURPLE = '#7B61A8'
GRAY = '#68737D'
LIGHT = '#E8EDF2'
RED = '#B23A48'

sns.set_theme(style='whitegrid', context='paper')
plt.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 8.5, 'axes.titlesize': 10,
    'axes.labelsize': 9, 'xtick.labelsize': 8, 'ytick.labelsize': 8,
    'legend.fontsize': 8, 'figure.dpi': 150, 'savefig.dpi': 1200,
    'axes.spines.top': False, 'axes.spines.right': False,
    'pdf.fonttype': 42, 'ps.fonttype': 42,
})

def read(rel):
    return pd.read_csv(ROOT / rel, sep='\t')

def sig(p):
    if p < 1e-99: return 'P < 10⁻⁹⁹'
    if p < 0.001: return f'P = {p:.1e}'
    return f'P = {p:.3f}'

def panel(ax, letter):
    ax.text(-0.12, 1.08, letter, transform=ax.transAxes, fontsize=12,
            fontweight='bold', va='top')

def save(fig, stem):
    fig.savefig(OUT / f'{stem}_1200dpi.tiff', bbox_inches='tight', dpi=1200,
                facecolor='white', pil_kwargs={'compression': 'tiff_lzw'})
    fig.savefig(OUT / f'{stem}_vector.pdf', bbox_inches='tight', facecolor='white')
    plt.close(fig)

metrics = read('06_metrics/primary_expression_metrics.tsv')
metrics = metrics[metrics.label_main.isin(['core_essential','high_conf_nonessential'])].copy()
metrics['Essentiality'] = metrics.label_main.map({'core_essential':'Core essential','high_conf_nonessential':'Nonessential'})
palette = {'Core essential': ORANGE, 'Nonessential': BLUE}
primary = read('10_tables/primary_group_comparisons.tsv')

# Figure 1: study design and primary signal
fig = plt.figure(figsize=(7.2, 7.4))
gs = fig.add_gridspec(3, 2, height_ratios=[0.72, 1.45, 1.45], hspace=0.52, wspace=0.32)
ax = fig.add_subplot(gs[0, :]); ax.axis('off')
boxes = [
    (0.01, '584 transcriptomes\n288 conditions', BLUE),
    (0.26, 'Robust expression\nconstraint metrics', TEAL),
    (0.51, 'Abundance and\nstructure adjustment', PURPLE),
    (0.76, 'Independent labels\nproteome, CRISPRi', ORANGE),
]
for x, txt, col in boxes:
    ax.add_patch(plt.Rectangle((x, .23), .20, .54, facecolor='white', edgecolor=col, lw=2))
    ax.text(x+.10, .50, txt, ha='center', va='center', fontsize=7.1, fontweight='bold')
for start,end in [(.212,.255),(.462,.505),(.712,.755)]:
    ax.annotate('', xy=(end,.50), xytext=(start,.50), arrowprops=dict(arrowstyle='->', color=GRAY, lw=1.5))
ax.text(.01,.98,'A',fontweight='bold',fontsize=12,va='top')

for idx,(col,title,ylabel) in enumerate([
    ('median_expr','Median expression','log₂(TPM + 1)'),
    ('mad','Cross-condition MAD','MAD of log₂(TPM + 1)'),
    ('adjusted_mad','Mean-adjusted MAD','Residual log(1 + MAD)'),
    ('adjusted_ocer','Mean-adjusted OCER','Residual log(1 + OCER)'),
]):
    ax = fig.add_subplot(gs[1+idx//2, idx%2])
    sns.violinplot(data=metrics, x='Essentiality', y=col, order=['Nonessential','Core essential'],
                   palette=palette, inner='quartile', cut=0, linewidth=.8, ax=ax)
    ax.set_title(title); ax.set_xlabel(''); ax.set_ylabel(ylabel)
    ax.tick_params(axis='x', rotation=0)
    row = primary[(primary.analysis=='all_high_confidence_labels') & (primary.metric==col)].iloc[0]
    ax.text(.98,.97,f"Δ median = {row.median_difference_E_minus_NE:.3f}\n{sig(row.p_value)}",
            transform=ax.transAxes, ha='right', va='top', fontsize=8,
            bbox=dict(boxstyle='round,pad=.25', fc='white', ec='#BBBBBB', alpha=.9))
    panel(ax, chr(ord('B')+idx))
fig.suptitle('Essential genes occupy a narrower observed expression space', fontsize=13, fontweight='bold', y=.995)
save(fig, 'Figure1_expression_constraint_design')

# Figure 2: robustness and independent labels
fig, axes = plt.subplots(2, 2, figsize=(7.2, 6.5))
ax=axes[0,0]
sub=primary[(primary.analysis=='all_high_confidence_labels') & (primary.metric.isin(['mad','ocer','adjusted_mad','adjusted_ocer']))].copy()
sub['label']=sub.metric.map({'mad':'MAD','ocer':'OCER','adjusted_mad':'Adjusted MAD','adjusted_ocer':'Adjusted OCER'})
order=['MAD','OCER','Adjusted MAD','Adjusted OCER']; sub=sub.set_index('label').loc[order].reset_index()
ax.errorbar(sub.median_difference_E_minus_NE, np.arange(4),
            xerr=[sub.median_difference_E_minus_NE-sub.bootstrap_CI_low, sub.bootstrap_CI_high-sub.median_difference_E_minus_NE],
            fmt='o', color=TEAL, ecolor=TEAL, capsize=3)
ax.axvline(0,color='black',lw=1); ax.set_yticks(range(4),order); ax.invert_yaxis(); ax.set_xlabel('Essential − nonessential median difference'); ax.set_title('Primary effects and bootstrap intervals'); panel(ax,'A')

ax=axes[0,1]
loo=read('07_models/leave_one_project_out.tsv')
sns.boxplot(data=loo,x='metric',y='median_difference_E_minus_NE',order=['mad','ocer'],palette=[TEAL,PURPLE],ax=ax,width=.55)
sns.stripplot(data=loo,x='metric',y='median_difference_E_minus_NE',order=['mad','ocer'],color='black',size=2.5,alpha=.55,ax=ax)
ax.axhline(0,color='black',lw=1); ax.set_xlabel(''); ax.set_xticklabels(['MAD','OCER']); ax.set_ylabel('Difference after omitting one project'); ax.set_title('Leave-one-project-out (32 projects)'); panel(ax,'B')

ax=axes[1,0]
iv=read('10_tables/independent_essentiality_validation.tsv')
iv=iv[iv.metric.isin(['adjusted_mad','adjusted_ocer'])].copy()
iv['source2']=iv.source.replace({'TraDIS_TableS2':'TraDIS','Keio_TableS2':'Keio','PEC_W3110_TableS2':'PEC W3110','Silvis2021_library_essentiality_category':'Silvis library label'})
iv['metric2']=iv.metric.map({'adjusted_mad':'Adjusted MAD','adjusted_ocer':'Adjusted OCER'})
for j,m in enumerate(['Adjusted MAD','Adjusted OCER']):
    d=iv[iv.metric2==m]
    y=np.arange(len(d)) + (j-.5)*.18
    ax.scatter(d.difference_E_minus_NE,y,label=m,s=34,color=[TEAL,PURPLE][j])
ax.axvline(0,color='black',lw=1); ax.set_yticks(np.arange(4),['TraDIS','Keio','PEC W3110','Koo/Silvis']); ax.invert_yaxis(); ax.set_xlabel('Essential − nonessential adjusted value'); ax.set_title('Independent essentiality definitions'); ax.legend(frameon=False); panel(ax,'C')

ax=axes[1,1]
cr=read('10_tables/multivariable_conditional_randomization_summary.tsv')
boot=read('10_tables/hierarchical_project_condition_bootstrap_summary.tsv')
labels=['Conditional randomization\nAdjusted MAD','Conditional randomization\nAdjusted OCER','Hierarchical bootstrap\nAdjusted MAD','Hierarchical bootstrap\nAdjusted OCER']
vals=[cr.iloc[0].z_score,cr.iloc[1].z_score,
      boot.iloc[0]['median']/((boot.iloc[0].ci_high-boot.iloc[0].ci_low)/3.92),
      boot.iloc[1]['median']/((boot.iloc[1].ci_high-boot.iloc[1].ci_low)/3.92)]
ax.barh(np.arange(4),vals,color=[TEAL,PURPLE,TEAL,PURPLE]); ax.axvline(-1.96,color='black',ls='--',lw=1); ax.axvline(0,color='black',lw=1)
ax.set_yticks(np.arange(4),labels); ax.invert_yaxis(); ax.set_xlabel('Standardized evidence (negative = constrained)'); ax.set_title('Dependence-aware inference'); panel(ax,'D')
fig.suptitle('The expression-constraint signal is robust to study composition and labels',fontsize=13,fontweight='bold')
fig.tight_layout(rect=[0,0,1,.96]); save(fig,'Figure2_robustness_and_replication')

# Figure 3: physiological and multi-omic replication
fig,axes=plt.subplots(2,2,figsize=(7.2,6.4))
ax=axes[0,0]
gp=read('10_tables/growth_phase_group_comparisons.tsv')
gp=gp[gp.metric.isin(['adjusted_transition_amplitude','adjusted_amplitude'])].copy()
gp['name']=gp.analysis.replace({'median_across_three_nutrient_series':'Across series','Carbon limitation':'C limitation','Nitrogen limitation':'N limitation','Sulfur limitation':'S limitation'})
ax.barh(np.arange(len(gp)),gp.median_difference_E_minus_NE,color=TEAL)
ax.errorbar(gp.median_difference_E_minus_NE,np.arange(len(gp)),xerr=[gp.median_difference_E_minus_NE-gp.bootstrap_CI_low,gp.bootstrap_CI_high-gp.median_difference_E_minus_NE],fmt='none',ecolor='black',capsize=2)
ax.axvline(0,color='black',lw=1); ax.set_yticks(np.arange(len(gp)),gp.name); ax.invert_yaxis(); ax.set_xlabel('Adjusted transition amplitude difference'); ax.set_title('Growth-to-stationary transition'); panel(ax,'A')

ax=axes[0,1]
pr=read('10_tables/condition_proteome_constraint_results.tsv')
d=pr[pr.analysis=='essential_vs_nonessential']
ax.barh([0,1],d.difference_E_minus_NE,color=[TEAL,PURPLE]); ax.axvline(0,color='black',lw=1)
ax.set_yticks([0,1],['Adjusted protein MAD','Adjusted protein OCER']); ax.invert_yaxis(); ax.set_xlabel('Essential − nonessential'); ax.set_title('Condition-dependent proteome (22 conditions)'); panel(ax,'B')

ax=axes[1,0]
d=pr[pr.analysis=='RNA_protein_constraint_concordance']
ax.bar([0,1],d.median_essential,color=[TEAL,PURPLE]); ax.set_xticks([0,1],['Adjusted MAD','Adjusted OCER']); ax.set_ylabel('RNA–protein Spearman ρ'); ax.set_ylim(0,.45); ax.set_title('RNA–protein constraint concordance');
for i,r in enumerate(d.itertuples()): ax.text(i,r.median_essential+.015,f'{r.median_essential:.3f}',ha='center')
panel(ax,'C')

ax=axes[1,1]
cs=read('10_tables/cross_strain_constraint_validation.tsv')
d=cs[cs.analysis=='essential_vs_nonessential'].copy(); d['label']=d.strain+' '+d.metric.str.replace('MG1655_','').str.replace('BW25113_','').str.replace('adjusted_','')
ax.barh(np.arange(len(d)),d.difference_E_minus_NE,color=[TEAL,PURPLE,TEAL,PURPLE]); ax.axvline(0,color='black',lw=1)
ax.set_yticks(np.arange(len(d)),d.label.str.replace('mad','MAD').str.replace('ocer','OCER')); ax.invert_yaxis(); ax.set_xlabel('Essential − nonessential'); ax.set_title('Cross-strain validation'); panel(ax,'D')
fig.suptitle('Expression constraint extends across physiological transitions, protein, and strain',fontsize=13,fontweight='bold')
fig.tight_layout(rect=[0,0,1,.96]); save(fig,'Figure3_multiscale_replication')

# Figure 4: mechanisms
fig,axes=plt.subplots(2,2,figsize=(7.2,6.2))
ax=axes[0,0]
mech=read('10_tables/mechanism_group_comparisons.tsv')
d=mech[mech.metric=='log10_protein_abundance_ppm'].iloc[0]
ax.bar(['Nonessential','Core essential'],[d.median_nonessential,d.median_essential],color=[BLUE,ORANGE]); ax.set_ylabel('Median log₁₀ abundance (ppm)'); ax.set_title('Protein abundance'); panel(ax,'A')

ax=axes[0,1]
d=mech[mech.metric.isin(['in_curated_multiprotein_complex','pangenome_core'])]
ax.bar(['Complex\nmembership','Pangenome\ncore'],d.odds_ratio,color=[PURPLE,TEAL]); ax.axhline(1,color='black',lw=1); ax.set_ylabel('Odds ratio, essential vs nonessential'); ax.set_title('Structural and evolutionary enrichment');
for i,v in enumerate(d.odds_ratio): ax.text(i,v+.3,f'{v:.2f}',ha='center')
panel(ax,'B')

ax=axes[1,0]
pt=read('10_tables/post_transcriptional_layer_results.tsv'); d=pt[pt.analysis=='essential_vs_nonessential'].copy()
d['label']=d.metric.map({'mRNA_half_life_min':'mRNA half-life','median_translation_efficiency':'Translation efficiency','adjusted_te_mad':'Adjusted TE MAD','protein_half_life_median_hr':'Protein half-life','protein_half_life_mad_hr':'Protein half-life MAD'})
ax.barh(np.arange(len(d)),d.difference_E_minus_NE,color=[BLUE,ORANGE,TEAL,PURPLE,RED]); ax.axvline(0,color='black',lw=1); ax.set_yticks(np.arange(len(d)),d.label); ax.invert_yaxis(); ax.set_xlabel('Essential − nonessential median'); ax.set_title('Post-transcriptional layers'); panel(ax,'C')

ax=axes[1,1]
cc=read('10_tables/complex_coordination_group_comparisons.tsv'); d=cc.iloc[[0,3]].copy()
ax.barh([0,1],d.median_difference,color=[TEAL,PURPLE]); ax.axvline(0,color='black',lw=1); ax.set_yticks([0,1],['RNA coexpression','Protein stoichiometric\ndispersion']); ax.invert_yaxis(); ax.set_xlabel('Complexes with essential subunits − others'); ax.set_title('Complex-level organization'); panel(ax,'D')
fig.suptitle('Expression constraint is embedded in abundance, complexes, and post-transcriptional control',fontsize=13,fontweight='bold')
fig.tight_layout(rect=[0,0,1,.96]); save(fig,'Figure4_mechanistic_context')

# Figure 5: CRISPRi heterogeneity and guide context
h=read('08_validation/Hawkins2020_with_expression_constraints.tsv')
s=read('08_validation/Silvis2021_with_expression_constraints.tsv')
common=read('08_validation/Hawkins_Silvis_common_genes.tsv')
fig,axes=plt.subplots(2,2,figsize=(7.2,6.5))
ax=axes[0,0]
sns.regplot(data=common,x='hawkins_strong_loss',y='silvis_induced_loss',scatter_kws={'s':14,'alpha':.55,'color':BLUE},line_kws={'color':'black'},ax=ax)
rho,p=spearmanr(common.hawkins_strong_loss,common.silvis_induced_loss,nan_policy='omit'); ax.text(.04,.95,f'ρ = {rho:.3f}\n{sig(p)}',transform=ax.transAxes,va='top'); ax.set_title('Shared CRISPRi genes (n = 270)'); ax.set_xlabel('Hawkins strong loss'); ax.set_ylabel('Silvis induced loss'); panel(ax,'A')

ax=axes[0,1]
for x,y,color,title in [(h.adjusted_mad,h.hawkins_strong_loss,BLUE,'Hawkins'),(s.adjusted_mad,s.silvis_induced_loss,ORANGE,'Silvis')]:
    r,p=spearmanr(x,y,nan_policy='omit'); ax.scatter(x,y,s=9,alpha=.32,color=color,label=f'{title}: ρ={r:.3f}')
ax.axvline(0,color='black',lw=.8); ax.set_xlabel('Adjusted MAD'); ax.set_ylabel('Fitness loss'); ax.set_title('Opposite assay-level evidence'); ax.legend(frameon=False); panel(ax,'B')

ax=axes[1,0]
contrast=read('10_tables/crispri_assay_specific_contrasts.tsv')
effects=contrast[contrast.record.eq('study_effect')].copy()
labels=['Adjusted MAD','Adjusted OCER']
for i,metric in enumerate(['adjusted_mad','adjusted_ocer']):
    d=effects[effects.metric.eq(metric)]
    for j,r in enumerate(d.itertuples()):
        y=i + (-.14 if r.dataset=='Hawkins2020' else .14)
        color=BLUE if r.dataset=='Hawkins2020' else ORANGE
        ax.errorbar(r.spearman_rho,y,xerr=[[r.spearman_rho-r.ci_low],[r.ci_high-r.spearman_rho]],fmt='o',color=color,capsize=3)
    delta=contrast[(contrast.record.eq('paired_shared_gene_operon_cluster_bootstrap')) & contrast.metric.eq(metric)].iloc[0]
    ax.text(.98,i,f'Shared genes: Δρ={delta.contrast_rho:.3f}\n95% CI [{delta.contrast_ci_low_z:.3f}, {delta.contrast_ci_high_z:.3f}]',ha='right',va='center',transform=ax.get_yaxis_transform(),fontsize=6.5)
ax.axvline(0,color='black',lw=1); ax.set_yticks(range(2),labels); ax.invert_yaxis(); ax.set_xlabel('Spearman ρ with fitness loss (95% CI)'); ax.set_title('Study effects; paired contrast',fontsize=9,pad=10); ax.legend(handles=[plt.Line2D([0],[0],marker='o',color='w',markerfacecolor=BLUE,label='Hawkins',markersize=6),plt.Line2D([0],[0],marker='o',color='w',markerfacecolor=ORANGE,label='Silvis',markersize=6)],frameon=False,loc='lower left'); panel(ax,'C')

ax=axes[1,1]
gm=read('07_models/crispri_guide_operon_hierarchical_models.tsv'); d=gm[(gm.model=='constraint_operon_guide') & gm.term.isin(['z_adjusted_mad','z_adjusted_ocer','z_median_expr','has_downstream_core_essential'])].copy()
d['label']=d.term.map({'z_adjusted_mad':'Adjusted MAD','z_adjusted_ocer':'Adjusted OCER','z_median_expr':'Median expression','has_downstream_core_essential':'Downstream essential gene'})
ax.errorbar(d.coefficient,np.arange(len(d)),xerr=1.96*d.standard_error,fmt='o',color=TEAL,ecolor=TEAL,capsize=3); ax.axvline(0,color='black',lw=1); ax.set_yticks(np.arange(len(d)),d.label); ax.invert_yaxis(); ax.set_xlabel('Hierarchical-model coefficient'); ax.set_title('Guide and operon context (24,149 guides)'); panel(ax,'D')
fig.suptitle('Observed expression variability is associated with CRISPRi loss in an assay-dependent manner',fontsize=13,fontweight='bold')
fig.tight_layout(rect=[0,0,1,.96]); save(fig,'Figure5_crispri_assay_heterogeneity')

# Figure 6: grouped prediction
fig,axes=plt.subplots(2,2,figsize=(7.2,6.3))
cv=read('07_models/essentiality_operon_grouped_cv.tsv')
names={'baseline':'Expression baseline','baseline_plus_constraint':'+ constraints','full_mechanistic':'+ mechanisms'}
for ax,metric,title in [(axes[0,0],'auroc','Essentiality AUROC'),(axes[0,1],'auprc','Essentiality AUPRC')]:
    d=cv.copy(); d['Model']=d.model.map(names)
    sns.boxplot(data=d,x='Model',y=metric,order=list(names.values()),palette=[BLUE,TEAL,PURPLE],showfliers=False,ax=ax)
    ax.tick_params(axis='x',rotation=15); ax.set_xlabel(''); ax.set_title(title); panel(ax,'A' if metric=='auroc' else 'B')

strict=read('10_tables/silvis_fitness_baseline_decomposition_summary.tsv')
strict=strict[(strict.metric=='spearman') & strict.model.isin(['M1_expression_plus_essentiality','M3_expression_essentiality_constraint'])].copy()
strict['label']=strict.model.map({'M1_expression_plus_essentiality':'Expression +\nessentiality','M3_expression_essentiality_constraint':'+ constraint'})
ax=axes[1,0]
ax.bar(np.arange(2),strict['median'],color=[BLUE,TEAL],width=.62)
ax.errorbar(np.arange(2),strict['median'],yerr=[strict['median']-strict['q025'],strict['q975']-strict['median']],fmt='none',ecolor='black',capsize=3)
ax.set_xticks(np.arange(2),strict['label']); ax.set_ylim(.45,.85); ax.set_ylabel('Held-out Spearman ρ'); ax.set_title('Strict Silvis baseline',fontsize=9,pad=10); panel(ax,'C')

ax=axes[1,1]
oof=read('10_tables/silvis_oof_operon_cluster_bootstrap.tsv')
inc=oof[oof.analysis.eq('increment')].iloc[0]
ax.errorbar([0],[inc.estimate],yerr=[[inc.estimate-inc.operon_cluster_bootstrap_ci_low],[inc.operon_cluster_bootstrap_ci_high-inc.estimate]],fmt='o',color=TEAL,capsize=5,ms=7)
ax.axhline(0,color='black',lw=1); ax.set_xlim(-.8,.8); ax.set_xticks([0],['+ constraint']); ax.set_ylabel('OOF Δ Spearman ρ'); ax.set_title('OOF increment beyond baseline',fontsize=9,pad=10); ax.text(.98,.96,f'Δρ={inc.estimate:.3f}\n95% CI [{inc.operon_cluster_bootstrap_ci_low:.3f}, {inc.operon_cluster_bootstrap_ci_high:.3f}]',ha='right',va='top',transform=ax.transAxes,fontsize=7,bbox=dict(boxstyle='round,pad=.2',fc='white',ec='#BBBBBB',alpha=.9)); panel(ax,'D')
fig.suptitle('Constraint adds modest Silvis rank information beyond essentiality',fontsize=13,fontweight='bold')
fig.tight_layout(rect=[0,0,1,.96]); save(fig,'Figure6_grouped_prediction')

# Supplementary figures are rasterized from vector PDFs by
# 15_render_supplementary_figures_1200dpi.py after this script finishes.
copy_map={
 'Figure1_data_quality.pdf':'FigureS1_data_quality_vector.pdf',
 'Figure4_growth_phase_transition.pdf':'FigureS2_growth_phase_transition_vector.pdf',
 'Figure6_robustness_and_enrichment.pdf':'FigureS3_alternative_metrics_and_enrichment_vector.pdf',
 'Figure7_protein_and_complex_mechanisms.pdf':'FigureS4_protein_and_complex_mechanisms_vector.pdf',
 'Figure8_sensitivity_and_negative_controls.pdf':'FigureS5_sensitivity_and_negative_controls_vector.pdf',
 'Figure9_crispri_heterogeneity_and_prediction.pdf':'FigureS6_crispri_endpoint_detail_vector.pdf',
 'Figure13_direct_human_homology_and_target_ranking.pdf':'FigureS7_exploratory_target_ranking_vector.pdf',
}
for src,dst in copy_map.items():
    shutil.copy2(ROOT/'09_figures'/src,SUPP_OUT/dst)

print(f'Created figures in {OUT}')
