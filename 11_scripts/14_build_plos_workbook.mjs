import fs from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { Workbook, SpreadsheetFile } from '@oai/artifact-tool';

const ROOT=path.resolve(path.dirname(fileURLToPath(import.meta.url)),'..');
const OUT=path.join(ROOT,'14_submission_package');

function parseTSV(text){
  const lines=text.trim().split(/\r?\n/);
  const headers=lines[0].split('\t');
  const rows=lines.slice(1).map(line=>line.split('\t').map(v=>{
    if(v==='') return null;
    const n=Number(v);
    return Number.isFinite(n) && String(v).trim()!=='' ? n : v;
  }));
  return {headers,rows};
}

async function load(rel){ return parseTSV(await fs.readFile(path.join(ROOT,rel),'utf8')); }

function colName(n){ let s=''; while(n){n--;s=String.fromCharCode(65+n%26)+s;n=Math.floor(n/26);} return s; }

function styleSheet(sheet, nRows, nCols, widths={}){
  sheet.showGridLines=false;
  sheet.freezePanes.freezeRows(1);
  const last=colName(nCols);
  const head=sheet.getRange(`A1:${last}1`);
  head.format.fill='#315A74'; head.format.font={bold:true,color:'#FFFFFF'};
  head.format.wrapText=true; head.format.rowHeight=30;
  const all=sheet.getRange(`A1:${last}${Math.max(1,nRows+1)}`);
  all.format.borders={preset:'all',style:'thin',color:'#D8E0E6'};
  all.format.verticalAlignment='center'; all.format.wrapText=true;
  for(let c=1;c<=nCols;c++){
    const letter=colName(c);
    sheet.getRange(`${letter}:${letter}`).format.columnWidth=widths[c]||15;
  }
  if(nRows>0){
    sheet.getRange(`A2:${last}${nRows+1}`).conditionalFormats.add('expression',{
      formula:'=MOD(ROW(),2)=0',format:{fill:'#F5F8FA'}
    });
  }
}

function addDataSheet(wb,name,data,source){
  const sh=wb.worksheets.add(name);
  const headers=source ? ['source_file',...data.headers] : data.headers;
  const rows=source ? data.rows.map(r=>[source,...r]) : data.rows;
  sh.getRangeByIndexes(0,0,1,headers.length).values=[headers];
  if(rows.length) sh.getRangeByIndexes(1,0,rows.length,headers.length).values=rows;
  const widths={1:31};
  headers.forEach((h,i)=>{ if(/analysis|metric|model|source|predictor|outcome|term|label|dataset/i.test(h)) widths[i+1]=24; });
  styleSheet(sh,rows.length,headers.length,widths);
  return sh;
}

function combine(blocks){
  const all=[];
  for(const b of blocks) for(const h of b.data.headers) if(!all.includes(h)) all.push(h);
  const rows=[];
  for(const b of blocks){
    const idx=Object.fromEntries(b.data.headers.map((h,i)=>[h,i]));
    for(const r of b.data.rows) rows.push([b.block,b.source,...all.map(h=>idx[h]===undefined?null:r[idx[h]])]);
  }
  return {headers:['analysis_block','source_file',...all],rows};
}

