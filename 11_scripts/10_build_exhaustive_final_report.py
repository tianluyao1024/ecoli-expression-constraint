#!/usr/bin/env python3
"""Append every remaining computational analysis to the completed Chinese report."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.text import WD_BREAK

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "13_report/大肠杆菌必需基因表达约束_全生信分析终版报告与执行教程.docx"
OUT = ROOT / "13_report/大肠杆菌必需基因表达约束_穷尽式全生信分析终版报告与执行教程.docx"

spec = importlib.util.spec_from_file_location("report_helpers", ROOT / "11_scripts/05_build_chinese_report.py")
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)


def main() -> None:
    doc = Document(BASE)
    doc.paragraphs[5].text = "穷尽式全生信分析终版报告与执行教程"
    h.set_font(doc.paragraphs[5].runs[0], size=15, bold=True, color=h.BLUE)
    doc.paragraphs[7].text = "从独立必需性标签、分层统计、条件蛋白组与转录后调控，到跨菌株复现和直接人源同源性筛查"
    h.set_font(doc.paragraphs[7].runs[0], size=11.5, color=h.GRAY)
    doc.paragraphs[13].text = "适用对象：刚入门的研究生；全部公开数据分析均已实际运行，表格、模型、图片与代码随报告交付"
    h.set_font(doc.paragraphs[13].runs[0], size=10.5, color=h.GRAY)

    p = doc.add_paragraph()
    p.add_run().add_break(WD_BREAK.PAGE)
    h.add_heading(doc, "第三部分：剩余生信补充实验（全部完成）", 1)
    h.add_callout(doc, "这一部分的定位", "前两部分已经建立主现象、基础稳健性和两套 CRISPRi 证据。本部分专门完成最容易被导师或审稿人继续追问的 11 类纯生信实验，并补做直接人源蛋白同源性筛查。每节都按“为什么做—数据是什么—怎么算—结果是什么—能说明什么”解释。", h.PALE_GREEN)

    h.add_heading(doc, "25. 完成清单与证据边界", 1)
    rows = [
        ("独立必需性标签", "TraDIS、Keio、PEC、Koo 2017", "完成", "排除主标签自证循环"),
        ("guide/操纵子分层 CRISPRi", "24,149 guides、317 genes", "完成", "控制 guide 活性和极性效应"),
        ("生长速率与复制起点", "175 个有生长率样本、oriC 距离", "完成", "控制生理速度和基因剂量"),
        ("条件蛋白组约束", "Schmidt 2016，22 个条件", "完成", "检验 RNA 规律是否延伸到蛋白"),
        ("多变量条件随机化", "113 个协变量层，2000 次", "完成", "比单变量表达匹配更严格"),
        ("项目—条件分层 bootstrap", "500 次", "完成", "避免样本伪重复"),
        ("方差分解", "项目/条件/重复三个层级", "完成", "定位稳定性来自哪一层"),
        ("转录后层", "mRNA 半衰期、TE、蛋白周转", "完成", "解释 RNA 到蛋白之间的缓冲"),
        ("网络拓扑", "TRN + 复合体网络", "完成", "检验中心性与约束机制"),
        ("跨菌株", "MG1655 与 BW25113", "完成", "检验相近菌株可重复性"),
        ("药靶生信代理", "功能、网络、保守性、人源同源", "完成", "只做优先级，不冒充药物验证"),
    ]
    h.add_table(doc, ["分析", "数据/规模", "状态", "核心目的"], rows, [2200, 3000, 900, 3260], 7.9)
    h.add_callout(doc, "什么仍然不能由这些数据替代", "可成药口袋、真实抑制剂结合、细胞包膜通透性、宿主毒性、菌群选择性和感染模型疗效，需要专门结构/化学/实验体系。本文的药靶表只表示“值得优先继续研究”，不是临床成功概率。", h.PALE_RED)

    h.add_heading(doc, "26. 独立必需性标签验证", 1)
    h.add_heading(doc, "26.1 为什么必须换标签", 2)
    h.add_body(doc, "如果表达约束指标和必需性标签都来自同一篇文献，可能出现循环论证：用 A 定义必需，再用与 A 相似的数据证明必需基因特殊。因此我们从 Goodall 的独立比较表中分别恢复 TraDIS、Keio、PEC W3110 的必需基因，并另外使用 Koo 2017 在 Silvis CRISPRi 文库中的整理标签。")
    h.add_body(doc, "TraDIS 是在染色体中随机插入转座子：如果一个基因几乎容不下插入，说明破坏它会影响生存。Keio 是逐基因敲除菌株集合；PEC 是另一套必需性整理；Koo 2017 则是独立高密度转座子研究。四类证据原理不同，因此一致结果更可信。")
    h.add_equation(doc, "ΔMAD = median(AdjustedMAD_essential) − median(AdjustedMAD_other)", "Δ<0 表示独立定义的必需基因仍然更稳定。OCER 同理。")
    indep = [
        ("TraDIS", "352", "−0.0706", "5.68×10⁻³⁶", "−0.1598", "3.10×10⁻³⁴"),
        ("Keio 可解析名称", "294", "−0.0782", "1.31×10⁻⁴²", "−0.1802", "9.08×10⁻³⁹"),
        ("PEC W3110", "284", "−0.0856", "1.59×10⁻⁵⁰", "−0.2016", "1.44×10⁻⁴⁵"),
        ("Koo 2017 子集", "312", "−0.1151", "4.20×10⁻²²", "−0.4392", "2.85×10⁻²⁸"),
    ]
    h.add_table(doc, ["独立标签", "必需基因数", "Δ adjusted MAD", "P", "Δ adjusted OCER", "P"], indep, [1900, 1400, 1650, 1500, 1700, 1210], 7.8)
    h.add_body(doc, "四套独立定义的方向全部为负，且效应并未因为更换标签而消失。这把结论从“某一标签体系中的规律”提升为“多种必需性判定方法下可重复的规律”。Keio 文献报告的总数与本项目可解析名称数略有差别，原因是 PDF 表格布局和旧基因别名；报告只对成功映射的 294 个名称作结论。")

    h.add_heading(doc, "27. guide 层 CRISPRi 与操纵子极性效应", 1)
    h.add_heading(doc, "27.1 为什么不能只按基因取平均", 2)
    h.add_body(doc, "同一个基因可以有很多 guide。guide 的 PAM、错配数、基因内位置和预测活性不同；细菌基因又常处于操纵子中，抑制上游基因可能同时降低下游基因表达，这叫极性效应。直接按基因平均会把这些来源混在一起。")
    h.add_equation(doc, "Loss_ij = β0 + β1·Constraint_i + β2·Expression_i + β3·GuideFeatures_ij + β4·OperonContext_i + u_i + ε_ij", "i 是基因，j 是 guide；u_i 是基因随机截距，让同一基因的 guide 共享一个基线。")
    h.add_body(doc, "最终模型使用 24,149 条完整 guide、317 个基因。加入 PAM、错配、guide 位置、预测相对适应度、操纵子相对位置和下游核心必需基因后，adjusted MAD/OCER 的系数仍不显著；平均表达显著，下游存在核心必需基因的系数约 +0.119，P≈10⁻⁹。")
    h.add_callout(doc, "通俗解释", "Hawkins 体系中，一个 guide 造成多大损失，很大程度取决于 guide 本身以及是否连带压低下游必需基因。它支持“极性效应是异质性来源之一”，但不能证明极性效应完全解释 Hawkins 与 Silvis 的差别。", h.PALE_GOLD)
    h.add_figure(doc, "Figure11_remaining_high_priority_extensions.png", "图 11｜独立标签、生长/oriC 校正与 guide—操纵子分层 CRISPRi。", 6.25)

    h.add_heading(doc, "28. 生长速率与染色体复制位置校正", 1)
    h.add_heading(doc, "28.1 为什么 oriC 会混杂表达", 2)
    h.add_body(doc, "快速生长时，大肠杆菌可能在上一轮复制完成前就启动下一轮复制。靠近复制起点 oriC 的区域会暂时拥有更多 DNA 拷贝，因此基因表达可能更高。必需基因若偏向 oriC，就可能产生位置混杂。")
    h.add_equation(doc, "OriFraction_g = min(|pos_g−oriC|, L−|pos_g−oriC|)/(L/2)", "0 表示位于 oriC，1 表示接近复制终点；L 是染色体长度。")
    h.add_body(doc, "核心必需基因的 oriC 距离比例中位数比非必需基因低 0.108（P=0.00128），说明这个混杂确实存在。但把 oriC 距离、平均表达、长度、GC、操纵子等一起放入模型后，essential 对 adjusted MAD 的系数仍为 −0.114（P=2.67×10⁻³⁹），对 adjusted OCER 为 −0.271（P=5.49×10⁻⁴⁷）。")
    h.add_body(doc, "另外对 175 个带生长速率注释的样本先在项目内去中心化，再建模表达对生长速率的关系。校正后的 MAD 差仍为 −0.0496（P=6.90×10⁻²⁵）。因此表达约束不是 oriC 或生长快慢的简单副产品。")

    h.add_heading(doc, "29. 条件蛋白组：RNA 规律能否走到蛋白层", 1)
    h.add_heading(doc, "29.1 数据库和数据是什么", 2)
    h.add_body(doc, "Schmidt 2016 用定量质谱测量 E. coli 在 22 个条件下的绝对蛋白丰度。它与 PaxDb 的“整合平均丰度”不同：PaxDb适合控制蛋白总体高低，Schmidt 的条件矩阵才能计算蛋白跨条件 MAD 和 OCER。我们从 Nature Biotechnology 官方补充表下载并映射到 b-number。")
    h.add_equation(doc, "ProteinMAD_g = median_c |p_gc − median_c(p_gc)|", "p_gc 是蛋白 g 在条件 c 的 log2 丰度。先取 log2 是为了把倍数变化变成可比较的加减变化。")
    h.add_body(doc, "共映射 2,283 个蛋白。控制平均蛋白丰度后，必需蛋白 adjusted protein MAD 比非必需低 0.0210（P=0.00115），adjusted protein OCER 低 0.0605（P=1.30×10⁻⁴）。RNA 与蛋白约束的基因层相关分别为 ρ=0.299 和 0.373。")
    h.add_callout(doc, "结论", "RNA 稳定性并非完全被翻译层抹平，蛋白层也能看到较弱但显著的约束；相关不到 0.4，说明转录后调控仍然很重要。", h.PALE_BLUE)

    h.add_heading(doc, "30. 多变量条件随机化与层级 bootstrap", 1)
    h.add_heading(doc, "30.1 条件随机化比表达匹配严格在哪里", 2)
    h.add_body(doc, "普通 matching 只控制平均 RNA。这里同时按平均 RNA、蛋白丰度、基因长度、COG、操纵子大小、复合体成员、泛基因组 core 和调控入度构造 113 个近似协变量层，只在层内打乱必需标签。这样保留了这些协变量与标签的关系，再问实际差异是否仍比条件随机世界更极端。")
    h.add_equation(doc, "p = [1 + #{|Δ_perm−mean(Δ_perm)| ≥ |Δ_obs−mean(Δ_perm)|}]/(B+1)", "B=2000。由于采用近似分层，随机差异的均值不必为 0；正确比较对象是条件零分布，而不是绝对 0。")
    h.add_body(doc, "adjusted MAD 的实际差为 −0.0735，条件零分布均值 −0.0389，z=−6.35；adjusted OCER 实际差 −0.1688，零分布均值 −0.0856，z=−4.77。两者经验 P 都是 1/2001≈0.0005。")
    h.add_heading(doc, "30.2 为什么要按项目—条件两层抽样", 2)
    h.add_body(doc, "同一项目里的条件共享实验室、批次和测序流程，不能把每一列都当成完全独立。层级 bootstrap 先重抽项目，再在被抽中的项目内重抽条件，共 500 次。")
    h.add_equation(doc, "Bootstrap CI = quantile_{2.5%,97.5%}{Δ^(1),…,Δ^(500)}", "若区间不跨 0，说明结论不依赖少数项目或条件。")
    h.add_body(doc, "adjusted MAD 差的 95% 区间为 [−0.114, −0.062]，adjusted OCER 为 [−0.262, −0.141]；500/500 次两个差异都为负。")

    h.add_heading(doc, "31. 方差分解：稳定性到底来自哪一层", 1)
    h.add_body(doc, "总变化可拆成项目之间、同一项目的条件之间、以及生物/技术重复残差。方差分数定义为某层方差除以三层总方差。")
    h.add_equation(doc, "Var_total = Var_project + Var_condition(project) + Var_replicate", "这是随机截距思想的方差分解；每项都用非负方差估计。")
    variance = [
        ("项目间分数", "0.380", "0.359", "+0.021", "0.0245"),
        ("项目内条件分数", "0.583", "0.571", "+0.0127", "0.0088"),
        ("重复残差分数", "0.0318", "0.0417", "−0.00990", "1.91×10⁻¹²"),
    ]
    h.add_table(doc, ["方差层", "必需", "非必需", "差值", "P"], variance, [2300, 1500, 1500, 1700, 2360], 8.3)
    h.add_body(doc, "最清晰的结果是必需基因的重复残差比例更低，说明其低变化特别体现在重复/噪声层。项目间和条件间的相对分数略高不等于绝对变化更大：当残差分母下降时，其他层所占比例会被动上升，因此必须和绝对 MAD/OCER 一起解释。")

    h.add_heading(doc, "32. 转录后层：mRNA 半衰期、翻译效率和蛋白周转", 1)
    h.add_heading(doc, "32.1 三种数据分别回答什么", 2)
    h.add_body(doc, "mRNA 半衰期描述一条转录本多久衰减一半；翻译效率 TE 比较核糖体足迹与 mRNA 数量，表示每份 mRNA 被翻译的相对强度；蛋白半衰期描述蛋白被降解或稀释的速度。它们连接了“RNA 表达”与“最终蛋白量”。")
    h.add_equation(doc, "t½ = ln(2)/k", "若降解服从一阶过程，k 是降解速率常数。")
    h.add_equation(doc, "TE_gc = log2[(Ribo_gc+0.5)/(RNA_gc+0.5)]", "Ribo 是核糖体足迹，RNA 是转录本计数；0.5 用于避免零除。")
    post = [
        ("mRNA 半衰期（min）", "1.535", "1.753", "−0.218", "1.80×10⁻⁴"),
        ("TE 中位数", "0.0639", "−0.1086", "+0.172", "3.22×10⁻⁴"),
        ("adjusted TE MAD", "−0.1507", "−0.0302", "−0.1205", "5.43×10⁻⁵⁷"),
        ("蛋白半衰期中位数（h）", "5.744", "5.480", "+0.265", "2.71×10⁻⁵"),
        ("蛋白半衰期 MAD（h）", "2.565", "2.116", "+0.449", "1.43×10⁻⁸"),
    ]
    h.add_table(doc, ["指标", "必需", "非必需", "差值", "P"], post, [2700, 1500, 1500, 1650, 2010], 8.2)
    h.add_body(doc, "必需基因 mRNA 更短寿、翻译效率更高且 TE 跨条件更紧；蛋白平均更长寿，但蛋白半衰期的跨条件 MAD 反而更大。这不是失败结果，而是提示不同层并不要求同方向：RNA/翻译可以紧，蛋白周转仍可因条件需求发生较大调节。")
    h.add_figure(doc, "Figure12_multilayer_mechanism_and_crossstrain.png", "图 12｜条件蛋白组、转录后调控、网络拓扑与跨菌株复现。", 6.25)

    h.add_heading(doc, "33. 网络拓扑：必需基因是否位于系统关键位置", 1)
    h.add_equation(doc, "PageRank(v) = (1−d)/N + d·Σ_{u→v} PageRank(u)/outdegree(u)", "PageRank 不只数连接数，还给来自重要节点的连接更高权重；本项目 d 使用常规阻尼设置。")
    h.add_body(doc, "核心必需基因的转录调控入度中位数为 2，非必需为 1（P=0.00154）；出度没有显著差异。把 TRN 与复合体共同成员边整合后，必需基因度数中位数为 3 对 2（P=8.46×10⁻¹⁴），近似介数为 7.42 对 0（P=1.11×10⁻⁵）。")
    h.add_body(doc, "这些结果说明必需基因更常处在被多方调控或连接多个模块的位置。介数用 128 个源节点近似计算，因此适合比较组别，不应作为每个基因的精确物理流量。")

    h.add_heading(doc, "34. 跨菌株复现：MG1655 与 BW25113", 1)
    h.add_body(doc, "PRECISE278 是同一处理流程构建的 E. coli 表达集合，其中包含 MG1655 和 BW25113。使用同平台能减少技术差异，换菌株则检验主现象是否只属于 MG1655。")
    cross = [
        ("MG1655", "234", "−0.0708", "4.78×10⁻²³", "−0.1796", "1.16×10⁻²⁵"),
        ("BW25113", "44", "−0.0295", "3.32×10⁻⁹", "−0.1534", "3.08×10⁻¹⁹"),
    ]
    h.add_table(doc, ["菌株", "样本数", "Δ adjusted MAD", "P", "Δ adjusted OCER", "P"], cross, [1600, 1100, 1700, 1600, 1800, 1560], 8.1)
    h.add_body(doc, "两个菌株方向都为负。基因层 MG1655 与 BW25113 的 adjusted MAD 相关 ρ=0.773，adjusted OCER ρ=0.841。它支持近缘实验室菌株中的可重复性，但 BW25113 只有 44 个样本且包含扰动条件，不能据此宣称所有自然 E. coli 菌株都成立。")

    h.add_heading(doc, "35. 药靶生信代理与直接人源同源性筛查", 1)
    h.add_heading(doc, "35.1 综合分用了什么", 2)
    h.add_body(doc, "只在 325 个核心必需基因内部排序。基础分综合 RNA 约束、Silvis CRISPRi 损失、蛋白约束、网络位置、酶/ATPase 注释、膜/包膜注释和泛基因组保守性。随后用直接序列相似性对人源同源风险降权。")
    h.add_equation(doc, "Score_human = 0.95·Score_base + 0.05·I(no close human homolog)", "没有近缘人源同源蛋白的候选得到 0.05 加分；有近缘同源者不加。权重是透明的优先级规则，不是训练出的成功概率。")
    h.add_heading(doc, "35.2 人源同源怎么判断", 2)
    h.add_body(doc, "从 UniProt 参考蛋白组下载 E. coli K-12 的 4,403 条蛋白和人的 20,652 条蛋白，用 DIAMOND sensitive 模式寻找每条细菌蛋白的最佳人源匹配。预设近缘阈值：E≤10⁻⁵、氨基酸一致性≥30%、细菌查询覆盖≥50%。")
    h.add_equation(doc, "CloseHuman = I(E≤10⁻⁵ ∧ identity≥30% ∧ query coverage≥50%)", "E 值越小越不像偶然；identity 是对齐区段相同残基比例；coverage 防止只凭一个很短结构域判断整条蛋白相似。")
    h.add_body(doc, "4,305 个可映射 K-12 蛋白中 498 个（11.6%）达到近缘阈值；325 个核心必需候选中 105 个（32.3%）达到阈值。后者比例更高，说明基础生命过程在细菌和人之间往往更保守，因此人源筛查不可省略。")
    h.add_figure(doc, "Figure13_direct_human_homology_and_target_ranking.png", "图 13｜直接人源蛋白序列筛查和加入过滤后的候选优先级。", 6.25)
    rank = pd.read_csv(ROOT / "10_tables/drug_target_bioinformatic_prioritization_proxies.tsv", sep="\t").head(15)
    drug_rows = []
    for _, r in rank.iterrows():
        drug_rows.append((r.b_number, r.gene_name, str(r.gene_product)[:42], f"{r.target_score_with_human_filter:.3f}", "是" if r.close_human_homolog else "否"))
    h.add_table(doc, ["b-number", "基因", "功能", "过滤后分数", "近缘人源同源"], drug_rows, [1150, 1100, 4300, 1500, 1310], 7.7)
    h.add_body(doc, "过滤后靠前且无近缘人源同源的候选包括 kdsA、fabI、birA、dxs、holB、pheT、lpxB、dnaB、murD、dnaE、ppa、secA 和 lpxA。fabD、fabG 虽然基础分高，但达到人源近缘阈值，因此在表中保留风险标记，不应直接删除：真正选择性仍取决于活性位点局部差异和化学分子。")

    h.add_heading(doc, "36. 数据下载与复现：一步一步做", 1)
    h.add_heading(doc, "36.1 新增数据放在哪里", 2)
    data_rows = [
        ("Schmidt 2016 条件蛋白组", "01_raw_data/extensions/Schmidt2016_supp_tables.xlsx", "计算 22 条件蛋白 MAD/OCER"),
        ("GSE90056", "01_raw_data/extensions/GSE90056_normalizedcounts.txt.gz", "计算 RNA、核糖体足迹和 TE"),
        ("Gupta 2024", "01_raw_data/extensions/Gupta2024_protein_turnover.xlsx", "蛋白半衰期和周转变化"),
        ("Moffitt 2016", "01_raw_data/extensions/Moffitt2016_tau_seq.xlsx", "mRNA 半衰期"),
        ("PRECISE278", "01_raw_data/extensions/PRECISE278_*.csv", "MG1655/BW25113 跨菌株"),
        ("UniProt E. coli/human FASTA", "01_raw_data/extensions/*proteome*.fasta.gz", "直接蛋白同源性"),
    ]
    h.add_table(doc, ["数据", "本地文件", "用途"], data_rows, [2400, 4200, 2760], 8.0)
    h.add_heading(doc, "36.2 官方下载入口", 2)
    sources = [
        ("Schmidt 2016", "https://www.nature.com/articles/nbt.3418"),
        ("Morgan GSE90056", "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE90056"),
        ("Moffitt 2016", "https://elifesciences.org/articles/13065"),
        ("Gupta 2024", "https://www.nature.com/articles/s41467-024-49920-8"),
        ("PRECISE278", "https://github.com/SBRG/precise-db"),
        ("DIAMOND", "https://github.com/bbuchfink/diamond"),
        ("Goodall 独立必需性", "https://journals.asm.org/doi/abs/10.1128/mbio.02096-17"),
    ]
    h.add_table(doc, ["来源", "官方入口"], sources, [2900, 6460], 8.1)
    h.add_heading(doc, "36.3 运行顺序", 2)
    h.add_number(doc, "安装 requirements.txt 中的 Python 包，并保证系统可调用 DIAMOND；压缩包已经保留 DIAMOND 的输入与输出，因此只复查统计时无需重新下载。")
    h.add_number(doc, "执行 bash run_all.sh。前七个脚本重建主分析和机制扩展，08 脚本完成本部分前 11 类分析，09 脚本解析直接同源结果并更新药靶表，10 脚本生成本报告。")
    h.add_number(doc, "先看 12_logs/analysis_completion_audit.tsv 是否全部 PASS，再看 10_tables 中每项统计的样本数、效应和 P 值。")
    h.add_number(doc, "写论文时使用 PNG/PDF 主图；所有原始数字从 TSV 表读取，不要从图片手工抄数。")

    h.add_heading(doc, "37. 所有新增输出文件", 1)
    outputs = [
        ("10_tables/independent_essentiality_validation.tsv", "四套独立标签验证"),
        ("07_models/crispri_guide_operon_hierarchical_models.tsv", "guide 随机截距与操纵子极性模型"),
        ("10_tables/growth_rate_oriC_adjustment_results.tsv", "生长率和 oriC 校正"),
        ("10_tables/condition_proteome_constraint_results.tsv", "22 条件蛋白组约束"),
        ("10_tables/multivariable_conditional_randomization_summary.tsv", "多变量条件随机化"),
        ("10_tables/hierarchical_project_condition_bootstrap_summary.tsv", "层级 bootstrap 区间"),
        ("10_tables/expression_variance_decomposition_results.tsv", "三层方差分解"),
        ("10_tables/post_transcriptional_layer_results.tsv", "半衰期、TE 和周转"),
        ("10_tables/network_centrality_results.tsv", "TRN/复合体网络中心性"),
        ("10_tables/cross_strain_constraint_validation.tsv", "MG1655/BW25113 复现"),
        ("10_tables/direct_human_protein_homology_screen_all_genes.tsv", "全基因直接人源同源结果"),
        ("10_tables/drug_target_bioinformatic_prioritization_proxies.tsv", "带人源风险的 325 候选排序"),
    ]
    h.add_table(doc, ["文件", "内容"], outputs, [5700, 3660], 7.8)

    h.add_heading(doc, "38. 最终科学结论与下一步", 1)
    conclusions = [
        ("主现象", "必需基因在已采样生理条件中的 RNA 表达空间更窄，且跨独立标签、协变量随机化、层级抽样和两个实验室菌株保持。"),
        ("蛋白层", "条件蛋白组也呈较弱但显著的约束，RNA—蛋白约束相关中等。"),
        ("机制层", "较低重复噪声、更紧 TE、网络中心性、复合体和进化保守性共同解释一部分现象；蛋白周转结果提示机制不是单方向。"),
        ("剂量层", "Silvis 中约束有预测信息，Hawkins guide 层不显著且受极性效应影响，因此不能称为普适真实剂量窗口。"),
        ("药靶层", "直接人源同源性显著重排候选；综合分只能用于后续优先级。"),
    ]
    h.add_table(doc, ["层面", "可以写进论文的限定结论"], conclusions, [1700, 7660], 8.6)
    h.add_callout(doc, "纯生信完成判断", "是。导师前面提出和后续可合理补充的公开数据型分析均已实际执行、留表、留图、留代码，并写清统计边界。再继续无限增加分类器或数据库不会自动增强因果性；下一次真正改变证据等级的步骤，是新的多档 CRISPRi 剂量—表达—适应度实验或专门的结构/化学药靶项目。", h.PALE_GREEN)
    h.add_heading(doc, "38.1 给导师汇报的一分钟版本", 2)
    h.add_body(doc, "第一，稳健性：主结论在四套独立必需性标签、多变量条件随机化、项目—条件层级 bootstrap、22 条件蛋白组以及 MG1655/BW25113 中都保持。")
    h.add_body(doc, "第二，机制性：必需基因表现为更低重复残差、更紧翻译效率变化和更高网络中心性，但蛋白周转并非全部同方向，说明这是多层调控结果。")
    h.add_body(doc, "第三，应用性：表达约束可以帮助解释部分 CRISPRi 敏感性；药靶候选已经过直接人源序列过滤，但仍需结构、化学和感染模型证据才能升级。")
    h.add_callout(doc, "最终推荐论文题目", "Growth-phase and environmental expression constraints predict perturbation-dependent dosage–fitness sensitivity of essential genes in Escherichia coli", h.PALE_BLUE)

    doc.core_properties.title = "大肠杆菌必需基因表达约束：穷尽式全生信分析终版报告与执行教程"
    doc.core_properties.subject = "独立标签、层级统计、蛋白组、转录后调控、网络、跨菌株与人源同源性筛查"
    doc.core_properties.keywords = "Escherichia coli; essential genes; expression constraint; CRISPRi; proteome; translation efficiency; cross-strain; drug target"
    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
