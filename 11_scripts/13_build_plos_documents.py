from pathlib import Path
from datetime import date
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.style import WD_STYLE_TYPE

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / '14_submission_package'
FIG = OUT / 'figures'
OUT.mkdir(parents=True, exist_ok=True)

TITLE = 'Observed expression variability of essential Escherichia coli genes is reduced across conditions, whereas its association with CRISPRi fitness is assay dependent'
SHORT = 'Observed essential-gene variability'

ABSTRACT = """Essential genes are usually identified by loss-of-function experiments, yet essentiality may also be associated with narrower expression states among viable physiological conditions. We quantified observed expression variability in 584 single-protocol RNA-sequencing profiles of Escherichia coli K-12 MG1655 spanning 288 conditions. We measured the median absolute deviation (MAD) and an observed 95th–5th percentile expression range (OCER), then nonlinearly adjusted both for median abundance. Among 325 conservative core-essential and 3,401 high-confidence nonessential genes, essential genes had lower adjusted MAD (median difference −0.073; P=8.0×10−39) and OCER (−0.169; P=2.1×10−36). Effects persisted in multivariable, expression-matched, hierarchical-resampling, covariate-stratified label-permutation, and independent-label analyses. In an independent Bacillus subtilis compendium, the same direction was retained in a strict sensitivity comparison between SubtiWiki-essential genes absent from the viable BKE deletion collection and BKE-deletable genes. An older E. coli microarray compendium gave platform-dependent group results despite high split-half reliability. Gene-level ranks correlated between RNA-seq and microarray data (adjusted MAD/OCER Spearman ρ=0.440/0.565) and across 844 E. coli–B. subtilis reciprocal-best-hit pairs (ρ=0.351/0.375). Direct comparison with the published Tsuru environmental-variability metric gave rank correlations of 0.773 and 0.847 for adjusted MAD and OCER. In Silvis, training-fold-adjusted constraint provided modest incremental rank information beyond expression and essentiality, whereas the complete Hawkins dataset showed no corresponding association. In a paired shared-gene sensitivity analysis, the adjusted-MAD association was more negative in Silvis, whereas the adjusted-OCER contrast was compatible with zero. An operon-architecture sensitivity analysis found positive associations among singleton or terminal targets and reversed associations when downstream core-essential genes were at risk, consistent with a contribution from polarity that guide-quality weighting alone did not remove. Thus, observed expression variability is reproducible in several settings, but its group effects, extreme-range estimates, and fitness associations depend on platform and perturbation context; it is not a universal dosage-tolerance window."""

AUTHOR_SUMMARY = """Genes that a cell cannot live without are called essential genes. We asked whether these genes are also less free to change how strongly they are expressed while the cell remains alive. Across hundreds of Escherichia coli expression profiles, essential genes usually changed less than nonessential genes even after accounting for their higher average expression. The pattern was strong in a different bacterial species and appeared at the protein level, during growth transitions, and in two E. coli strains. However, an older microarray collection did not reproduce every measure, showing that the metric and experiments included matter. We also tested whether observed expression-variability metrics were associated with what happens when genes are experimentally repressed. Training-fold-adjusted constraint added modest rank information for fitness loss in one CRISPR interference study but not in another. Guide efficiency and effects on neighboring genes may help explain this difference. We conclude that restricted expression is a useful and reproducible feature of essential genes, especially when measured by typical variability, but it is not a direct measurement of a universal safe dosage range. This boundary is important when connecting observational expression data to experimental perturbations."""

def setup(doc, letter=True, line_numbers=False):
    sec=doc.sections[0]
    sec.page_width=Inches(8.5); sec.page_height=Inches(11)
    sec.top_margin=sec.bottom_margin=Inches(1)
    sec.left_margin=sec.right_margin=Inches(1)
    normal=doc.styles['Normal']; normal.font.name='Arial'; normal.font.size=Pt(11)
    normal._element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')
    normal.paragraph_format.line_spacing=2 if line_numbers else 1.15
    normal.paragraph_format.space_after=Pt(0 if line_numbers else 6)
    for name,size,bold in [('Title',16,True),('Heading 1',14,True),('Heading 2',12,True),('Heading 3',11,True)]:
        st=doc.styles[name]; st.font.name='Arial'; st.font.size=Pt(size); st.font.bold=bold
        st._element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')
        st.font.color.rgb=RGBColor(0,0,0); st.paragraph_format.space_before=Pt(12); st.paragraph_format.space_after=Pt(6)
    if line_numbers:
        sectPr=sec._sectPr
        ln=OxmlElement('w:lnNumType'); ln.set(qn('w:countBy'),'1'); ln.set(qn('w:restart'),'continuous'); ln.set(qn('w:distance'),'360')
        sectPr.append(ln)
    add_page_number(sec.footer.paragraphs[0])
    sec.header.paragraphs[0].text=SHORT
    sec.header.paragraphs[0].style=doc.styles['Normal']; sec.header.paragraphs[0].alignment=WD_ALIGN_PARAGRAPH.RIGHT

def add_page_number(p):
    p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    run=p.add_run(); fld=OxmlElement('w:fldSimple'); fld.set(qn('w:instr'),'PAGE'); run._r.addnext(fld)

def shade(cell,fill):
    tcPr=cell._tc.get_or_add_tcPr(); shd=OxmlElement('w:shd'); shd.set(qn('w:fill'),fill); tcPr.append(shd)

def set_cell_text(cell,text,bold=False,color=None,size=9):
    cell.text=''; p=cell.paragraphs[0]; r=p.add_run(str(text)); r.bold=bold; r.font.name='Arial'; r.font.size=Pt(size)
    r._element.rPr.rFonts.set(qn('w:eastAsia'),'Noto Sans CJK SC')
    if color: r.font.color.rgb=RGBColor(*color)
    cell.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER

def add_table(doc, headers, rows, widths=None):
    t=doc.add_table(rows=1,cols=len(headers)); t.alignment=WD_TABLE_ALIGNMENT.CENTER; t.style='Table Grid'
    for i,h in enumerate(headers): set_cell_text(t.rows[0].cells[i],h,True,(255,255,255),8.5); shade(t.rows[0].cells[i],'315A74')
    for row in rows:
        cells=t.add_row().cells
        for i,v in enumerate(row): set_cell_text(cells[i],v,False,None,8.3)
    return t

def add_heading(doc,text,level=1):
    return doc.add_heading(text,level=level)

def add_para(doc,text='',bold_prefix=None,italic=False,align=None):
    p=doc.add_paragraph()
    if bold_prefix and text.startswith(bold_prefix):
        r=p.add_run(bold_prefix); r.bold=True; p.add_run(text[len(bold_prefix):])
    else:
        r=p.add_run(text); r.italic=italic
    if align is not None: p.alignment=align
    return p

def placeholder(doc,text):
    p=doc.add_paragraph(); r=p.add_run(text); r.bold=True
    r.font.highlight_color=7  # yellow
    return p

def add_equation(doc,text,number=None):
    p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    r=p.add_run(text + (f'    ({number})' if number else '')); r.font.name='Cambria Math'; r.font.size=Pt(11)
    return p

def italic_species_title(doc):
    p=doc.add_paragraph(style='Title'); p.alignment=WD_ALIGN_PARAGRAPH.CENTER
    parts=TITLE.split('Escherichia coli')
    p.add_run(parts[0]); r=p.add_run('Escherichia coli'); r.italic=True; p.add_run(parts[1])