const wb=Workbook.create();
const readme=wb.worksheets.add('README');
readme.showGridLines=false;
readme.getRange('A1:H1').merge(); readme.getRange('A1').values=[['PLOS Computational Biology — S1 Data']];
readme.getRange('A1:H1').format.fill='#183B50'; readme.getRange('A1:H1').format.font={bold:true,color:'#FFFFFF',size:18}; readme.getRange('A1:H1').format.rowHeight=34;
const notes=[
 ['Manuscript','Observed expression variability of essential Escherichia coli genes is reduced across conditions, whereas its association with CRISPRi fitness is assay dependent'],
 ['Scope','Figure source tables, primary effects, robustness, independent platform and cross-species validation, prediction, and mechanism summaries.'],
 ['Metric direction','Lower adjusted MAD/OCER means narrower variability than expected at the same median expression.'],
 ['OCER definition','Q95 − Q05 across 288 condition medians; it is an observed range, not a tolerance boundary.'],
 ['Essential label','Essential in both Goodall TraDIS initial-library and LB-outgrowth classifications.'],
 ['Nonessential label','Nonessential in both Goodall classifications.'],
 ['CRISPRi interpretation','Silvis adds modest distributed rank information beyond expression plus essentiality. Complete Hawkins is null; operon-safe targets recover the expected association and downstream-risk targets reverse it.'],
 ['Reproducibility','Random seed 2026; source checksums and scripts are in the full analysis package.'],
 ['Source-data organization','Source_Data_Fig1 through Source_Data_Fig6 provide the tabular values used in each main figure.'],
 ['Independent replication','M3D gives partial platform replication; the B. subtilis BKE strict sensitivity comparison retains both adjusted effects.'],
 ['Gene-level replication','PRECISE–M3D and reciprocal-best-hit cross-species constraint ranks are reproducible.'],
 ['Strict fitness baseline','Constraint adds modest Silvis rank-prediction value beyond expression plus essentiality.'],
 ['Priority strengthening','Split-half reliability, equal-count resampling, cross-fitted residual/top-k tests, operon-safe and guide-quality analyses, complex matching, stoichiometry, and noncausal mediation are included.'],
];
readme.getRange('A3:B15').values=notes;
readme.getRange('A3:A15').format.font={bold:true,color:'#183B50'}; readme.getRange('A3:B15').format.borders={preset:'all',style:'thin',color:'#D8E0E6'};
readme.getRange('A3:A15').format.fill='#DCEAF2'; readme.getRange('A:B').format.wrapText=true; readme.getRange('A:A').format.columnWidth=24; readme.getRange('B:B').format.columnWidth=92;
readme.getRange('D3:E3').values=[['QA formula','Value']]; readme.getRange('D3:E3').format.fill='#315A74'; readme.getRange('D3:E3').format.font={bold:true,color:'#FFFFFF'};
readme.getRange('D4:D8').values=[['Primary-effect rows'],['Independent-label rows'],['CRISPRi meta rows'],['Negative primary effects'],['Independent-replication rows']];
readme.getRange('D3:E8').format.borders={preset:'all',style:'thin',color:'#D8E0E6'}; readme.getRange('D:D').format.columnWidth=28; readme.getRange('E:E').format.columnWidth=16;

