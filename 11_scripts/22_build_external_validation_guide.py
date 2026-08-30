from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "16_reproducibility_guides"


def add_page_number(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), "PAGE")
    run._r.addnext(fld)


def para(doc, text="", bold=False):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold = bold
    return p


def table(doc, headers, rows):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    for i, h in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = h
        cell.paragraphs[0].runs[0].bold = True
        shd = OxmlElement("w:shd")
        shd.set(qn("w:fill"), "315A74")
        cell._tc.get_or_add_tcPr().append(shd)
        cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(255, 255, 255)
    for row in rows:
        cells = t.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = str(value)
    return t


def build():
    doc = Document()
    sec = doc.sections[0]
    sec.top_margin = sec.bottom_margin = Inches(0.72)
    sec.left_margin = sec.right_margin = Inches(0.78)
    add_page_number(sec)
    normal = doc.styles["Normal"]
    normal.font.name = "Arial"
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), "Noto Sans CJK SC")
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.line_spacing = 1.15
    for style in ["Title", "Heading 1", "Heading 2"]:
        doc.styles[style].font.name = "Arial"
        doc.styles[style]._element.rPr.rFonts.set(qn("w:eastAsia"), "Noto Sans CJK SC")
        doc.styles[style].font.color.rgb = RGBColor(23, 59, 82)

    title = doc.add_paragraph(style="Title")
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title.add_run("新增外部验证：从原始数据到论文结论")
    para(doc, "适用于大肠杆菌必需基因表达约束项目；分析脚本 21、23 和 24。", bold=True)

    doc.add_heading("1. 为什么补外部验证与审稿分析", level=1)
    para(doc, "同一汇编内部的留一项目、bootstrap 和置换检验只能说明内部稳健，不能代替外部数据。M3D 用于回答换成独立 E. coli 微阵列平台后结果是否存在；GSE27219 用于回答换成 B. subtilis 后趋势是否存在。跨平台和跨物种检验回答的问题不同。")

    doc.add_heading("2. 数据、来源与用途", level=1)
    table(doc, ["数据", "规模", "路径", "用途"], [
        ["M3D Build 6", "466 个重复合并实验；4,297 基因", "01_raw_data/independent_ecoli_m3d/", "独立 E. coli 平台复现"],
        ["M3D 元数据", "466 个实验的结构化特征", "解压目录 experiment_feature_descriptions", "排除明确遗传扰动"],
        ["GSE27219", "269 表达谱；102 个唯一 GEO 条件描述", "01_raw_data/cross_species_bsubtilis/", "B. subtilis 表达矩阵"],
        ["GPL13149", "探针—BSU 位点映射", "同上", "统一基因标识"],
        ["SubtiWiki 2013", "4,368 注释基因；278 必需", "All_genes_and_their_categories.xls", "跨物种必需性标签"],
        ["RefSeq ASM904v1", "B. subtilis 168 蛋白组和位点表", "同目录 GCF_000009045.1_*", "严格 reciprocal-best-hit 同源映射"],
        ["DIAMOND 2.1.9", "可审计 Linux 发行包", "01_raw_data/software_sources/", "按需重建双向蛋白比对"],
    ])
    para(doc, "每个原始文件的官方来源、用途和 SHA-256 都记录在 DATA_SOURCE_MANIFEST.tsv；复跑时先核对该表，可发现下载损坏或文件版本变化。")

    doc.add_heading("3. 公式及直观含义", level=1)
    para(doc, "设 x(g,c) 为基因 g 在条件 c 的 log2 表达量。")
    for equation, meaning in [
        ("m(g) = median_c x(g,c)", "基因的典型表达量。"),
        ("MAD(g) = median_c |x(g,c) − m(g)|", "多数条件下通常偏离中心多少；越低越稳定。"),
        ("OCER(g) = Q95(xg) − Q05(xg)", "观察到的宽范围跨度；越低越窄。"),
        ("Adjusted(g) = log[1+v(g)] − f̂[m(g)]", "在每个数据库内部去除平均表达与变异的非线性关系；负值表示比同表达量基因更稳定。"),
        ("Δmedian = median(E) − median(NE)", "负数支持必需基因更受约束。"),
        ("δ = P(E>NE) − P(E<NE)", "Cliff's delta；负数表示必需组指标通常更低。"),
    ]:
        p = doc.add_paragraph()
        r = p.add_run(equation)
        r.font.name = "Cambria Math"
        r.bold = True
        p.add_run("：" + meaning)
    para(doc, "P 值来自双侧 Mann–Whitney U 检验；中位数差的 95% 区间来自 5,000 次组内 bootstrap。PRECISE、M3D 全集、M3D 子集和 B. subtilis 分别重新拟合校正模型，不共享系数。")

    doc.add_heading("4. M3D 实际流程", level=1)
    for item in [
        "读取 avg_E_coli_v4_Build_6_exps466probes4297.tab，并用 probe_set_descriptions 映射 b-number。",
        "合并主分析 Goodall 交集标签：324 个 core-essential、3,343 个 high-confidence nonessential。",
        "在全部 466 个实验中计算 MAD、OCER 和独立表达量校正。",
        "从元数据排除 215 个带 over_expression、knockout、mutation、replacement 等注释的实验，在剩余 251 个实验中完全重算。",
        "排除 rpl/rpm/rps 核糖体基因，检查结果是否由核糖体组成驱动。",
    ]:
        para(doc, "• " + item)

    doc.add_heading("5. B. subtilis 实际流程", level=1)
    for item in [
        "读取 269 个标准化 log2 表达谱；GPL13149 映射 BSU 位点号，同基因多个探针取中位数。",
        "按 GEO 的 condition 字段合并重复，得到 102 个可审计的唯一条件描述；不人为凑成论文设计摘要中的 104。",
        "SubtiWiki SW 6.1 定义 278 个必需基因；其余必须在同一注释表中存在才进入对照组。",
        "274 个必需和 3,956 个对照基因映射到表达矩阵；在本物种内部重算全部指标和检验。",
    ]:
        para(doc, "• " + item)

    doc.add_heading("6. 核心结果及正确结论", level=1)
    table(doc, ["数据/分析", "adjusted MAD", "adjusted OCER", "判断"], [
        ["PRECISE", "δ=−0.437；P=8.02×10⁻³⁹", "δ=−0.422；P=2.13×10⁻³⁶", "强信号"],
        ["M3D 全部 466", "δ=−0.094；P=0.0053", "δ=−0.025；P=0.451", "仅 MAD 弱复现"],
        ["M3D 无遗传扰动 251", "δ=−0.018；P=0.587", "δ=−0.008；P=0.819", "未复现"],
        ["B. subtilis", "δ=−0.263；P=3.05×10⁻¹³", "δ=−0.217；P=1.84×10⁻⁹", "两项均复现"],
    ])
    para(doc, "允许的结论：局部稳定性 MAD 获得更好的跨数据和跨物种支持；OCER 对平台动态范围与极端实验构成更敏感。禁止的写法：所有独立数据库均验证成功；表达范围等于真实剂量耐受窗口；该规律已证明对全部细菌普适。")

    doc.add_heading("7. 最后三项审稿人补充分析", level=1)
    para(doc, "第一项不是为了把 M3D 的阴性结果变成阳性，而是解释它。PRECISE 每个条件内基因表达 Q95−Q05 的中位数为 8.91，M3D 为 5.06；下尾跨度与 IQR 的比值分别为 0.493 和 0.805，提示微阵列范围压缩。PCA、均值—MAD 曲线和 215/251 遗传扰动构成拆分共同用于描述差异来源，不能被写成单一因果证明。")
    para(doc, "第二项把组差异和基因属性分开。4,090 个 PRECISE–M3D 共同基因中，adjusted MAD/OCER 的 Spearman ρ 为 0.440/0.565。双向蛋白比对得到 844 对严格同源基因，跨物种 ρ 为 0.351/0.375。各数据库独立定义最受约束的前 10%，再用超几何检验计算重叠，不允许按表达相关性筛同源对。")
    para(doc, "第三项固定 419 个标签明确且有 Silvis 终点的基因，用完全相同的 200 次操纵子分组切分比较模型。表达量中位 ρ=0.322；表达量+必需性 0.693；表达量+约束 0.588；表达量+必需性+约束 0.724。相对含必需性的基线，约束的中位增益为 0.030，92.5% 切分改善；独立 10 折 OOF 的增益为 0.039（操纵子簇 bootstrap 95% CI 0.015–0.066）。但 RMSE 增益很小、MAE 不改善，所以正确结论是“增加少量独立排序信息”。")

    doc.add_heading("8. 前三优先级强化分析（S12–S14）", level=1)
    para(doc, "优先级一先判断 M3D 阴性结果能否由可靠性或条件数解释。PRECISE、M3D 全集和 M3D 251 条件子集分别随机二分条件 250 次，并用 Spearman–Brown 公式校正半样本相关。六组 MAD/OCER 可靠性均为 0.954–0.980；可靠性校正后 PRECISE–M3D 相关只从 0.440/0.565 升到 0.455/0.580，说明平台差异不是简单噪声。随后把 PRECISE 随机抽到 251 条件并完整重算 1,000 次，adjusted MAD 和 OCER 的效应 100% 为负；条件数差异也不能解释 M3D 组效应缺失。")
    para(doc, "优先级二检验约束是否带来实用预测增量。在固定 419 基因和相同 200 次操纵子分组切分中，约束与基线交叉拟合残差的中位 Spearman ρ=0.118，90% 切分为正；独立 10 折 OOF ρ=0.115，P=0.0188。但 top-10 precision 没有提高，top-20 precision 也没有稳定改善。正确结论是约束提供分布式、幅度有限的排序信息，不能声称它改善最顶端命中筛选。Hawkins 中严格操纵子安全基因的 strong-loss 相关为 ρ=0.293，而下游核心必需基因风险组为 ρ=−0.368；交互检验支持操纵子风险改变关联方向。guide 质量加权本身不能恢复全体信号。")
    para(doc, "优先级三加强机制解释。按必需性标签和 COG 精确匹配、再按表达量、基因长度、GC 和蛋白丰度近邻匹配 685 对后，复合体成员的 adjusted MAD/OCER 反而略高，而非更低。213 个有可解析化学计量的复合体中，蛋白/化学计量单位的 log10 标准差与必需亚基比例 Spearman ρ=−0.273；多变量标准化系数为 −0.124，FDR=3.00×10⁻⁵。非因果 bootstrap 中介的间接效应均很小且方向混合，因此只能说蛋白层化学计量与现象一致，不能写成已证明的因果中介。")

    doc.add_heading("9. 怎样复跑及到哪里找结果", level=1)
    para(doc, "先运行外部汇编：python run_all.py --from-step 13 --to-step 13；再运行 M3D/基因复现分析：python run_all.py --from-step 14 --to-step 14；最后运行前三优先级强化：python run_all.py --from-step 15 --to-step 15。完整复跑可直接运行 python run_all.py。")
    table(doc, ["输出", "路径"], [
        ["处理矩阵", "05_processed/m3d_build6_*.tsv.gz；05_processed/gse27219_*.tsv.gz"],
        ["基因指标", "06_metrics/m3d_build6_*.tsv；06_metrics/gse27219_bsubtilis_expression_constraint_metrics.tsv"],
        ["标签", "04_labels/bsubtilis_subtiwiki2013_labels.tsv"],
        ["汇总统计", "10_tables/independent_crossplatform_crossspecies_replication.tsv"],
        ["补图", "09_figures/FigureS8_independent_crossplatform_crossspecies_replication.pdf"],
        ["1200 dpi", "15_figures_1200dpi/supplementary/FigureS8_*_1200dpi.tiff"],
        ["M3D 差异诊断", "10_tables/m3d_failure_mode_*.tsv；FigureS9_*"],
        ["基因层面复现", "10_tables/gene_level_constraint_reproducibility.tsv；top_decile_constraint_overlap.tsv；FigureS10_*"],
        ["严格适应度基线", "10_tables/silvis_fitness_baseline_decomposition_summary.tsv；silvis_constraint_increment_tests.tsv；FigureS11_*"],
        ["可靠性与等条件数", "10_tables/platform_split_half_reliability_summary.tsv；precise_equal_condition_resampling_summary.tsv；FigureS12_*"],
        ["Silvis/Hawkins 强化", "10_tables/silvis_crossfitted_residual_topk_summary.tsv；hawkins_operon_safe_quality_stratified_correlations.tsv；FigureS13_*"],
        ["复合体/化学计量/中介", "10_tables/complex_matched_constraint_analysis.tsv；complex_stoichiometric_imbalance_analysis.tsv；statistical_mediation_noncausal.tsv；FigureS14_*"],
        ["日志", "12_logs/21_independent_crossspecies_replication.json"],
    ])
    para(doc, "默认使用包内已审计的同源映射表。若要从蛋白序列重建，设置 REBUILD_ORTHOLOGS=1；Linux 可自动解压包内 DIAMOND，Windows/macOS 请先把 DIAMOND 加入 PATH。")

    doc.add_heading("10. 论文创新边界", level=1)
    para(doc, "Tsuru 与 Furusawa（2024；doi:10.1093/molbev/msae185）已报告 E. coli 必需基因具有更低的均值校正转录变异。因此不能把低变异本身写成首次发现。本文的增量应定位为：稳健局部与极端范围指标的系统比较、跨平台失败边界、B. subtilis 跨物种验证、RNA—蛋白—生长转换多尺度证据，以及两套 CRISPRi 预测关系为何高度异质。")

    path = OUT / "新增外部验证说明_CN.docx"
    doc.save(path)
    print(path)


if __name__ == "__main__":
    build()