def make_manuscript():
    doc=Document(); setup(doc,line_numbers=True)
    italic_species_title(doc)
    add_para(doc,'Yuan-Nong Ye¹,²†*, Lu-Yao Tian¹,²†, Ying Qiu¹,², Lu Lei¹,², Peng Guo¹,²',align=WD_ALIGN_PARAGRAPH.CENTER)
    add_para(doc,'¹ Guizhou Key Laboratory of Microbiome and Infectious Disease Prevention and Control, School of Biology and Engineering, Guizhou Medical University, Guiyang, China',align=WD_ALIGN_PARAGRAPH.CENTER)
    add_para(doc,'² Laboratory of Intelligent Analysis and Mining for Biomedical Big Data, Department of Medical Artificial Intelligence, School of Biology and Engineering (Modern Industrial College of Health Medicine), Guizhou Medical University, Guiyang, China',align=WD_ALIGN_PARAGRAPH.CENTER)
    add_para(doc,'† These authors contributed equally to this work.',align=WD_ALIGN_PARAGRAPH.CENTER)
    add_para(doc,'* Corresponding author: Yuan-Nong Ye (yyngmc@gmail.com); ORCID: 0000-0002-2029-4558',align=WD_ALIGN_PARAGRAPH.CENTER)
    add_para(doc,f'Short title: {SHORT}')
    add_para(doc,'Keywords: essential genes; expression constraint; CRISPR interference; transcriptomics; proteomics; Escherichia coli; systems biology')
    add_para(doc,f'Abstract word count: {len(ABSTRACT.split())}; Author Summary word count: {len(AUTHOR_SUMMARY.split())}')

    add_heading(doc,'Abstract',1); add_para(doc,ABSTRACT)
    add_heading(doc,'Author Summary',1); add_para(doc,AUTHOR_SUMMARY)

    add_heading(doc,'Introduction',1)
    intro=[
    "Essential genes define the minimum set of functions required for growth in a specified genetic and environmental context. In Escherichia coli, transposon-insertion screens, targeted deletion collections, and curated comparisons have converged on a few hundred genes whose disruption is incompatible with growth under standard laboratory conditions [1–4]. These studies classify whether a gene can be eliminated, but they do not directly describe how much its expression may vary while the cell remains viable.",
    "Large, consistently processed transcriptome compendia now make it possible to characterize the expression states that bacteria actually occupy across diverse physiological conditions. PRECISE-1K combines single-protocol RNA sequencing with regulatory annotations and independently modulated gene modules, reducing technical heterogeneity while sampling a wide environmental range [5–7]. Such data distinguish two related properties: abundance, which describes where a gene is typically expressed, and constraint, which describes how broadly it varies around that typical level. A gene can be abundant yet flexible, or moderately expressed yet tightly constrained.",
    "Recent work independently showed that essential E. coli genes have reduced mean-controlled transcriptional variability under environmental and mutational perturbations [35]. Subsequent work further showed that gene-to-gene transcriptional variability is partly shared across environmental and genetic perturbations and is structured by global transcriptional regulators [36]. We therefore treat reduced variability itself as prior evidence rather than claiming it as a wholly new phenomenon. Our contribution is to test robust local and extreme-range metrics across platforms and species, connect RNA constraint to growth transitions and proteins, and determine when those observational metrics do or do not predict graded perturbation fitness.",
    "A narrow observed expression range is biologically suggestive but is not itself a tolerance interval. Cells in a transcriptome compendium have already survived the sampled conditions, whereas a dosage-tolerance window requires controlled perturbation. CRISPR interference (CRISPRi) provides graded or inducible repression without deleting essential genes [10–13]. However, CRISPRi phenotypes depend on guide activity, target position, operon polarity, measurement time, and growth conditions. Consequently, observational expression-variability metrics may be associated with perturbation sensitivity in some designs without defining a universal dosage threshold.",
    "Here we asked three questions. First, do essential E. coli genes occupy a narrower observed expression space than nonessential genes after accounting for mean abundance? Second, does that pattern reproduce across essentiality definitions, growth-stage transitions, protein abundance, and strain backgrounds? Third, do observational expression-variability metrics add predictive information for CRISPRi fitness loss, and if the answer differs between experiments, can guide and operon context help explain the difference? We found a robust multiscale constraint signal and a strongly perturbation-dependent relationship with fitness, supporting observed expression variability as a biological feature while rejecting its interpretation as a universal dosage-tolerance window."
    ]
    for x in intro: add_para(doc,x)

    add_heading(doc,'Results',1)
    add_heading(doc,'A single-protocol compendium and conservative labels define the analysis space',2)
    for x in [
    "We analyzed 584 quality-controlled wild-type MG1655 transcriptomes from PRECISE, representing 288 unique condition vectors and 32 projects. Biological replicates were collapsed by the median after quality control; the median within-condition replicate correlation was 0.989 (S1 Fig). We used the uncentered log2-transformed TPM matrix because project-centered expression values cannot support comparisons of absolute median expression.",
    "Essentiality labels were constructed from two independent classifications in the Goodall TraDIS study. A gene was designated core essential only when it was classified as essential in both the initial transposon library and LB outgrowth; it was high-confidence nonessential only when both classifications agreed on nonessentiality. This conservative intersection yielded 325 core-essential and 3,401 high-confidence nonessential genes; uncertain and discordant genes were excluded from primary group comparisons (Fig 1A; Table 1)."
    ]: add_para(doc,x)
    add_table(doc,['Evidence layer','Dataset or analysis','Contribution'],[
        ['Primary transcriptome','PRECISE-MG1655; 584 samples, 288 conditions','Gene-level expression constraint'],
        ['Primary labels','Goodall TraDIS intersection','325 essential; 3,401 nonessential'],
        ['External compendia','E. coli M3D; B. subtilis GSE27219','Platform and cross-species validation'],
        ['Physiological transition','GSE226643; 3 nutrients × 6 times × 2 replicates','3 h to 24 h expression amplitude'],
        ['Protein-level replication','Schmidt et al.; 22 conditions','Protein MAD and observed range'],
        ['Perturbation validation','Hawkins and Silvis CRISPRi','Fitness-loss prediction and heterogeneity'],
        ['Mechanistic context','PaxDb, Complex Portal, TRN, iModulons, turnover','Abundance, complexes, regulation, conservation'],
    ])

    add_heading(doc,'Essential genes show lower cross-condition variability after abundance adjustment',2)
    for x in [
    "Core-essential genes were substantially more highly expressed than nonessential genes (median difference 2.903 log2[TPM+1], P=1.29×10−85). They nevertheless varied less across conditions. The median absolute deviation (MAD) was lower by 0.090 (P=3.91×10−24), and the observed cross-condition expression range (OCER; 95th minus 5th percentile) was narrower by 0.452 log2 units (P=1.30×10−19; Fig 1B–C). Similar conclusions were obtained with the interquartile range and a 90th–10th percentile range (S3 Fig).",
    "Because abundance and variability were nonlinearly related, we fitted a spline model of log(1+variability) against median expression and treated its residual as abundance-adjusted constraint. Essential genes retained lower adjusted MAD (median difference −0.073, 95% bootstrap interval −0.084 to −0.063, P=8.02×10−39) and adjusted OCER (−0.169, interval −0.199 to −0.136, P=2.13×10−36; Fig 1D–E). In cluster-robust multivariable models additionally controlling gene length, ribosomal annotation, COG category, and operon dependence, the essential-gene coefficients were −0.081 for adjusted MAD (P=3.40×10−28) and −0.197 for adjusted OCER (P=1.69×10−30)."
    ]: add_para(doc,x)
    add_table(doc,['Outcome','Essential median','Nonessential median','Difference','P value'],[
        ['Median expression','7.826','4.923','+2.903','1.29×10−85'],
        ['MAD','0.336','0.426','−0.090','3.91×10−24'],
        ['OCER','2.131','2.583','−0.452','1.30×10−19'],
        ['Adjusted MAD','−0.109','−0.035','−0.073','8.02×10−39'],
        ['Adjusted OCER','−0.225','−0.056','−0.169','2.13×10−36'],
    ])

    add_heading(doc,'The constraint signal is robust to expression matching, study dependence, and label choice',2)
    for x in [
    "In 500 repeated expression-matching analyses, the essential–nonessential difference was negative in every repeat for both adjusted metrics. Median matched differences were −0.092 for adjusted MAD and −0.231 for adjusted OCER. Removing one PRECISE project at a time also preserved the direction in all 32 omissions: the raw MAD difference ranged from −0.093 to −0.079 and the raw OCER difference from −0.536 to −0.383 (Fig 2A–B).",
    "We next preserved dependency structure more directly. A project–condition hierarchical bootstrap produced a median adjusted-MAD difference of −0.085 (95% interval −0.114 to −0.062) and adjusted-OCER difference of −0.198 (−0.262 to −0.141), with 100% of bootstrap effects below zero. A covariate-stratified label-permutation test within 113 jointly defined strata gave standardized departures of −6.35 and −4.77, respectively; both empirical two-sided P values were 4.998×10−4, the minimum attainable with 2,000 permutations (Fig 2D).",
    "Independent essentiality definitions reproduced the result (Fig 2C). Adjusted-MAD differences ranged from −0.071 using a TraDIS call set to −0.115 using the essentiality-category annotation carried in the Silvis supplementary CRISPRi-library sheet, while adjusted-OCER differences ranged from −0.160 to −0.439. This latter annotation is reported as a curated-label sensitivity analysis, not as a new experimental essentiality call. Excluding ribosomal genes strengthened rather than removed the primary effects. These analyses argue against a signal created solely by the Goodall intersection, a single PRECISE project, ribosomal genes, or mean-expression imbalance."
    ]: add_para(doc,x)

    add_heading(doc,'Independent platform and cross-species analyses reveal metric-dependent replication',2)
    for x in [
    "We next applied the complete gene-level workflow to two external compendia that were not used to build PRECISE. M3D Build 6 provided 466 averaged E. coli Affymetrix experiments for 4,297 gene probes [32]. Among 324 mapped core-essential and 3,343 high-confidence nonessential genes, adjusted MAD was weakly lower for essential genes (Cliff's delta −0.094; P=0.0053), but adjusted OCER did not differ (delta −0.025; P=0.451; S8 Fig). After excluding 215 experiments carrying an explicit genetic-perturbation annotation, neither adjusted metric differed in the remaining 251 experiments (MAD P=0.587; OCER P=0.819). Excluding ribosomal genes from the full compendium strengthened the adjusted-MAD result (P=3.08×10−5) and produced a small adjusted-OCER difference (P=0.0126). Thus, M3D gave partial rather than complete replication, with typical variability more stable across analysis choices than the extreme-range metric.",
    "For cross-species validation, we reanalyzed 269 Bacillus subtilis profiles from GSE27219 [33]. Technical replicates were collapsed by the 102 unique biological-condition descriptions recorded in GEO. We report the historical SubtiWiki-annotation analysis only as context because absence from that annotation is not experimental evidence of nonessentiality. The primary cross-species sensitivity comparison instead used the viable BKE genome-scale deletion collection [4]: 228 SubtiWiki-essential genes absent from BKE were compared with 3,878 BKE-deletable genes, excluding discordant genes. The strict comparison retained lower adjusted MAD (median difference −0.056; Cliff's delta −0.281; P=8.60×10−13) and adjusted OCER (−0.104; delta −0.231; P=4.04×10−9). This result is consistent with a bacterial tendency, but the M3D result shows that neither metric is invariant to platform or experimental composition."
    ]: add_para(doc,x)
    add_para(doc,"We then separated group replication from gene-level reproducibility. Across 4,090 genes shared by PRECISE and M3D, adjusted MAD and OCER rankings correlated at ρ=0.440 and 0.565, respectively (both FDR<2.2×10−193; S10 Fig); results were similar after removing the 215 explicitly genetically perturbed M3D experiments (ρ=0.425 and 0.552). The most constrained deciles overlapped 2.59-fold and 2.10-fold more than random expectation. Using DIAMOND reciprocal best hits with ≥25% identity and ≥50% coverage in both proteins yielded 844 E. coli–B. subtilis pairs. Cross-species rank correlations were 0.351 for adjusted MAD and 0.375 for adjusted OCER, and top-decile overlaps were 1.99-fold and 1.64-fold above random expectation. Thus, M3D's null essential-versus-nonessential OCER contrast did not imply that gene-level constraint rankings were random.")
    add_para(doc,"A structured M3D failure-mode analysis identified measurement and sampling differences rather than a single removable batch. The median within-condition 95th–5th percentile gene-expression span was 8.91 log units in PRECISE and 5.06 in M3D, while the lower-tail-to-IQR ratio was 0.493 and 0.805, consistent with greater microarray range compression (S9 Fig). The first two separately fitted condition-space principal components explained 29.6% of PRECISE and 31.8% of M3D variation, and M3D contained 215 explicitly annotated genetic perturbations. Removing those experiments did not recover the group effect, indicating that platform scale and condition composition jointly limit direct effect-size portability.")
    add_para(doc,"Split-half analysis showed that weak M3D group replication was not explained by unstable gene rankings. Across 250 random condition splits, Spearman–Brown reliabilities for adjusted MAD and OCER were 0.973 and 0.980 in complete M3D, 0.954 and 0.963 in the 251-experiment subset, and 0.965 and 0.968 in PRECISE (S12 Fig). Correcting PRECISE–M3D rank correlations for this attenuation changed ρ only from 0.440 to 0.455 for adjusted MAD and from 0.565 to 0.580 for adjusted OCER. Moreover, in 1,000 PRECISE resamples restricted to the same 251-condition count, the essential-gene effect remained negative in every draw (median −0.073 for adjusted MAD and −0.165 for adjusted OCER). Condition count and random measurement error therefore do not explain the M3D group discrepancy; platform scale and the biological composition of sampled experiments remain the supported interpretation.")

    add_heading(doc,'Constraint reproduces during growth transitions, at the protein level, and across strains',2)
    for x in [
    "A dedicated time course sampled 3, 4, 6, 8, 12, and 24 h under carbon, nitrogen, and sulfur limitation [8]. We defined transition amplitude as the absolute expression change from 3 to 24 h, then adjusted for the median expression within each nutrient series. The essential-gene coefficient across repeated nutrient series was −0.075 (P=2.53×10−4). The median adjusted amplitude difference was −0.094 during nitrogen limitation and −0.122 during sulfur limitation; the carbon-limitation estimate was smaller (−0.030) but in the same direction (Fig 3A; S2 Fig).",
    "In the Schmidt quantitative proteome [9], 2,283 proteins were mapped across 22 conditions. Essential proteins had lower abundance-adjusted protein MAD (difference −0.021, P=0.00115) and OCER (−0.061, P=1.30×10−4). RNA and protein constraints were concordant across genes (Spearman ρ=0.299 for adjusted MAD and 0.373 for adjusted OCER; Fig 3B–C).",
    "A separate PRECISE278 resource enabled strain-specific analysis. Both MG1655 (234 samples) and BW25113 (44 samples) showed lower adjusted variability among essential genes. Gene-level constraint values were strongly concordant between strains (ρ=0.773 for adjusted MAD and 0.841 for adjusted OCER; Fig 3D). Growth-rate/project adjustment and replication-origin distance did not explain the essentiality coefficient: essential-gene coefficients remained −0.114 for adjusted MAD and −0.271 for adjusted OCER in models including these features."
    ]: add_para(doc,x)

    add_heading(doc,'Abundance, complexes, conservation, and post-transcriptional control contextualize constraint',2)
    for x in [
    "Essential genes encoded substantially more abundant proteins in PaxDb (median log10 ppm 2.408 versus 1.029; P=1.70×10−60). They were enriched in curated multiprotein complexes (42.2% versus 16.1%; odds ratio 3.79, P=8.77×10−26) and in the pangenome core (91.4% versus 50.9%; odds ratio 10.25, P=6.09×10−52; Fig 4A–B). After including abundance, complex membership, conservation, regulator count, operon size, and other mechanism variables, the essentiality effect remained −0.072 for adjusted MAD (P=4.09×10−26) and −0.168 for adjusted OCER (P=4.50×10−32). Thus, these features contextualized but did not absorb the constraint signal.",
    "Post-transcriptional measurements revealed layer-specific organization. Essential genes had shorter median mRNA half-lives (difference −0.218 min), higher median translation efficiency (+0.172), and markedly lower abundance-adjusted translation-efficiency MAD (−0.121; P=5.43×10−57). Protein half-life medians and variability were higher among essential genes, indicating that constraint at one molecular layer need not imply uniformly lower variability at every downstream layer (Fig 4C).",
    "Essential genes also occupied more connected regulatory and integrated-network positions: median transcriptional indegree was 2 versus 1, integrated degree 3 versus 2, and approximate betweenness 7.42 versus 0. Complexes containing essential subunits showed lower median pairwise RNA coexpression but lower protein-per-stoichiometric-unit dispersion. This combination suggests that essential complexes may tolerate transcriptional remodeling while maintaining tighter protein stoichiometry (Fig 4D; S4 Fig)."
    ]: add_para(doc,x)
    add_para(doc,"Targeted mechanism tests refined this interpretation (S14 Fig). Each of 685 complex-member genes was matched without replacement to the nearest available noncomplex gene with the same essentiality label and COG while balancing RNA abundance, protein abundance, gene length, regulator count, and operon size. Complex membership did not explain lower RNA variability: matched complex members instead had higher adjusted MAD (paired difference 0.026) and OCER (0.067), with the same direction among core-essential genes. At the complex level, however, protein-per-stoichiometric-unit dispersion decreased as the fraction of core-essential subunits increased (Spearman ρ=−0.273, P=5.26×10−5; multivariable standardized coefficient −0.124, P=6.66×10−6). Descriptive product-of-coefficients analyses found only small, directionally inconsistent indirect associations through protein abundance, complex membership, and pangenome-core status. These noncausal results support protein stoichiometry as context while rejecting simple complex membership as a sufficient explanation for transcript-level constraint.")

    add_heading(doc,'The relationship between observed expression variability and CRISPRi fitness is perturbation dependent',2)
    for x in [
    "We compared two independent CRISPRi designs. In the Silvis pooled-growth data, induced fitness loss was defined as 1 minus induced relative fitness and mapped to 454 genes. Adjusted MAD correlated with loss at ρ=−0.465 (P=9.40×10−26), and adjusted OCER at ρ=−0.473 (P=1.18×10−26). Thus, genes that varied less naturally tended to lose more fitness after induction in this assay.",
    "The complete Hawkins mismatch-CRISPRi endpoint included 295 genes after guide-count and efficacy-span thresholds. Here, adjusted MAD (ρ=−0.030, P=0.611) and adjusted OCER (ρ=−0.071, P=0.225) were not associated with strong-guide loss. The two assays nevertheless agreed on the broad ranking of perturbation loss among 270 shared genes (ρ=0.518, P=6.08×10−20; Fig 5A–B). Therefore, the disagreement concerned how observed expression-variability metrics mapped onto perturbation loss, not whether the two studies measured entirely unrelated biology.",
    "For a direct paired comparison, we restricted analysis to the 270 genes shared by both assays and resampled 185 curated operon clusters with replacement. The Silvis-minus-Hawkins adjusted-MAD correlation difference was −0.148 (95% bootstrap interval −0.280 to −0.006), whereas the adjusted-OCER difference was −0.093 (−0.215 to 0.049; Fig 5C). We therefore show the two studies separately; random-effects summaries and I2 values are retained in S1 Data only as descriptive heterogeneity diagnostics. In nonribosomal Hawkins genes, negative marginal constraint correlations emerged, but grouped prediction did not improve, so we did not treat that subset as a successful replication.",
    "To examine assay context directly, we modeled 24,149 Hawkins guides targeting 317 genes with a gene random intercept. Median expression predicted stronger loss (coefficient 0.070, P=3.92×10−17), whereas adjusted MAD and OCER were nonsignificant after guide variables were included. Targeting a gene with a downstream core-essential gene in the same operon increased apparent loss (0.118, P=1.02×10−9). Mismatch count, PAM, guide-family retention, and offset position also contributed (Fig 5D). These results support guide efficacy and operon polarity as plausible sources of assay-specific mapping between natural expression and measured fitness."
    ]: add_para(doc,x)
    add_para(doc,"We therefore conducted an operon-architecture sensitivity analysis (S13 Fig). Among 151 genes that were singletons or terminal genes in their curated operon, a composite constraint score correlated positively with strong-guide loss (ρ=0.293, FDR=8.21×10−4), slope sensitivity (ρ=0.306, FDR=4.64×10−4), and loss-curve area (ρ=0.213, FDR=0.0147). In contrast, among 101 genes with a downstream core-essential gene, correlations reversed (ρ=−0.368 to −0.306). A weighted interaction model confirmed a constraint-by-operon-risk interaction for strong-guide loss (coefficient −0.084, FDR=0.028) and slope sensitivity (−0.115, FDR=0.0138). Restricting to 273 high-quality, inverse-variance-weighted guide endpoints did not restore the complete-dataset association. These patterns are consistent with a contribution from operon polarity, rather than guide quality alone, to otherwise cancelling Hawkins associations; they do not convert the full Hawkins dataset into a universal validation.")

    add_heading(doc,'Constraint features add grouped predictive information without defining a tolerance window',2)
    for x in [
    "We used operon-grouped cross-validation so that genes from the same operon could not be split between training and test sets. For essentiality classification, an expression-only baseline achieved median AUROC 0.880 and AUPRC 0.534. Adding adjusted constraint features increased these to 0.905 and 0.610 and reduced the Brier score from 0.135 to 0.119. A full mechanistic model reached AUROC 0.917, AUPRC 0.623, and Brier 0.109 (Fig 6A–B).",
    "For Silvis fitness loss, the primary comparison held a strict 419-gene set fixed and compared expression plus essentiality with the same baseline plus constraint features. Across 200 operon-grouped splits, median held-out Spearman correlation increased from 0.693 to 0.724; the descriptive median increment was 0.030 and 92.5% of paired splits improved. In one 10-fold operon-grouped out-of-fold prediction per gene, the increment was 0.039 (operon-cluster bootstrap 95% interval 0.015 to 0.066; Fig 6C–D). The median RMSE reduction was small and mean absolute error did not improve. In the primary two-dataset prediction comparison, constraint features improved Silvis R2 by a median 0.072 but changed Hawkins R2 by −0.009. Predictive value was therefore modest and endpoint dependent (Table 3)."
    ]: add_para(doc,x)
    add_para(doc,"Because Silvis contains more essential than nonessential targets, we repeated prediction on one fixed set of 419 genes with unambiguous labels and explicitly decomposed the baseline (S11 Fig). For every split, abundance adjustment was fitted on training genes only. Median held-out Spearman correlations were 0.322 for expression alone, 0.693 for expression plus essentiality, 0.588 for expression plus constraint, and 0.724 for expression plus essentiality plus constraint. Relative to expression plus essentiality on identical splits, adding constraint improved Spearman correlation by a descriptive median 0.030 in 92.5% of 200 overlapping splits. In one 10-fold operon-grouped out-of-fold prediction per gene, the Spearman increment was 0.039 (operon-cluster bootstrap 95% interval 0.015 to 0.066). The median RMSE reduction was small (0.0014), and mean absolute error did not improve. Constraint therefore added modest distributed rank information beyond essentiality.")
    add_para(doc,"Cross-fitted residual and top-ranking analyses further bounded this gain (S13 Fig). Across 200 held-out operon-grouped tests, the residual from an expression-plus-essentiality baseline correlated positively with the fold-fitted composite constraint score in 91.5% of splits (median ρ=0.141). One 10-fold out-of-fold prediction per gene gave ρ=0.147 (operon-cluster bootstrap 95% interval 0.048 to 0.242). However, adding constraint did not improve top-10% precision and slightly reduced top-10% normalized discounted cumulative gain; top-20% precision gains were not consistent. Constraint therefore contributes distributed rank information across the response range, not a demonstrably better extreme-hit selector.")
    add_table(doc,['Task','Model','Primary metric','Median performance','Interpretation'],[
        ['Essentiality','Expression baseline','AUROC / AUPRC','0.880 / 0.534','Abundance is informative'],
        ['Essentiality','+ constraint','AUROC / AUPRC','0.905 / 0.610','Constraint adds grouped information'],
        ['Essentiality','Full mechanism','AUROC / AUPRC','0.917 / 0.623','Modest additional gain'],
        ['Silvis strict baseline','Expression + essentiality','Spearman ρ','0.693','Primary baseline on fixed 419-gene set'],
        ['Silvis strict baseline','+ constraint','Spearman ρ','0.724','Modest OOF Δρ=0.039; 95% interval 0.015 to 0.066'],
        ['Hawkins fitness','Full − baseline','ΔR²','−0.009','No predictive gain'],
    ])

    add_heading(doc,'Discussion',1)
    for x in [
    "Across a broad single-protocol expression compendium, E. coli core-essential genes occupied a narrower observed expression space than high-confidence nonessential genes. The effect survived nonlinear abundance adjustment, expression matching, multivariable control, hierarchical resampling, covariate-stratified label permutation, independent labels, growth-stage analysis, a condition-dependent proteome, and cross-strain replication. These convergent tests support expression constraint as a reproducible property of essential genes rather than a by-product of their high abundance.",
    "External validation sharpened rather than simply strengthened this conclusion. A strict B. subtilis BKE deletion-library sensitivity comparison retained both adjusted group effects, whereas M3D reproduced only a weak adjusted-MAD effect in the full compendium and neither metric in the subset without annotated genetic perturbations. PRECISE–M3D and cross-species gene-level rank correlations were positive, but this does not make the group contrast portable across platforms. Together with prior evidence for lower mean-controlled variability of essential E. coli genes [35], these results support observed local variability as a useful descriptive feature. We therefore avoid describing either MAD or OCER as universally conserved.",
    "The word observed is critical. MAD and OCER summarize expression states represented among viable, sampled conditions. They do not locate the lower or upper expression boundary at which a gene becomes deleterious. A narrow OCER can reflect selection, regulatory architecture, limited environmental sampling, measurement scale, or combinations of these factors. The direct benchmark against Tsuru et al.'s published DMenv metric shows substantial metric concordance, and confirms that mean-controlled variability itself is prior work rather than the novelty claimed here. Our CRISPRi comparison demonstrates why the distinction matters: the same observational metrics were associated with Silvis induced fitness loss but not with the complete Hawkins mismatch-gradient endpoint.",
    "The assay contrast is biologically informative but metric dependent. Hawkins and Silvis loss values agreed moderately among shared genes, yet the paired shared-gene analysis supported a more negative adjusted-MAD association in Silvis while the adjusted-OCER contrast was imprecise. Guide-level modeling showed large contributions from predicted activity, mismatch count, PAM class, and downstream essential genes in operons. In bacteria, CRISPRi can repress downstream transcription, and different assays can weight acute repression, pooled competition, guide families, and growth phases differently. Two-study heterogeneity is therefore treated as assay inconsistency to explain, not as a pooled-effect headline. The Hawkins sensitivity analysis makes this interpretation more concrete: operon-safe targets showed the expected relationship, whereas genes whose repression could extend into downstream essential loci showed a reversed relationship and a significant interaction. Guide-quality restriction alone did not recover the complete-dataset association, so assay disagreement cannot be dismissed as generic measurement noise.",
    "Mechanistic analyses suggest several reasons that essential genes may be constrained. Their proteins are more abundant, more often members of curated complexes, more conserved across the pangenome, and more central in integrated networks. Translation-efficiency variability was particularly restricted. At the same time, essential-containing complexes showed lower RNA coexpression but tighter protein stoichiometric dispersion, implying that post-transcriptional buffering may allow transcript remodeling while preserving assembly ratios. Strict gene matching showed that complex membership itself did not produce lower transcript variability, while complex-level stoichiometric imbalance decreased with the fraction of essential subunits. Descriptive mediation paths were small and directionally inconsistent. These associations do not prove a single causal mechanism, but they distinguish protein stoichiometry from simple annotation enrichment and narrow experimentally testable hypotheses.",
    "This study has limitations. The primary compendium is broad but not exhaustive, and condition coverage is not uniform. Essentiality is conditional, although our conservative labels and independent validations reduce dependence on one definition. Residualization removes the average abundance–variability relationship but cannot remove every unmeasured confounder. Public CRISPRi datasets differ in strains, media, guides, repression dynamics, and outcome definitions. Protein and turnover datasets have incomplete gene coverage and different experimental contexts. Finally, prediction performance does not establish causality.",
    "A decisive next step would be a standardized multi-guide experiment that measures expression, protein abundance, and fitness across matched repression levels for the same genes and medium, with operon-aware guide placement. Until such data are available, expression constraint should be used as an interpretable feature for prioritization and hypothesis generation, not labeled as a true dosage window. Within that boundary, our results connect observational physiology to perturbation response and provide a reproducible framework for studying how essential cellular functions limit gene-expression freedom."
    ]: add_para(doc,x)

    add_heading(doc,'Materials and Methods',1)
    add_heading(doc,'Study design and terminology',2)
    add_para(doc,"The study was a secondary analysis of publicly available bacterial transcriptomic, proteomic, genetic, and CRISPRi datasets. 'Expression constraint' denotes low variability across observed physiological states. It does not denote a causal tolerance interval. Primary analyses were performed at the gene level using E. coli K-12 locus tags as the stable identifier.")
    add_heading(doc,'Expression compendium and preprocessing',2)
    add_para(doc,"PRECISE-MG1655 expression and metadata were obtained from the PRECISE-1K release [5]. We selected 584 final-quality-control wild-type MG1655 samples and extracted the corresponding uncentered log2(TPM+1) values using the quality-control identifiers. The project-centered final matrix was used only to identify accepted samples, not to compare absolute expression. Replicate samples sharing the same full condition name were collapsed by gene-wise median, yielding 288 condition vectors. Genes were mapped by b-number to gene symbol, product, COG, ribosomal annotation, length, and curated operon. The source catch-all operon category was replaced by gene-specific singleton groups to avoid false dependence among dispersed loci.")
    add_heading(doc,'Independent platform and cross-species compendia',2)
    add_para(doc,"M3D Build 6 averaged Affymetrix data were downloaded from the M3D archive [32]. The gene-only matrix contained 466 averaged experiments and 4,297 probes; probe descriptions mapped values to E. coli b-numbers. We analyzed the complete matrix and a metadata-defined sensitivity subset excluding all 215 experiments with an explicit perturbation feature (over-expression, knockout, mutation, replacement, or combinations), leaving 251 experiments. Adjustment models were refitted separately in each matrix.")
    add_para(doc,"The B. subtilis GSE27219 series matrix contained 269 normalized log2 profiles [33]. Numeric platform identifiers were mapped through GPL13149 to BSU locus tags, and profiles sharing the same explicit GEO condition description were collapsed by median, yielding 102 unique descriptions. We treated the historical SubtiWiki comparison as annotation context only. For the primary BKE sensitivity comparison, the essential stratum comprised mapped SubtiWiki SW 6.1 genes absent from the BKE viable-deletion collection, and the nonessential stratum comprised mapped BKE-deletable genes absent from SW 6.1. Genes appearing in both sources were excluded as discordant. This yielded 228 and 3,878 genes, respectively [4,34]. The same MAD, OCER, spline-ridge abundance adjustment, group comparison, bootstrap, and ribosomal-exclusion procedures were refitted within this species.")
    add_heading(doc,'Platform-discrepancy and gene-level reproducibility analyses',2)
    add_para(doc,"For each PRECISE or M3D condition, we calculated the 95th–5th percentile spread across genes and a lower-tail compression proxy, (Q25−Q05)/(Q75−Q25). Principal components were fitted separately within each platform after gene standardization; PCA was used to describe condition-space geometry, not to align measurement scales. Mean–MAD curves were summarized within 20 platform-specific median-expression quantiles. M3D composition was divided using the structured perturbation annotation into 215 explicitly genetically perturbed and 251 other experiments.")
    add_para(doc,"Measurement reliability was quantified in 250 random split halves per platform. MAD, OCER, and their abundance-adjusted residuals were recomputed independently in each half; rank correlations were corrected to full-length reliability with rSB=2rhalf/(1+rhalf). Observed PRECISE–M3D correlations were divided by the square root of the two median reliabilities to estimate attenuation-corrected rank agreement. To isolate condition count, 251 of 288 PRECISE conditions were sampled without replacement 1,000 times, metrics and abundance adjustments were refitted in each draw, and essential–nonessential median differences and Cliff's delta were recalculated.")
    add_para(doc,"Gene-level reproducibility used Spearman correlation and overlap of the lowest adjusted-MAD or adjusted-OCER deciles. Overlap enrichment was observed overlap divided by the hypergeometric random expectation. For cross-species comparison, the E. coli K-12 UniProt proteome and B. subtilis 168 RefSeq assembly GCF_000009045.1 were aligned bidirectionally with DIAMOND 2.1.9 [21]. We retained reciprocal best hits with E≤10−5, ≥25% amino-acid identity, and ≥50% query and subject coverage. All 844 retained pairs were analyzed; no pair was selected on the basis of expression correlation.")
    add_heading(doc,'Essentiality labels',2)
    add_para(doc,"Goodall supplementary Tables S1 and S4 were mapped by gene symbol [1]. Core-essential genes were essential in both the transposon library and LB-outgrowth classifications. High-confidence nonessential genes were nonessential in both. Discordant, unclear, or unmapped genes were labeled uncertain and omitted from primary group tests. Independent validations used TraDIS, Keio, and PEC W3110 [2–4], and the essentiality-category annotation in the Silvis supplementary CRISPRi-library sheet [11].")
    add_heading(doc,'Expression-constraint metrics',2)
    add_para(doc,'For gene g in condition c, xgc was the median replicate log2(TPM+1) value. Median expression was:')
    add_equation(doc,'m_g = median_c(x_gc)',1)
    add_para(doc,'Robust cross-condition variability was the median absolute deviation:')
    add_equation(doc,'MAD_g = median_c |x_gc − m_g|',2)
    add_para(doc,'The observed cross-condition expression range was:')
    add_equation(doc,'OCER_g = Q_0.95(x_g) − Q_0.05(x_g)',3)
    add_para(doc,'We also calculated the interquartile range and Q0.90−Q0.10 range as sensitivity metrics. Lower values indicate a narrower observed expression space; no metric was interpreted as an experimental tolerance boundary.')
    add_heading(doc,'Adjustment for mean expression',2)
    add_para(doc,"For each variability outcome v, we fitted log(1+v) as a nonlinear function of median expression using a cubic SplineTransformer (8 knots, degree 3, no bias), standardized basis terms, and RidgeCV over 81 logarithmically spaced alphas from 10−4 to 10^4 [22]. The adjusted metric was the residual:")
    add_equation(doc,'AdjustedConstraint_g = log(1 + v_g) − f̂(m_g)',4)
    add_para(doc,"Negative residuals indicate less variability than expected for a gene's abundance. Sensitivity analyses used 20-bin expression matching and models that additionally included log gene length, ribosomal status, COG, and operon-clustered robust standard errors.")
    add_heading(doc,'Group comparison and dependence-aware inference',2)
    add_para(doc,"Primary two-group comparisons used two-sided Mann–Whitney tests, median differences, Cliff's delta [24], and 3,000 nonparametric bootstrap replicates [25]. We repeated expression matching 500 times, omitted each of 32 PRECISE projects in turn, and performed 500 project–condition hierarchical bootstraps. The covariate-stratified label-permutation test used 2,000 label permutations within 113 nonempty strata. Strata were the cross-classification of 30 fitted-propensity-score bins (the score used median RNA expression, protein abundance, gene length, regulator degree, operon size, COG category, complex membership, and pangenome-core status) with complex membership and pangenome-core status; the full strata-definition table is supplied in S1 Data. Multiple related tests were adjusted using Benjamini–Hochberg false-discovery control [23].")
    add_heading(doc,'Growth-transition analysis',2)
    add_para(doc,"GSE226643 comprised carbon limitation, nitrogen limitation, and sulfur limitation sampled at 3, 4, 6, 8, 12, and 24 h with two replicates per time point [8]. Replicates were collapsed by median. For each nutrient series, amplitude was |xg,24h−xg,3h| and was residualized against the series-specific median expression. A repeated model included essentiality, nutrient, their interaction, and ribosomal status with gene-clustered standard errors.")
    add_heading(doc,'Protein, complex, conservation, and network analyses',2)
    add_para(doc,"Condition-dependent protein constraints were calculated from the Schmidt 22-condition quantitative proteome [9] using the same MAD, OCER, and abundance-adjustment logic. Baseline protein abundance was mapped from the downloaded PaxDb 6.1 integrated E. coli file and cited to the current PaxDb v6.0 release paper [14]. Curated Escherichia coli multiprotein complexes and stoichiometry were obtained from Complex Portal [15]. Transcriptional-regulatory edges and iModulon annotations were obtained from the PRECISE release and associated resources [7,16,17]. Pangenome classes were taken from PRECISE. mRNA half-lives, translation efficiencies, and protein turnover were mapped from Moffitt, Morgan, and Gupta datasets [18–20]. Network degree, PageRank, and approximate betweenness were calculated on an integrated gene-dependency graph.")
    add_para(doc,"For matched complex analysis, every labeled complex-member gene was greedily paired without replacement to the nearest available noncomplex gene with the same essentiality class and COG when possible. Standardized matching variables were median RNA expression, log gene length, log protein abundance, regulator count, and curated operon size; missing continuous values were imputed within essentiality class. Paired differences used Wilcoxon tests and 2,000 matched-pair bootstraps. Complex-level stoichiometric imbalance was the standard deviation of log10 protein abundance divided by annotated stoichiometric units among mapped subunits. Its association with the core-essential fraction was tested by Spearman correlation and an HC3 regression controlling complex size, median protein abundance, and member RNA-constraint summaries.")
    add_para(doc,"Descriptive statistical mediation used standardized product-of-coefficients models for protein abundance, complex membership, and pangenome-core status. Mediator and outcome models controlled median RNA abundance, log gene length, ribosomal annotation, and COG; 2,000 gene bootstraps formed intervals for paths a and b, the indirect product ab, the direct coefficient, and the total coefficient. Binary mediators were treated with transparent linear-probability models. Because observational mediator assumptions cannot be established, these estimates are labeled noncausal and are used only to quantify whether annotated mechanisms statistically absorb the essentiality association.")
    add_heading(doc,'CRISPRi endpoints',2)
    add_para(doc,"For Silvis, gene-level induced loss was 1 minus the median induced relative fitness across mapped spacers [11]. For Hawkins, guides were restricted to Escherichia coli locus tags, nonmissing observed fitness and activity proxy, and retained guide families [10]. A gene endpoint required at least 20 guides, at least three weak guides (activity ≤0.30), at least three strong guides (activity ≥0.80), and activity span ≥0.50. Strong-guide loss was the median weak-guide fitness minus median strong-guide fitness. Sensitivity endpoints used the negative fitness–activity slope and area under the loss curve.")
    add_heading(doc,'CRISPRi heterogeneity and guide-level modeling',2)
    add_para(doc,"Spearman associations were calculated for complete datasets and defined sensitivity subsets. We report study-specific correlations with Fisher-z confidence intervals. For direct assay comparison, we used only shared genes and resampled curated operon clusters with replacement, calculating the paired Silvis-minus-Hawkins correlation difference in each replicate. This preserves the shared predictor, paired outcomes, and gene dependence; percentile 95% intervals summarize the contrast. Two-study random-effects correlations are retained only as supplementary heterogeneity diagnostics (Q and I2), not as pooled-effect estimates. The Hawkins guide-level linear mixed model used a gene random intercept and fixed effects for adjusted constraints, median expression, mismatch count, normalized offset, PAM, family retention, operon-relative position, and the presence of downstream core-essential genes. A sensitivity model additionally included predicted guide activity.")
    add_para(doc,"A strict operon-safe Hawkins target was either a curated singleton or the terminal gene in its operon; operon risk meant at least one downstream core-essential gene. High-quality weighted endpoints retained family-supported guides with predicted activity in [0,1] and fitness standard deviation ≤0.10, then required at least 20 total, three weak, and three strong guides and an activity span ≥0.50. Weak and strong fitness means and activity slopes were inverse-variance weighted. Sensitivity-subset correlations were FDR-adjusted together. Gene-level weighted regressions included constraint, operon risk, their interaction, median expression, guide count, and activity span with HC3 uncertainty.")
    add_heading(doc,'Grouped prediction',2)
    add_para(doc,"All predictive analyses grouped genes by curated operon. Essentiality classification used 10 repeats of five-fold stratified grouped validation with regularized logistic regression. The baseline included median expression and standard gene covariates; the constraint model added adjusted MAD and OCER; the full model added mechanism features. We reported AUROC, area under the precision–recall curve, Brier score, and Matthews correlation coefficient. CRISPRi regression used grouped train–test splits and ridge models. For each Silvis split, the same 8-knot cubic spline adjustment was fitted only on training genes; prediction used RidgeCV over alphas 10−4 to 10^4 for the main grouped analyses, while the prespecified strict-baseline ridge models used the fixed alpha values recorded in S1 Data. Repeated 200-split summaries are descriptive because splits overlap. Inferential uncertainty for the strict 419-gene comparison and residual association was estimated from one operon-grouped out-of-fold prediction per gene using 2,000 operon-cluster bootstrap resamples. Grouping prevented direct leakage of operon partners between training and test sets.")
    add_para(doc,"For the Silvis residual test, an expression-plus-essentiality ridge model was fit only on each training set and residuals were calculated in the held-out operon groups. Their Spearman correlation with a composite score, defined as the negative mean of standardized adjusted MAD and OCER, tested residual constraint information. A separate 10-fold grouped model generated one out-of-fold residual per gene. Top-10% and top-20% evaluations selected the same number of predicted and observed highest-loss genes in each test set and reported precision, enrichment over random, and normalized discounted cumulative gain. These ranking analyses were paired on the identical 200 splits used for the strict baseline comparison.")
    add_heading(doc,'Software and reproducibility',2)
    add_para(doc,"Analyses used Python, pandas [28], NumPy/SciPy [27], statsmodels, scikit-learn [26], NetworkX [31], Matplotlib [29], and seaborn [30]. Random seeds were fixed at 2026. DIAMOND [21] was used for reciprocal-best-hit cross-species mapping and the separately labeled exploratory human-homology screen. The analysis package records source checksums, processed matrices, model outputs, figure scripts, and a completion audit.")
    add_heading(doc,'Ethics statement',2)
    add_para(doc,'No human participants, identifiable human data, vertebrate animals, or newly collected biological specimens were involved. All analyses used public microbial datasets; institutional ethics approval was not required.')

    add_heading(doc,'Funding',1)
    add_para(doc,'This work was supported by the Guizhou Provincial Basic Research Program (General Program) (Grant No. Qiankehe Foundation-MS [2026] 543) and the Guizhou Provincial Graduate Research Fund Project (Contract No. 2025YJSKYJJ276).')
    add_heading(doc,'Acknowledgments',1); add_para(doc,'The authors thank the creators and curators of the public datasets and knowledge resources used in this study.')
    add_heading(doc,'Author Contributions',1); add_para(doc,'Yuan-Nong Ye: supervision, methodology, validation, and writing—review and editing. Lu-Yao Tian: conceptualization, methodology, software, investigation, formal analysis, visualization, and writing—original draft. Ying Qiu: data curation, validation, formal analysis, visualization, and software. Lu Lei: data curation, validation, formal analysis, visualization, and software. Peng Guo: data curation, validation, formal analysis, visualization, and software. All authors reviewed and approved the final manuscript and accept accountability for the work.')
    add_heading(doc,'Data Availability',1)
    add_para(doc,"All source datasets are publicly available: PRECISE-MG1655 (Zenodo record 15665275 and PRECISE-1K source records), M3D Build 6, GSE27219/GPL13149, the SubtiWiki 2013 category workbook, the BKE viable deletion collection, B. subtilis RefSeq assembly GCF_000009045.1, Goodall essentiality data (PMCID: PMC5821084), GSE226643, Hawkins CRISPRi (PMCID: PMC7704046), Silvis CRISPRi (PMCID: PMC8510551), Schmidt proteome (PXD000498), GSE90056, Complex Portal, PaxDb, and the commit-pinned Tsuru et al. DMenv table. Processed data underlying all figures and tables are provided in S1 Data and in the public reproducibility archive.")
    add_para(doc,'Code and analysis-ready data are available under the MIT License at https://github.com/tianluyao1024/ecoli-expression-constraint and archived at https://doi.org/10.5281/zenodo.22170328. The archive excludes third-party source files that are not licensed for redistribution; the package records their accession identifiers, source URLs, checksums where available, and acquisition code.')
    add_heading(doc,'Competing Interests',1); add_para(doc,'The authors declare no competing interests.')

    add_heading(doc,'References',1)
    refs=[
    'Goodall ECA, Robinson A, Johnston IG, Jabbari S, Turner KA, Cunningham AF, et al. The essential genome of Escherichia coli K-12. mBio. 2018;9:e02096-17. doi:10.1128/mBio.02096-17.',
    'Baba T, Ara T, Hasegawa M, Takai Y, Okumura Y, Baba M, et al. Construction of Escherichia coli K-12 in-frame, single-gene knockout mutants: the Keio collection. Mol Syst Biol. 2006;2:2006.0008. doi:10.1038/msb4100050.',
    'Yamamoto N, Nakahigashi K, Nakamichi T, Yoshino M, Takai Y, Touda Y, et al. Update on the Keio collection of Escherichia coli single-gene deletion mutants. Mol Syst Biol. 2009;5:335. doi:10.1038/msb.2009.92.',
    'Koo BM, Kritikos G, Farelli JD, Todor H, Tong K, Kimsey H, et al. Construction and analysis of two genome-scale deletion libraries for Bacillus subtilis. Cell Syst. 2017;4:291–305.e7. doi:10.1016/j.cels.2016.12.013.',
    'Lamoureux CR, Decker KT, Sastry AV, Rychel K, Gao Y, McConn JL, et al. A multi-scale expression and regulation knowledge base for Escherichia coli. Nucleic Acids Res. 2023;51:10176–10193. doi:10.1093/nar/gkad750.',
    'Sastry AV, Gao Y, Szubin R, Hefner Y, Xu S, Kim D, et al. The Escherichia coli transcriptome mostly consists of independently regulated modules. Nat Commun. 2019;10:5536. doi:10.1038/s41467-019-13483-w.',
    'Rychel K, Decker K, Sastry AV, Phaneuf PV, Poudel S, Palsson BO. iModulonDB: a knowledgebase of microbial transcriptional regulation derived from machine learning. Nucleic Acids Res. 2021;49:D112–D120. doi:10.1093/nar/gkaa810.',
    'Lim HG, Gao Y, Rychel K, Lamoureux C, Lou XA, Palsson BO. Revealing systematic changes in the transcriptome during the transition from exponential growth to stationary phase. mSystems. 2025;10:e01315-24. doi:10.1128/msystems.01315-24.',
    'Schmidt A, Kochanowski K, Vedelaar S, Ahrné E, Volkmer B, Callipo L, et al. The quantitative and condition-dependent Escherichia coli proteome. Nat Biotechnol. 2016;34:104–110. doi:10.1038/nbt.3418.',
    'Hawkins JS, Silvis MR, Koo BM, Peters JM, Osadnik H, Jost M, et al. Mismatch-CRISPRi reveals the co-varying expression-fitness relationships of essential genes in Escherichia coli and Bacillus subtilis. Cell Syst. 2020;11:523–535.e9. doi:10.1016/j.cels.2020.09.009.',
    'Silvis MR, Rajendram M, Shi H, Osadnik H, Gray AN, Cesar S, et al. Morphological and transcriptional responses to CRISPRi knockdown of essential genes in Escherichia coli. mBio. 2021;12:e02561-21. doi:10.1128/mBio.02561-21.',
    'Qi LS, Larson MH, Gilbert LA, Doudna JA, Weissman JS, Arkin AP, et al. Repurposing CRISPR as an RNA-guided platform for sequence-specific control of gene expression. Cell. 2013;152:1173–1183. doi:10.1016/j.cell.2013.02.022.',
    'Peters JM, Colavin A, Shi H, Czarny TL, Larson MH, Wong S, et al. A comprehensive, CRISPR-based functional analysis of essential genes in bacteria. Cell. 2016;165:1493–1506. doi:10.1016/j.cell.2016.05.003.',
    'Huang Q, Szklarczyk D, Oehninger J, von Mering C. PaxDb v6.0: reprocessed, LLM-selected, curated protein abundance data across organisms. Nucleic Acids Res. 2026;54:D427–D439. doi:10.1093/nar/gkaf1066.',
    'Meldal BHM, Perfetto L, Combe C, Lubiana T, Ferreira Cavalcante JV, Bye-A-Jee H, et al. Complex Portal 2022: new curation frontiers. Nucleic Acids Res. 2022;50:D578–D586. doi:10.1093/nar/gkab991.',
    'Gama-Castro S, Salgado H, Santos-Zavaleta A, Ledezma-Tejeida D, Muñiz-Rascado L, García-Sotelo JS, et al. RegulonDB version 9.0: high-level integration of gene regulation, coexpression, motif clustering and beyond. Nucleic Acids Res. 2016;44:D133–D143. doi:10.1093/nar/gkv1156.',
    'Keseler IM, Gama-Castro S, Mackie A, Billington R, Bonavides-Martínez C, Caspi R, et al. The EcoCyc database in 2021. Front Microbiol. 2021;12:711077. doi:10.3389/fmicb.2021.711077.',
    'Moffitt JR, Pandey S, Boettiger AN, Wang S, Zhuang X. Spatial organization shapes the turnover of a bacterial transcriptome. eLife. 2016;5:e13065. doi:10.7554/eLife.13065.',
    'Morgan GJ, Burkhardt DH, Kelly JW, Powers ET. Translation efficiency is maintained at elevated temperature in Escherichia coli. J Biol Chem. 2018;293:777–793. doi:10.1074/jbc.RA117.000284.',
    'Gupta M, Johnson ANT, Cruz ER, Costa EJ, Guest RL, Li SHJ, et al. Global protein turnover quantification in Escherichia coli reveals cytoplasmic recycling under nitrogen limitation. Nat Commun. 2024;15:5890. doi:10.1038/s41467-024-49920-8.',
    'Buchfink B, Reuter K, Drost HG. Sensitive protein alignments at tree-of-life scale using DIAMOND. Nat Methods. 2021;18:366–368. doi:10.1038/s41592-021-01101-x.',
    'Wood SN. Generalized Additive Models: An Introduction with R. 2nd ed. Boca Raton: Chapman and Hall/CRC; 2017.',
    'Benjamini Y, Hochberg Y. Controlling the false discovery rate: a practical and powerful approach to multiple testing. J R Stat Soc Series B. 1995;57:289–300.',
    'Cliff N. Dominance statistics: ordinal analyses to answer ordinal questions. Psychol Bull. 1993;114:494–509. doi:10.1037/0033-2909.114.3.494.',
    'Efron B, Tibshirani RJ. An Introduction to the Bootstrap. New York: Chapman and Hall; 1993.',
    'Pedregosa F, Varoquaux G, Gramfort A, Michel V, Thirion B, Grisel O, et al. Scikit-learn: machine learning in Python. J Mach Learn Res. 2011;12:2825–2830.',
    'Virtanen P, Gommers R, Oliphant TE, Haberland M, Reddy T, Cournapeau D, et al. SciPy 1.0: fundamental algorithms for scientific computing in Python. Nat Methods. 2020;17:261–272. doi:10.1038/s41592-019-0686-2.',
    'McKinney W. Data structures for statistical computing in Python. In: Proceedings of the 9th Python in Science Conference. 2010. pp. 56–61.',
    'Hunter JD. Matplotlib: a 2D graphics environment. Comput Sci Eng. 2007;9:90–95. doi:10.1109/MCSE.2007.55.',
    'Waskom ML. seaborn: statistical data visualization. J Open Source Softw. 2021;6:3021. doi:10.21105/joss.03021.',
    'Hagberg AA, Schult DA, Swart PJ. Exploring network structure, dynamics, and function using NetworkX. In: Proceedings of the 7th Python in Science Conference. 2008. pp. 11–15.',
    'Faith JJ, Driscoll ME, Fusaro VA, Cosgrove EJ, Hayete B, Juhn FS, et al. Many Microbe Microarrays Database: uniformly normalized Affymetrix compendia with structured experimental metadata. Nucleic Acids Res. 2008;36:D866–D870. doi:10.1093/nar/gkm1014.',
    'Nicolas P, Mäder U, Dervyn E, Rochat T, Leduc A, Pigeonneau N, et al. Condition-dependent transcriptome reveals high-level regulatory architecture in Bacillus subtilis. Science. 2012;335:1103–1106. doi:10.1126/science.1206848.',
    'Michna RH, Commichau FM, Tödter D, Zschiedrich CP, Stülke J. SubtiWiki—a database for the model organism Bacillus subtilis that links pathway, interaction and expression information. Nucleic Acids Res. 2014;42:D692–D698. doi:10.1093/nar/gkt1002.',
    'Tsuru S, Hatanaka N, Furusawa C. Promoters constrain evolution of expression levels of essential genes in Escherichia coli. Mol Biol Evol. 2024;41:msae185. doi:10.1093/molbev/msae185.',
    'Tsuru S, Furusawa C. Genetic properties underlying transcriptional variability across different perturbations. Nat Commun. 2025;16:2421. doi:10.1038/s41467-025-57642-8.'
    ]
    for i,r in enumerate(refs,1):
        p=doc.add_paragraph(f'{i}. {r}'); p.paragraph_format.left_indent=Inches(.25); p.paragraph_format.first_line_indent=Inches(-.25)

    add_heading(doc,'Supporting Information Captions',1)
    caps=[
    ('S1 Fig. Data quality and project composition.','Principal-component structure, within-condition replicate correlations, and sample counts across PRECISE projects.'),
    ('S2 Fig. Growth-phase transition trajectories.','Median expression change from 3 h across carbon-limited, nitrogen-limited, and sulfur-limited series, with adjusted 3–24 h amplitudes.'),
    ('S3 Fig. Alternative variability metrics and enrichment.','Sensitivity to OCER quantiles, interquartile range, label thresholds, and functional enrichment.'),
    ('S4 Fig. Protein abundance and complex mechanisms.','PaxDb abundance, multiprotein-complex membership, regulator counts, pangenome conservation, and complex-level coordination.'),
    ('S5 Fig. Label, expression-threshold, and negative-control sensitivity.','Effect estimates under alternative labels and thresholds, expression-binned permutations, and project-stratified checks.'),
    ('S6 Fig. CRISPRi endpoint detail.','Shared-gene agreement, endpoint-specific constraint correlations, and grouped prediction.'),
    ('S7 Fig. Exploratory target-ranking proxies.','Direct human-protein homology screening and evidence-based ranking among known core-essential genes. This analysis is exploratory and is not used to claim druggability.'),
    ('S8 Fig. Independent platform and cross-species replication.','Abundance-adjusted MAD distributions in M3D and GSE27219, plus standardized essential–nonessential effects for adjusted MAD and OCER across PRECISE, complete M3D, the metadata-defined M3D subset, and B. subtilis.'),
    ('S9 Fig. M3D discrepancy analysis.','Separate condition-space PCA, per-condition expression spread, platform-specific mean–MAD curves, structured condition composition, and adjusted group effects show why microarray group replication is platform and sample dependent.'),
    ('S10 Fig. Gene-level constraint reproducibility.','PRECISE–M3D and reciprocal-best-hit E. coli–B. subtilis rank correlations, plus enrichment of independently defined most-constrained deciles.'),
    ('S11 Fig. Silvis fitness baseline decomposition.','Held-out prediction across 200 identical operon-grouped splits, explicitly separating expression, essentiality, constraint, and the full mechanism panel.'),
    ('S12 Fig. Platform reliability and equal-condition resampling.','Split-half Spearman–Brown reliability, attenuation-corrected PRECISE–M3D rank agreement, and 1,000 PRECISE resamples matched to 251 conditions.'),
    ('S13 Fig. Fitness increment, operon safety, and guide quality.','Fold-fitted Silvis residual and top-loss ranking tests plus Hawkins operon-architecture, downstream-risk, guide-quality, and interaction sensitivity analyses.'),
    ('S14 Fig. Complex matching, stoichiometry, and statistical mediation.','Matched complex-member contrasts, complex-level protein stoichiometric imbalance, and explicitly noncausal indirect-effect summaries.'),
    ('S1 Data. Source data and model summaries.','Workbook containing figure source tables, effect estimates, validation results, prediction summaries, and data dictionary.'),
    ('S1 Text. Extended methods and robustness results.','Detailed source descriptions, preprocessing decisions, model specifications, and supplementary captions.')]
    for h,t in caps: add_para(doc,f'{h} {t}',bold_prefix=h)

    doc.add_page_break(); add_heading(doc,'Main Figures',1)
    figure_caps={
    1:'Study design and primary expression-constraint signal. (A) Analysis flow. (B–C) Median expression and raw cross-condition MAD. (D–E) MAD and OCER after nonlinear mean-expression adjustment. Differences are core essential minus nonessential; P values are two-sided Mann–Whitney tests.',
    2:'Robustness and independent replication. (A) Primary median differences with bootstrap intervals. (B) Leave-one-project-out effects. (C) Independent essentiality definitions. (D) Covariate-stratified label-permutation and hierarchical bootstrap evidence.',
    3:'Multiscale replication. (A) Abundance-adjusted 3–24 h transition amplitude. (B) Protein-level constraint across 22 conditions. (C) RNA–protein constraint concordance. (D) Essential–nonessential effects in MG1655 and BW25113.',
    4:'Mechanistic context. (A) PaxDb abundance. (B) Enrichment in curated complexes and the pangenome core. (C) Post-transcriptional layer differences. (D) RNA coordination and protein stoichiometric dispersion among complexes containing essential subunits.',
    5:'CRISPRi assay dependence. (A) Fitness-loss agreement among shared genes. (B) Complete-dataset associations with adjusted MAD. (C) Study-specific correlations and paired shared-gene operon-cluster contrasts. (D) Guide-level hierarchical-model coefficients after guide and operon adjustment.',
    6:'Grouped predictive information. (A–B) Operon-grouped essentiality classification. (C) Strict Silvis fitness-loss baseline decomposition. (D) Out-of-fold benefit of adding constraint features beyond expression and essentiality.'}
    stems=['Figure1_expression_constraint_design','Figure2_robustness_and_replication','Figure3_multiscale_replication','Figure4_mechanistic_context','Figure5_crispri_assay_heterogeneity','Figure6_grouped_prediction']
    for i,stem in enumerate(stems,1):
        p=doc.add_paragraph(); p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        if i>1: p.paragraph_format.page_break_before=True
        p.add_run().add_picture(str(FIG/f'{stem}.png'),width=Inches(6.45))
        add_para(doc,f'Fig {i}. {figure_caps[i]}',bold_prefix=f'Fig {i}.')
    path=OUT/'PLOS_CompBio_Manuscript.docx'; doc.save(path); return path