addDataSheet(wb,'Primary_Effects',await load('10_tables/primary_group_comparisons.tsv'),'10_tables/primary_group_comparisons.tsv');
addDataSheet(wb,'Multivariable',await load('07_models/multivariable_clustered_models.tsv'),'07_models/multivariable_clustered_models.tsv');
addDataSheet(wb,'Independent_Labels',await load('10_tables/independent_essentiality_validation.tsv'),'10_tables/independent_essentiality_validation.tsv');
addDataSheet(wb,'Growth_Transition',combine([
  {block:'group_comparisons',source:'10_tables/growth_phase_group_comparisons.tsv',data:await load('10_tables/growth_phase_group_comparisons.tsv')},
  {block:'repeated_model',source:'07_models/growth_phase_repeated_nutrient_model.tsv',data:await load('07_models/growth_phase_repeated_nutrient_model.tsv')}
]),null);
addDataSheet(wb,'Protein_CrossStrain',combine([
  {block:'condition_proteome',source:'10_tables/condition_proteome_constraint_results.tsv',data:await load('10_tables/condition_proteome_constraint_results.tsv')},
  {block:'cross_strain',source:'10_tables/cross_strain_constraint_validation.tsv',data:await load('10_tables/cross_strain_constraint_validation.tsv')},
  {block:'growth_ori',source:'10_tables/growth_rate_oriC_adjustment_results.tsv',data:await load('10_tables/growth_rate_oriC_adjustment_results.tsv')}
]),null);
addDataSheet(wb,'CRISPRi_Correlations',await load('10_tables/crispri_harmonized_heterogeneity.tsv'),'10_tables/crispri_harmonized_heterogeneity.tsv');
addDataSheet(wb,'CRISPRi_Meta',await load('10_tables/crispri_two_dataset_random_effects_meta.tsv'),'10_tables/crispri_two_dataset_random_effects_meta.tsv');
addDataSheet(wb,'Prediction',combine([
  {block:'essentiality_grouped_cv',source:'10_tables/essentiality_operon_grouped_cv_summary.tsv',data:await load('10_tables/essentiality_operon_grouped_cv_summary.tsv')},
  {block:'silvis_ablation',source:'10_tables/silvis_mechanistic_grouped_cv_summary.tsv',data:await load('10_tables/silvis_mechanistic_grouped_cv_summary.tsv')},
  {block:'two_dataset_crispri',source:'10_tables/crispri_grouped_cv_summary.tsv',data:await load('10_tables/crispri_grouped_cv_summary.tsv')}
]),null);
addDataSheet(wb,'Mechanisms',combine([
  {block:'mechanism_groups',source:'10_tables/mechanism_group_comparisons.tsv',data:await load('10_tables/mechanism_group_comparisons.tsv')},
  {block:'post_transcriptional',source:'10_tables/post_transcriptional_layer_results.tsv',data:await load('10_tables/post_transcriptional_layer_results.tsv')},
  {block:'network',source:'10_tables/network_centrality_results.tsv',data:await load('10_tables/network_centrality_results.tsv')},
  {block:'complex_coordination',source:'10_tables/complex_coordination_group_comparisons.tsv',data:await load('10_tables/complex_coordination_group_comparisons.tsv')}
]),null);
addDataSheet(wb,'Independent_Replication',await load('10_tables/independent_crossplatform_crossspecies_replication.tsv'),'10_tables/independent_crossplatform_crossspecies_replication.tsv');
addDataSheet(wb,'M3D_Discrepancy',combine([
  {block:'pca_summary',source:'10_tables/m3d_failure_mode_pca_summary.tsv',data:await load('10_tables/m3d_failure_mode_pca_summary.tsv')},
  {block:'condition_composition',source:'10_tables/m3d_failure_mode_condition_composition.tsv',data:await load('10_tables/m3d_failure_mode_condition_composition.tsv')},
  {block:'condition_dynamic_range',source:'10_tables/m3d_failure_mode_condition_dynamic_range.tsv',data:await load('10_tables/m3d_failure_mode_condition_dynamic_range.tsv')},
  {block:'mean_variance_bins',source:'10_tables/m3d_failure_mode_mean_variance_bins.tsv',data:await load('10_tables/m3d_failure_mode_mean_variance_bins.tsv')}
]),null);
addDataSheet(wb,'Gene_Reproducibility',combine([
  {block:'rank_correlations',source:'10_tables/gene_level_constraint_reproducibility.tsv',data:await load('10_tables/gene_level_constraint_reproducibility.tsv')},
  {block:'top_decile_overlap',source:'10_tables/top_decile_constraint_overlap.tsv',data:await load('10_tables/top_decile_constraint_overlap.tsv')},
  {block:'reciprocal_best_hits',source:'03_mapping/ecoli_bsubtilis_reciprocal_best_hits.tsv',data:await load('03_mapping/ecoli_bsubtilis_reciprocal_best_hits.tsv')}
]),null);
addDataSheet(wb,'Fitness_Baselines',combine([
  {block:'model_summary',source:'10_tables/silvis_fitness_baseline_decomposition_summary.tsv',data:await load('10_tables/silvis_fitness_baseline_decomposition_summary.tsv')},
  {block:'paired_increment_descriptives',source:'10_tables/silvis_constraint_increment_tests.tsv',data:await load('10_tables/silvis_constraint_increment_tests.tsv')},
  {block:'operon_cluster_oof_inference',source:'10_tables/silvis_oof_operon_cluster_bootstrap.tsv',data:await load('10_tables/silvis_oof_operon_cluster_bootstrap.tsv')}
]),null);
addDataSheet(wb,'Reliability_Resampling',combine([
  {block:'split_half_summary',source:'10_tables/platform_split_half_reliability_summary.tsv',data:await load('10_tables/platform_split_half_reliability_summary.tsv')},
  {block:'attenuation_correction',source:'10_tables/platform_reliability_adjusted_correlations.tsv',data:await load('10_tables/platform_reliability_adjusted_correlations.tsv')},
  {block:'equal_condition_count',source:'10_tables/precise_equal_condition_resampling_summary.tsv',data:await load('10_tables/precise_equal_condition_resampling_summary.tsv')}
]),null);
addDataSheet(wb,'Silvis_Increment',combine([
  {block:'crossfitted_summary',source:'10_tables/silvis_crossfitted_residual_topk_summary.tsv',data:await load('10_tables/silvis_crossfitted_residual_topk_summary.tsv')},
  {block:'topk_increment_descriptives',source:'10_tables/silvis_topk_constraint_increment_tests.tsv',data:await load('10_tables/silvis_topk_constraint_increment_tests.tsv')},
  {block:'operon_cluster_oof_inference',source:'10_tables/silvis_oof_operon_cluster_bootstrap.tsv',data:await load('10_tables/silvis_oof_operon_cluster_bootstrap.tsv')}
]),null);
addDataSheet(wb,'Hawkins_Strata',combine([
  {block:'stratified_correlations',source:'10_tables/hawkins_operon_safe_quality_stratified_correlations.tsv',data:await load('10_tables/hawkins_operon_safe_quality_stratified_correlations.tsv')},
  {block:'risk_interactions',source:'07_models/hawkins_constraint_operon_risk_interactions.tsv',data:await load('07_models/hawkins_constraint_operon_risk_interactions.tsv')}
]),null);
addDataSheet(wb,'Mechanism_Strengthening',combine([
  {block:'complex_matching',source:'10_tables/complex_matched_constraint_analysis.tsv',data:await load('10_tables/complex_matched_constraint_analysis.tsv')},
  {block:'stoichiometric_imbalance',source:'10_tables/complex_stoichiometric_imbalance_analysis.tsv',data:await load('10_tables/complex_stoichiometric_imbalance_analysis.tsv')},
  {block:'statistical_mediation_noncausal',source:'10_tables/statistical_mediation_noncausal.tsv',data:await load('10_tables/statistical_mediation_noncausal.tsv')}
]),null);
addDataSheet(wb,'Literature_Comparison',await load('10_tables/literature_comparison.tsv'),'10_tables/literature_comparison.tsv');
addDataSheet(wb,'Source_Data_Fig1',await load('10_tables/primary_group_comparisons.tsv'),'10_tables/primary_group_comparisons.tsv');
addDataSheet(wb,'Source_Data_Fig2',combine([
  {block:'expression_matching',source:'10_tables/expression_matching_summary.tsv',data:await load('10_tables/expression_matching_summary.tsv')},
  {block:'permutation_summary',source:'10_tables/multivariable_conditional_randomization_summary.tsv',data:await load('10_tables/multivariable_conditional_randomization_summary.tsv')},
  {block:'hierarchical_bootstrap',source:'10_tables/hierarchical_project_condition_bootstrap_summary.tsv',data:await load('10_tables/hierarchical_project_condition_bootstrap_summary.tsv')}
]),null);
addDataSheet(wb,'Source_Data_Fig3',combine([
  {block:'growth_transition',source:'10_tables/growth_phase_group_comparisons.tsv',data:await load('10_tables/growth_phase_group_comparisons.tsv')},
  {block:'protein_constraint',source:'10_tables/condition_proteome_constraint_results.tsv',data:await load('10_tables/condition_proteome_constraint_results.tsv')},
  {block:'strain_replication',source:'10_tables/cross_strain_constraint_validation.tsv',data:await load('10_tables/cross_strain_constraint_validation.tsv')}
]),null);
addDataSheet(wb,'Source_Data_Fig4',combine([
  {block:'mechanisms',source:'10_tables/mechanism_group_comparisons.tsv',data:await load('10_tables/mechanism_group_comparisons.tsv')},
  {block:'complex_matching',source:'10_tables/complex_matched_constraint_analysis.tsv',data:await load('10_tables/complex_matched_constraint_analysis.tsv')},
  {block:'stoichiometry',source:'10_tables/complex_stoichiometric_imbalance_analysis.tsv',data:await load('10_tables/complex_stoichiometric_imbalance_analysis.tsv')}
]),null);
addDataSheet(wb,'Source_Data_Fig5',combine([
  {block:'correlations',source:'10_tables/crispri_constraint_correlations.tsv',data:await load('10_tables/crispri_constraint_correlations.tsv')},
  {block:'study_contrasts',source:'10_tables/crispri_assay_specific_contrasts.tsv',data:await load('10_tables/crispri_assay_specific_contrasts.tsv')},
  {block:'guide_model',source:'07_models/crispri_guide_operon_hierarchical_models.tsv',data:await load('07_models/crispri_guide_operon_hierarchical_models.tsv')}
]),null);
addDataSheet(wb,'Source_Data_Fig6',combine([
  {block:'essentiality_prediction',source:'10_tables/essentiality_operon_grouped_cv_summary.tsv',data:await load('10_tables/essentiality_operon_grouped_cv_summary.tsv')},
  {block:'strict_silvis_baseline',source:'10_tables/silvis_fitness_baseline_decomposition_summary.tsv',data:await load('10_tables/silvis_fitness_baseline_decomposition_summary.tsv')},
  {block:'strict_silvis_oof_increment',source:'10_tables/silvis_oof_operon_cluster_bootstrap.tsv',data:await load('10_tables/silvis_oof_operon_cluster_bootstrap.tsv')}
]),null);
addDataSheet(wb,'Reviewer_Remediation',combine([
  {block:'Tsuru_direct_benchmark',source:'10_tables/tsuru2024_direct_benchmark.tsv',data:await load('10_tables/tsuru2024_direct_benchmark.tsv')},
  {block:'permutation_strata',source:'10_tables/covariate_stratified_label_permutation_strata.tsv',data:await load('10_tables/covariate_stratified_label_permutation_strata.tsv')},
  {block:'p_value_underflow_notes',source:'10_tables/p_value_numerical_underflow_notes.tsv',data:await load('10_tables/p_value_numerical_underflow_notes.tsv')}
]),null);