def make_cover():
    doc=Document(); setup(doc,line_numbers=False)
    for sec in doc.sections:
        sec.top_margin=sec.bottom_margin=Inches(.72); sec.left_margin=sec.right_margin=Inches(.82)
    doc.styles['Normal'].font.size=Pt(10)
    doc.styles['Normal'].paragraph_format.line_spacing=1.0
    doc.styles['Normal'].paragraph_format.space_after=Pt(4)
    add_para(doc,date.today().strftime('%B %d, %Y'))
    add_para(doc,'Editors\nPLOS Computational Biology')
    add_para(doc,'Re: Research Article submission')
    add_para(doc,'Dear Editors,')
    add_para(doc,f'Please consider our manuscript, “{TITLE},” for publication as a Research Article in PLOS Computational Biology.')
    add_para(doc,"This study addresses a general systems-biology question: whether genes required for bacterial growth are constrained not only in knockout space but also in the physiological expression states they occupy. By integrating a 584-sample single-protocol transcriptome compendium with an independent E. coli microarray compendium, a B. subtilis cross-species compendium, independent essentiality labels, growth transitions, condition-dependent proteomics, cross-strain expression, molecular-complex annotations, and two CRISPRi studies, we define both the reproducible signal and its platform-dependent limits.")
    add_para(doc,"The work is especially suitable for PLOS Computational Biology because its central contribution is a reproducible computational framework that yields biological insight while explicitly testing its own limits. Gene-level constraint rankings reproduce across RNA-seq and microarray platforms and across 844 strict E. coli–B. subtilis reciprocal-best-hit pairs, even though the M3D essential-versus-nonessential group contrast is only partial. Split-half and equal-condition analyses show that this discrepancy is not explained by unreliable ranks or condition count. In Silvis, training-fold-adjusted constraint provides modest cross-fitted information after essentiality is included but does not consistently improve extreme-hit selection. The complete Hawkins dataset remains null; however, an operon-architecture sensitivity analysis recovers the expected association while downstream-essential risk reverses it, and guide-quality weighting alone does not rescue the all-gene result. Matched complex, stoichiometric, and noncausal mediation analyses likewise distinguish supported protein-level mechanisms from explanations the data reject. The resulting conclusion is both useful and bounded: observed expression variability is a reproducible systems property and context-dependent predictive feature, but it is not a universal dosage-tolerance window.")
    add_para(doc,"We believe the manuscript will interest readers studying essential genes, bacterial physiology, functional genomics, CRISPR screening, multiscale regulation, and interpretable predictive modeling. It provides reusable metrics, dependence-aware validation, open analysis outputs, and concrete design principles for experiments linking natural expression to perturbation fitness.")
    add_para(doc,'The authors confirm that this manuscript is original, is not under consideration elsewhere, has been approved by all authors, and has no related manuscript or preprint requiring disclosure.')
    add_para(doc,"All analyzed data were previously published and are publicly available. No human participants or vertebrate animals were involved. The complete processed source data and reproducibility package are openly available under the MIT License at https://github.com/tianluyao1024/ecoli-expression-constraint and https://doi.org/10.5281/zenodo.22170328.")
    add_para(doc,'Thank you for your consideration.')
    add_para(doc,'Sincerely,\nYuan-Nong Ye\nGuizhou Medical University\nGuiyang, China\nyyngmc@gmail.com\nORCID: 0000-0002-2029-4558')
    path=OUT/'PLOS_CompBio_Cover_Letter.docx'; doc.save(path); return path