const dict=wb.worksheets.add('Data_Dictionary');
const dictRows=[
 ['median_expr','Median log2(TPM+1) across 288 condition medians','Higher means greater typical RNA abundance'],
 ['mad','Median absolute deviation across conditions','Lower means less typical variability'],
 ['ocer','Q95−Q05 observed cross-condition expression range','Lower means narrower observed span'],
 ['adjusted_mad','Residual log(1+MAD) after spline adjustment for median expression','Negative means more constrained than abundance expectation'],
 ['adjusted_ocer','Residual log(1+OCER) after spline adjustment for median expression','Negative means narrower than abundance expectation'],
 ['median_difference_E_minus_NE','Median(core essential) − median(nonessential)','Negative constraint effect supports hypothesis'],
 ['silvis_induced_loss','1 − induced relative fitness','Higher means larger fitness loss'],
 ['hawkins_strong_loss','Median weak-guide fitness − median strong-guide fitness','Higher means stronger dose-related loss'],
 ['spearman_rho','Rank correlation','Negative constraint–loss correlation means lower constraint metric predicts greater loss'],
  ['I2_percent','Between-study heterogeneity percentage','High values indicate substantial assay inconsistency; not a pooled-effect headline'],
 ['auroc / auprc','Grouped classification discrimination','Higher is better'],
 ['brier / rmse','Calibration or prediction error','Lower is better'],
 ['dataset','Named expression compendium used for a comparison','PRECISE, M3D, or B. subtilis GSE27219'],
  ['analysis','Primary or sensitivity analysis label','The M3D no-genetic subset excludes explicit genetic-perturbation annotations'],
 ['cliffs_delta_E_vs_NE','P(essential > nonessential) minus P(essential < nonessential)','Negative values mean the essential group tends to have a lower metric'],
  ['bootstrap_CI_low / high','2.5th and 97.5th percentiles; the primary PRECISE gene-resampling analysis uses 3,000 replicates','Consult each source table for analysis-specific resampling counts'],
 ['fold_over_random','Observed top-decile overlap divided by hypergeometric expectation','Values above 1 indicate more overlap than random'],
 ['essentiality_binary','1 for core essential; 0 for high-confidence nonessential','Used only in the fixed-set strict Silvis baseline decomposition'],
  ['median_improvement','Paired new-model minus baseline performance across repeated grouped splits; errors sign-reversed','Descriptive split distribution only; inferential uncertainty uses operon-clustered OOF bootstrap'],
 ['spearman_brown_reliability','2r_half/(1+r_half)','Estimated full-dataset rank reliability from random split halves'],
 ['constraint_score','Negative mean of standardized adjusted MAD and OCER','Higher means more constrained than abundance expectation'],
 ['strict_operon_safe','Singleton or terminal gene in a curated operon','Reduces risk that CRISPRi blocks downstream transcription'],
 ['operon_risk','At least one downstream core-essential gene','Measured fitness may include a polarity effect'],
  ['indirect_product_a_times_b','Product-of-coefficients descriptive mediation estimate','Noncausal; small or inconsistent paths do not establish mechanism'],
  ['covariate_stratified_permuted_difference','Permuted essential minus nonessential median difference','Labels were permuted only within the documented propensity-and-binary-covariate strata'],
  ['p_value = 1e-300','Floating-point underflow display bound','Read as P < 1e-300, never as P = 0'],
];
dict.getRange('A1:C1').values=[['field','definition','interpretation']]; dict.getRange(`A2:C${dictRows.length+1}`).values=dictRows; styleSheet(dict,dictRows.length,3,{1:28,2:62,3:62});

// Cross-sheet formulas are added only after all referenced worksheets exist.
readme.getRange('E4').formulas=[['=COUNTA(Primary_Effects!A2:A1000)']];
readme.getRange('E5').formulas=[['=COUNTA(Independent_Labels!A2:A1000)']];
readme.getRange('E6').formulas=[['=COUNTA(CRISPRi_Meta!A2:A1000)']];
readme.getRange('E7').formulas=[['=COUNTIF(Primary_Effects!H2:H1000,"<0")']];
readme.getRange('E8').formulas=[["=COUNTA('Independent_Replication'!A2:A1000)"]];

await fs.mkdir(OUT,{recursive:true});
const blob=await SpreadsheetFile.exportXlsx(wb);
await blob.save(path.join(OUT,'PLOS_CompBio_Supplementary_Data.xlsx'));
const inspect=await wb.inspect({kind:'sheet',include:'id,name',maxChars:5000});
console.log(inspect.ndjson || inspect);
const keyCheck=await wb.inspect({kind:'table',range:'README!A1:E15',include:'values,formulas',tableMaxRows:20,tableMaxCols:8,maxChars:6000});
console.log(keyCheck.ndjson || keyCheck);
const formulaErrors=await wb.inspect({kind:'match',searchTerm:'#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A',options:{useRegex:true,maxResults:300},summary:'final formula error scan',maxChars:5000});
console.log(formulaErrors.ndjson || formulaErrors);
const previewRanges={M3D_Discrepancy:'A1:Q35',Gene_Reproducibility:'A1:Z35',Fitness_Baselines:'A1:P33',Reliability_Resampling:'A1:R35',Silvis_Increment:'A1:Q40',Hawkins_Strata:'A1:Q45',Mechanism_Strengthening:'A1:R65',Literature_Comparison:'A1:N10',Reviewer_Remediation:'A1:N45'};
for(const name of ['README','Primary_Effects','Multivariable','Independent_Labels','Growth_Transition','Protein_CrossStrain','CRISPRi_Correlations','CRISPRi_Meta','Prediction','Mechanisms','Independent_Replication','M3D_Discrepancy','Gene_Reproducibility','Fitness_Baselines','Reliability_Resampling','Silvis_Increment','Hawkins_Strata','Mechanism_Strengthening','Literature_Comparison','Source_Data_Fig1','Source_Data_Fig2','Source_Data_Fig3','Source_Data_Fig4','Source_Data_Fig5','Source_Data_Fig6','Reviewer_Remediation','Data_Dictionary']){
  const options={sheetName:name,autoCrop:'all',scale:1,format:'png'};
  if(previewRanges[name]) options.range=previewRanges[name];
  const preview=await wb.render(options);
  await fs.writeFile(path.join(OUT,`preview_${name}.png`),new Uint8Array(await preview.arrayBuffer()));
}