def make_si():
    doc=Document(); setup(doc,line_numbers=False)
    for sec in doc.sections:
        sec.top_margin=sec.bottom_margin=Inches(.78); sec.left_margin=sec.right_margin=Inches(.82)
    doc.styles['Normal'].font.size=Pt(10)
    doc.styles['Normal'].paragraph_format.line_spacing=1.0
    doc.styles['Normal'].paragraph_format.space_after=Pt(4)
    doc.add_heading('Supporting Information',0)
    add_para(doc,TITLE,align=WD_ALIGN_PARAGRAPH.CENTER)
    add_para(doc,'Yuan-Nong Ye¹,²†*, Lu-Yao Tian¹,²†, Ying Qiu¹,², Lu Lei¹,², Peng Guo¹,²',align=WD_ALIGN_PARAGRAPH.CENTER)
    add_para(doc,'¹ Guizhou Key Laboratory of Microbiome and Infectious Disease Prevention and Control, School of Biology and Engineering, Guizhou Medical University, Guiyang, China',align=WD_ALIGN_PARAGRAPH.CENTER)
    add_para(doc,'² Laboratory of Intelligent Analysis and Mining for Biomedical Big Data, Department of Medical Artificial Intelligence, School of Biology and Engineering (Modern Industrial College of Health Medicine), Guizhou Medical University, Guiyang, China',align=WD_ALIGN_PARAGRAPH.CENTER)
    add_para(doc,'† These authors contributed equally to this work. * Correspondence: yyngmc@gmail.com',align=WD_ALIGN_PARAGRAPH.CENTER)
    add_heading(doc,'S1 Text. Extended methods and robustness results',1)
    add_heading(doc,'Data-source provenance',2)
    add_table(doc,['Source','Unit and coverage','Primary use','Public identifier'],[
        ['PRECISE-MG1655','584 RNA-seq samples; 4,305 genes','Primary expression constraints','Zenodo 15665275'],
        ['M3D Build 6','466 averaged microarray experiments; 4,297 genes','Independent E. coli platform test','M3D Build 6'],
        ['GSE27219 / GPL13149','269 profiles; 102 GEO condition descriptions','B. subtilis cross-species test','GSE27219'],
        ['SubtiWiki 2013 + BKE','Annotation context plus viable deletion collection','Strict B. subtilis sensitivity labels','SW 6.1; BKE catalogue'],
        ['RefSeq ASM904v1 proteome','B. subtilis 168 proteins and feature table','Reciprocal-best-hit ortholog mapping','GCF_000009045.1'],
        ['Goodall 2018','TraDIS initial library and LB outgrowth','Conservative essentiality labels','PMC5821084'],
        ['GSE226643','36 RNA-seq samples; 3 nutrients; 6 time points','Growth transition','GSE226643'],
        ['Schmidt 2016','22-condition proteome; 2,283 mapped proteins','Protein constraint','PXD000498'],
        ['Hawkins 2020','Mismatch-CRISPRi guide fitness','Graded repression endpoint','PMC7704046'],
        ['Silvis 2021','Induced/uninduced pooled growth','Induced fitness loss','PMC8510551'],
        ['PaxDb / Complex Portal','3,747 abundance mappings / 281 complexes','Mechanistic annotations','PaxDb 6.1; taxon 511145'],
        ['Tsuru et al. DMenv','2,363 conservatively labeled E. coli genes','Direct published-metric benchmark','Commit 6ee742d; not redistributed'],
        ['Morgan / Moffitt / Gupta','Translation efficiency and turnover','Post-transcriptional context','GSE90056; eLife.13065; 10.1038/s41467-024-49920-8'],
    ])
    add_heading(doc,'Metric interpretation',2)
    add_para(doc,"MAD captures typical absolute deviation and is resistant to a small number of extreme conditions. OCER captures a broad but outlier-resistant span. Residualized values answer whether a gene varies more or less than expected at its median abundance. Because the sampled states were viable, these metrics are properties of occupied physiology, not estimates of lethal thresholds.")
    add_heading(doc,'Robustness matrix',2)
    add_table(doc,['Potential artifact','Analysis','Result'],[
        ['Mean abundance','Spline residualization and 500 expression matches','Negative effects in 500/500 matches'],
        ['Single project','32 leave-one-project-out recomputations','Negative MAD and OCER in 32/32'],
        ['Gene dependence','Operon-clustered models and grouped CV','Essential coefficient and prediction gain retained'],
        ['Functional composition','COG, length, ribosomal and mechanism covariates','Essential coefficient retained'],
        ['Label choice','TraDIS, Keio, PEC, and the Silvis-library essentiality category','All adjusted effects negative'],
        ['Condition hierarchy','Project–condition bootstrap','100% negative effects'],
        ['Measured confounders','113-stratum covariate-stratified label permutation','Empirical P=4.998×10−4 for both metrics; stratum definitions in S1 Data'],
        ['Molecular layer','22-condition proteome','Protein constraint reproduced'],
        ['Strain','MG1655 and BW25113','Both strains reproduced; gene-level ρ≥0.773'],
        ['External platform','M3D complete and metadata subset','Weak adjusted-MAD signal only in complete M3D; OCER not replicated'],
        ['Gene-level platform ranking','4,090 PRECISE–M3D genes','Adjusted MAD/OCER ρ=0.440/0.565'],
        ['Cross-species','B. subtilis GSE27219 + BKE deletion library','Strict sensitivity comparison retained both adjusted effects'],
        ['Strict ortholog ranking','844 reciprocal-best-hit pairs','Adjusted MAD/OCER ρ=0.351/0.375'],
        ['Split-half reliability','250 random condition splits per platform','Adjusted-metric reliabilities 0.954–0.980'],
        ['Equal condition count','1,000 PRECISE samples of 251 conditions','Negative MAD and OCER effects in 1,000/1,000 draws'],
        ['Silvis residual/top ranking','Cross-fitted residuals and top-10%/20% metrics','Distributed residual signal; no robust extreme-hit gain'],
        ['Hawkins operon safety','Safe, downstream-risk, and guide-quality strata','Expected association in safe targets; reversed under downstream risk'],
        ['Mechanism discrimination','Matched genes, stoichiometry, noncausal mediation','Protein stoichiometry supported; simple complex membership insufficient'],
    ])
    add_heading(doc,'External-platform discrepancy analysis',2)
    add_para(doc,"PRECISE and M3D were not treated as commensurate replicate batches. We compared separately fitted condition-space PCA, per-condition gene-expression spread, lower-tail compression, platform-specific mean–MAD curves, and structured perturbation composition. PRECISE had a wider median 95th–5th percentile gene-expression span (8.91 versus 5.06) and a smaller lower-tail-to-IQR ratio (0.493 versus 0.805). M3D contained 215 explicitly annotated genetic perturbations; excluding them left 251 experiments but did not recover the group contrast. These diagnostics support a joint platform-and-sampling interpretation and do not establish a single causal source of discrepancy.")
    add_heading(doc,'Gene-level and cross-species reproducibility',2)
    add_para(doc,"Rank reproducibility was assessed independently of essentiality labels. PRECISE–M3D correlations used all 4,090 shared genes. Cross-species analysis used 844 reciprocal best hits meeting E≤10−5, ≥25% identity, and ≥50% coverage in both directions. Most-constrained sets were defined independently as the lowest 10% within each dataset before overlap was calculated. Hypergeometric tests used the complete mapped comparison set as universe. No ortholog or gene was removed because its expression ranking disagreed.")
    add_heading(doc,'CRISPRi endpoint definitions and interpretation',2)
    add_para(doc,"Silvis induced loss equaled 1 minus induced relative fitness. Hawkins strong loss equaled median fitness among weak-activity guides minus median fitness among strong-activity guides. The endpoints differed in library design, guide calibration, and contrast. Their moderate common-gene correlation indicates shared fitness biology, while divergent constraint associations indicate different mappings from natural regulation to measured perturbation response.")
    add_heading(doc,'Prediction safeguards',2)
    add_para(doc,"All splits were grouped by curated operon. Model comparisons were paired on identical splits. The strict Silvis decomposition held the 419-gene analysis set fixed and added essentiality before evaluating the increment from constraint. Adding constraint improved median Spearman correlation from 0.693 to 0.724 in 92.5% of 200 splits, but the RMSE gain was small and MAE did not improve. The 10-fold out-of-fold increment was 0.039 with an operon-cluster bootstrap 95% interval of 0.015 to 0.066. The full mechanism model was treated as an ablation comparison rather than a black-box optimization exercise. We report calibration and error metrics in addition to discrimination. Drug-target ranking and human-homology screening were kept exploratory and were excluded from the central manuscript claim.")
    add_heading(doc,'Priority strengthening analyses',2)
    add_para(doc,"Platform reliability was high in both PRECISE and M3D, and reducing PRECISE to 251 conditions never removed the essential-gene effect. Therefore the M3D group discrepancy is not attributed to unstable ranks or sample count alone. In Silvis, cross-fitted residuals retained a small constraint association, but top-10% and top-20% ranking metrics did not show a consistent practical gain. In Hawkins, strict operon-safe targets recovered the expected constraint–loss association, while downstream-essential risk reversed it; inverse-variance guide-quality weighting did not rescue the all-gene result. Matched complex analysis did not support simple complex membership as the cause of lower RNA variability, although essential-subunit fraction predicted tighter protein stoichiometry. Statistical mediation estimates are descriptive, small, and noncausal.")
    add_heading(doc,'Supplementary figure captions',1)
    caps=[
    ('S1 Fig.','Data quality and project composition.'),('S2 Fig.','Growth-transition trajectories and adjusted amplitudes.'),
    ('S3 Fig.','Alternative variability metrics and functional enrichment.'),('S4 Fig.','Protein abundance, complex membership, regulatory context, and conservation.'),
    ('S5 Fig.','Label, threshold, and negative-control sensitivity.'),('S6 Fig.','CRISPRi endpoint agreement, marginal correlations, and grouped prediction.'),
    ('S7 Fig.','Exploratory human-homology screen and candidate ranking; not evidence of druggability.')]
    caps.extend([
        ('S8 Fig.','Independent E. coli platform and B. subtilis cross-species group replication.'),
        ('S9 Fig.','M3D platform-range, condition-composition, PCA, mean–MAD, and group-effect discrepancy analysis.'),
        ('S10 Fig.','Gene-level constraint reproducibility within E. coli and across reciprocal-best-hit bacterial orthologs.'),
        ('S11 Fig.','Strict Silvis fitness baseline decomposition across identical operon-grouped splits.'),
        ('S12 Fig.','Platform split-half reliability, attenuation correction, and PRECISE equal-condition resampling.'),
        ('S13 Fig.','Silvis cross-fitted residual/top-loss tests and Hawkins operon-safe, guide-quality, and interaction analyses.'),
        ('S14 Fig.','Complex-matched RNA constraint, protein stoichiometric imbalance, and noncausal statistical mediation.'),
    ])
    for h,t in caps: add_para(doc,f'{h} {t}',bold_prefix=h)
    add_heading(doc,'Supplementary table inventory',1)
    add_table(doc,['Workbook sheet','Content'],[
        ['README','Workbook scope, metric direction, and caveats'],['Primary_Effects','Raw and adjusted essential–nonessential effects'],
        ['Multivariable','Cluster-robust essentiality coefficients'],['Independent_Labels','TraDIS, Keio, PEC, and Silvis-library-category validations'],
        ['Growth_Transition','Nutrient-series amplitude effects'],['Protein_CrossStrain','Proteome and strain replication'],
        ['CRISPRi_Correlations','Hawkins/Silvis endpoint associations'],['CRISPRi_Meta','Two-study random-effects results'],
        ['Prediction','Grouped essentiality and fitness summaries'],['Mechanisms','Abundance, complexes, conservation, post-transcriptional and network results'],
        ['Independent_Replication','M3D platform and B. subtilis cross-species effect estimates'],
        ['M3D_Discrepancy','Platform range, composition, PCA, and mean–MAD summaries'],
        ['Gene_Reproducibility','Gene-level rank correlations and top-decile overlaps'],
        ['Fitness_Baselines','Silvis model decomposition and paired incremental tests'],
        ['Reliability_Resampling','Split-half reliability, attenuation correction, and equal-condition resampling'],
        ['Silvis_Increment','Cross-fitted residual, top-loss ranking, and paired increment tests'],
        ['Hawkins_Strata','Operon-safe, downstream-risk, guide-quality, and interaction results'],
        ['Mechanism_Strengthening','Complex matching, stoichiometric imbalance, and noncausal mediation'],
        ['Literature_Comparison','Primary-source comparison showing what this study adds and does not claim'],
        ['Data_Dictionary','Column definitions and analysis role']])
    path=OUT/'PLOS_CompBio_Supporting_Information.docx'; doc.save(path); return path

def make_checklist():
    doc=Document(); setup(doc,line_numbers=False)
    for sec in doc.sections:
        sec.top_margin=sec.bottom_margin=Inches(.70); sec.left_margin=sec.right_margin=Inches(.78)
    doc.styles['Normal'].font.size=Pt(9.5)
    doc.styles['Normal'].paragraph_format.line_spacing=1.0
    doc.styles['Normal'].paragraph_format.space_after=Pt(3)
    doc.add_heading('PLOS Computational Biology 投稿检查清单与填空指南',0)
    add_para(doc,'适用稿件：'+TITLE)
    add_heading(doc,'一、提交前必须完成的事项',1)
    items=[
    '替换主稿、投稿信和补充材料中的全部黄色占位符。',
    '确认作者顺序、单位、通讯作者邮箱和每位作者 ORCID；投稿系统会联系所有作者。',
    '按 CRediT 填写每位作者贡献，并由全体作者确认。',
    '将完整代码与处理后数据上传到永久公开仓库；建议 Zenodo 生成 DOI，并在主稿 Data Availability 中替换占位符。',
    '在投稿系统中填写基金来源；PLOS 要求基金信息不要写进 Acknowledgments。',
    '确认竞争性利益、相关稿件、预印本和推荐/回避审稿人信息。',
    '逐项确认所有基因名斜体、物种名首次写全、图中字号可读、主图与补图编号一致。',
    '确认 Hawkins 阴性结果和约 97% 异质性仍保留在摘要、结果和讨论中。'
    ]
    for x in items: add_para(doc,'☐ '+x)
    add_heading(doc,'二、建议在投稿系统中选择/填写',1)
    add_table(doc,['字段','建议内容'],[
        ['Article type','Research Article'],['Section','Systems Biology（以当前系统可选项为准）'],
        ['Short title',SHORT],['Competing interests','The authors have declared that no competing interests exist.（须作者确认）'],
        ['Ethics','Not applicable; public microbial datasets only'],['Preprint','按真实情况选择；不要默认填写 No'],
        ['Data availability','粘贴主稿中的最终无占位符版本'],['Code availability','永久仓库 DOI + 开源许可证'],
        ['Related manuscripts','如无：None；如有，上传并说明'],['Editor/reviewer suggestions','只推荐无近期合作、无同单位、无直接利益冲突的人选']])
    add_heading(doc,'三、文件上传映射',1)
    add_table(doc,['文件','PLOS 用途'],[
        ['PLOS_CompBio_Manuscript.pdf','Initial submission manuscript；正文与6张主图合并'],
        ['PLOS_CompBio_Manuscript.docx','可编辑主稿备份/系统允许时上传'],['PLOS_CompBio_Cover_Letter.pdf','Cover letter'],
        ['PLOS_CompBio_Supporting_Information.pdf','S1 Text'],['PLOS_CompBio_Supplementary_Data.xlsx','S1 Data'],
        ['figures/Figure1–Figure6.tiff','高分辨率主图；修回阶段单独上传'],['figures/FigureS1–FigureS14.png','补充图；需要时逐图上传'],
        ['README_Submission_Package.md','内部使用，不上传期刊']])
    add_heading(doc,'四、论文主张边界（不要改强）',1)
    add_table(doc,['可以写','不要写'],[
        ['Essential genes occupy a narrower observed expression space.','RNA-seq defines the true dosage-tolerance window.'],
        ['B. subtilis reproduces both metrics; M3D gives partial replication.','All external datasets replicate every metric.'],
        ['Constraint predicts Silvis fitness loss and grouped essentiality.','Constraint universally predicts CRISPRi sensitivity.'],
        ['Hawkins and Silvis show strong assay heterogeneity.','Hawkins is invalid or should be excluded.'],
        ['Mechanism annotations contextualize but do not explain away the signal.','Complex membership proves the causal mechanism.'],
        ['Target ranking is exploratory.','Ranked genes are validated drug targets.']])
    add_heading(doc,'五、格式核对',1)
    for x in ['英文；单栏；双倍行距。','连续行号和页码。','摘要不超过300词；无引文。','Author Summary 150–200词、第一人称、非技术表达。','Vancouver顺序编码参考文献。','Supporting Information单独上传。','原始数据和作者生成代码公开且无限制访问。']:
        add_para(doc,'☐ '+x)
    path=OUT/'PLOS_CompBio_Submission_Checklist_CN.docx'; doc.save(path); return path

if __name__=='__main__':
    print(make_manuscript())
    print(make_cover())
    print(make_si())
    print(make_checklist())
