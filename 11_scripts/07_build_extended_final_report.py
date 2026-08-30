#!/usr/bin/env python3
"""Append the completed all-bioinformatics extension to the beginner report."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd
from docx import Document
from docx.enum.text import WD_BREAK

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "13_report/大肠杆菌必需基因表达约束_完整分析报告与执行教程.docx"
OUT = ROOT / "13_report/大肠杆菌必需基因表达约束_全生信分析终版报告与执行教程.docx"

spec = importlib.util.spec_from_file_location("report_helpers", ROOT / "11_scripts/05_build_chinese_report.py")
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)


def f(x, n=3):
    return f"{float(x):.{n}f}"


def sci(x):
    return f"{float(x):.2e}"


def main():
    doc = Document(BASE)
    # Update the opening block so readers immediately know this is the completed
    # non-wet-lab extension, while preserving the prior report's visual system.
    doc.paragraphs[5].text = "全生信分析终版报告与执行教程"
    h.set_font(doc.paragraphs[5].runs[0], size=15, bold=True, color=h.BLUE)
    doc.paragraphs[7].text = "从 584 个转录组、蛋白丰度、复合体、调控网络到两套 CRISPRi 的完整可复现证据链"
    h.set_font(doc.paragraphs[7].runs[0], size=12, color=h.GRAY)
    doc.paragraphs[13].text = "适用对象：刚入门的研究生；本终版已完成所有可获得的纯生信扩展分析，不要求湿实验才能复现"
    h.set_font(doc.paragraphs[13].runs[0], size=10.5, color=h.GRAY)

    replacements = {
        "13.3 最值得补的三个分析": "13.3 原计划中的三个纯生信扩展（现已全部完成）",
        "蛋白丰度校正：加入 PaxDB 或定量蛋白组，检验 RNA 约束是否独立于蛋白丰度。": "已完成：接入 PaxDb 6.1 综合蛋白丰度，检验 RNA 约束是否独立于蛋白丰度。",
        "蛋白复合体化学计量：用 EcoCyc/Complex Portal 标注复合体成员，检验多亚基复合体是否更受约束，并解释复制、翻译富集。": "已完成：接入 Complex Portal 多蛋白复合体，分析复合体成员、表达协同和蛋白/化学计量离散度。",
        "CRISPRi 不一致来源：比较两套实验的培养基、诱导强度、终点时间、guide 数量和基因覆盖；对共同基因做严格交集分析。": "已完成：对 Hawkins 与 Silvis 的 270 个共同基因、多个终点、共同子集和随机效应合并结果进行了异质性分析。",
        "13.4 最有价值的实验验证": "13.4 可选湿实验增强（不是本终版的完成条件）",
        "13.5 预计工作量": "13.5 原预计工作量（纯生信部分现已完成）",
    }
    for p in doc.paragraphs:
        if p.text in replacements:
            p.text = replacements[p.text]
            for r in p.runs:
                h.set_font(r)

    # Start the new completed-analysis part on a clean page.
    p = doc.add_paragraph()
    p.add_run().add_break(WD_BREAK.PAGE)
    h.add_heading(doc, "第二部分：所有纯生信扩展分析（已完成）", 1)
    h.add_callout(
        doc,
        "这一部分解决什么问题",
        "前半部分证明“必需基因的表达变化更受约束”。这一部分继续追问四件事：它是不是标签或低表达过滤造成的假象？蛋白、复合体和调控网络能解释多少？为什么两套 CRISPRi 结果不完全一致？这些特征在严格分组验证中到底能增加多少预测信息？",
        h.PALE_GREEN,
    )

    h.add_heading(doc, "14. 新增分析总览：现在到底做完了什么？", 1)
    h.add_body(doc, "新增分析不是简单多画四张图，而是补齐“稳健性—机制—外部验证异质性—可推广性”四层证据。共整合 4305 个表达基因、3747 个蛋白丰度、281 个可映射多蛋白复合体、3265 个有调控边的基因、115 个 iModulon，以及两套 CRISPRi 数据。")
    overview = [
        ("标签稳健性", "TL、LB、两者共识三套标签；五个表达阈值；四个波动指标", "60/60 个比较方向一致"),
        ("负对照", "在平均表达二十分位内随机打乱必需标签 2000 次", "MAD/OCER 均超出随机分布"),
        ("条件分层", "生长阶段、培养基、温度、培养方式、菌株", "16/16 个分层效应为负"),
        ("蛋白层", "PaxDb 6.1 综合蛋白丰度", "3747/4305 个基因有映射"),
        ("复合体", "Complex Portal 物理复合体和亚基化学计量", "281 个多蛋白复合体"),
        ("调控机制", "RegulonDB TRN、PRECISE iModulon 活性/权重", "3265 个基因有调控边"),
        ("进化保守性", "PRECISE 泛基因组 core/accessory/rare 注释", "2255 个基因标为 core"),
        ("CRISPRi 异质性", "共同基因、子集、终点、随机效应汇总", "Hawkins–Silvis 共同 270 基因"),
        ("严格预测", "按操纵子隔离训练集和测试集；重复 10×5 折", "约束和机制特征稳定增益"),
        ("功能与候选", "GO/KEGG 富集；核心必需基因证据排序", "56 个 FDR<0.05 条目"),
    ]
    h.add_table(doc, ["分析层", "具体做法", "产出"], overview, [1750, 4900, 2710], 8.4)
    h.add_callout(doc, "一句话结论", "必需基因较窄的跨条件表达变化是稳健现象，并能为 Silvis CRISPRi 敏感性和必需性判别提供额外信息；但它不是普适的真实剂量耐受窗口，Hawkins 数据显示明显实验体系异质性。", h.PALE_GOLD)

    h.add_heading(doc, "15. 新增数据库：是什么、怎么下载、用来干什么", 1)
    h.add_heading(doc, "15.1 PaxDb：把 RNA 层补到蛋白层", 2)
    h.add_body(doc, "PaxDb 是跨物种的蛋白丰度数据库。它把多个定量蛋白组实验整合为统一的 ppm（parts per million）丰度。ppm 可以理解为：在一百万份可检测蛋白分子中，这个蛋白大约占多少份。我们使用 E. coli K-12 MG1655（NCBI taxon 511145）的 whole-organism integrated 文件。")
    h.add_equation(doc, "ProteinAbundance(g) = PaxDb integrated abundance in ppm", "随后计算 log10(ppm)，因为蛋白丰度跨越多个数量级。1000 ppm 的 log10 值是 3，10 ppm 的 log10 值是 1。")
    h.add_number(doc, "打开 https://pax-db.org/download。")
    h.add_number(doc, "选择 E. coli K-12 MG1655（511145）和 integrated whole-organism 文件。")
    h.add_number(doc, "用 STRING ID 中的 b-number（例如 511145.b3495）直接映射表达矩阵。")
    h.add_body(doc, "用途：检验“必需基因波动小”是不是仅仅因为其蛋白更丰富；并在 CRISPRi 模型中把蛋白丰度作为基线信息。")

    h.add_heading(doc, "15.2 Complex Portal：蛋白到底和谁组成机器", 2)
    h.add_body(doc, "Complex Portal 是人工整理的蛋白复合体资源。复合体不是简单的基因集合，而是多个蛋白亚基按一定比例组成的分子机器，例如核糖体、呼吸链复合体和 DNA 复制/修复复合体。我们下载 taxon 83333 的 ComplexTAB 文件，解析 UniProt 号和括号中的化学计量。")
    h.add_number(doc, "打开 https://www.ebi.ac.uk/complexportal/download。")
    h.add_number(doc, "下载 Escherichia coli K-12（83333.tsv）。")
    h.add_number(doc, "用压缩包自带的 UniProt mapping 把 P0A… 等蛋白号转换为 b-number。")
    h.add_body(doc, "用途：检验必需基因是否更常位于复合体中，以及复合体亚基是否在 RNA 表达和蛋白/化学计量比例上更协调。")

    h.add_heading(doc, "15.3 iModulon 与转录调控网络：谁在调这些基因", 2)
    h.add_body(doc, "iModulon 是通过独立成分分析从大量表达数据中分解出的协同变化基因模块。M 矩阵描述每个基因在每个模块中的权重，A 矩阵描述每个模块在每个样本中的活性。RegulonDB 转录调控网络则记录“哪个转录因子调哪个基因、是激活还是抑制、证据强度如何”。这些文件已经在 PRECISE 压缩包内部，不需要额外下载。")
    h.add_equation(doc, "z(g,k) = [M(g,k) − mean_g M(g,k)] / sd_g M(g,k)", "对每个 iModulon k 内的基因权重标准化。本项目用 |z|≥3 作为保守的“强负载”启发式阈值；它不是数据库官方成员阈值。")
    h.add_equation(doc, "ActivityExposure(g) = max_k {|z(g,k)| × MAD[A(k,·)]}", "如果一个基因强烈负载在活性变化很大的模块上，它的调控暴露值会更高。")

    h.add_heading(doc, "15.4 泛基因组、GO 和 KEGG：进化与功能解释", 2)
    h.add_body(doc, "泛基因组把许多 E. coli 基因组放在一起比较：core 表示广泛保留，accessory/rare 表示只在部分菌株出现。GO 用标准术语描述分子功能、生物过程和细胞位置；KEGG 用 pathway/module ID 描述代谢和功能模块。它们用于回答：表达最受约束的基因是否集中在翻译、DNA 维护、细胞包膜等功能中。")

    h.add_heading(doc, "16. 新增分析的公式与计算流程", 1)
    h.add_heading(doc, "16.1 复合体内表达协同性", 2)
    h.add_equation(doc, "Coordination(C) = median_{i<j, i,j∈C} Spearman[x(i,·), x(j,·)]", "先计算同一复合体内任意两个亚基跨 288 条件的 Spearman 相关，再取所有亚基对的中位数。越接近 1，表示转录变化越同步。")
    h.add_heading(doc, "16.2 蛋白/化学计量离散度", 2)
    h.add_equation(doc, "StoichDispersion(C) = sd_i {log10[Protein(i)] − log10[Stoichiometry(i)]}", "先把每个亚基的蛋白丰度除以复合体中所需份数，再在复合体内计算离散程度。值越小，蛋白供给越接近共同的化学计量尺度。")
    h.add_heading(doc, "16.3 标签置换负对照", 2)
    h.add_body(doc, "如果必需基因标签只是在捕捉高表达基因，那么在相同平均表达层内随机交换标签后，也可能出现相似差异。为此先把基因按平均表达分成 20 组，只在每组内部打乱 essential/nonessential 标签，再重新计算中位数差，重复 2000 次。")
    h.add_equation(doc, "p_empirical = [1 + #{|Δ_perm| ≥ |Δ_observed|}] / (2000 + 1)", "加 1 可以避免得到不合理的零 P 值；本分析最小可报告经验 P 值为 1/2001≈0.0005。")

    h.add_heading(doc, "16.4 两套 CRISPRi 的随机效应合并", 2)
    h.add_equation(doc, "z_d = atanh(ρ_d),   Var(z_d) ≈ 1/(n_d−3)", "先把每个数据集的 Spearman ρ 转成 Fisher z，再按样本量和数据集间方差加权。")
    h.add_equation(doc, "I² = max{0, (Q−df)/Q} × 100%", "I² 表示总差异中有多少比例来自数据集之间的真实异质性，而不是抽样误差。只有两套数据时，I² 只能作为警示，不能当成稳定总体规律。")

    h.add_heading(doc, "16.5 为什么预测必须按操纵子分组", 2)
    h.add_body(doc, "如果同一操纵子的基因一部分进入训练集、一部分进入测试集，模型可能只是记住共同启动子和共表达模式，成绩会虚高。本项目用 StratifiedGroupKFold：保持 essential/nonessential 比例的大致平衡，同时保证一个操纵子的全部基因只出现在训练或测试的一边。")
    metrics = [
        ("AUROC", "随机抽取一个必需和一个非必需基因，模型把必需基因排得更高的概率；0.5≈随机，1=完美"),
        ("AUPRC", "在必需基因比例较低时更关注阳性检出质量；应与阳性基线比例一起理解"),
        ("Brier", "预测概率与真实 0/1 的均方误差；越小表示概率更准"),
        ("MCC", "综合 TP、TN、FP、FN 的分类相关系数；类别不平衡时比准确率更可靠"),
    ]
    h.add_table(doc, ["指标", "通俗解释"], metrics, [1800, 7560], 9.0)

    h.add_heading(doc, "17. 机制层结果：蛋白、复合体、调控和保守性", 1)
    h.add_figure(doc, "Figure7_protein_and_complex_mechanisms.png", "图 7｜蛋白丰度、复合体成员关系与复合体内协同。", 6.25)
    h.add_heading(doc, "17.1 必需基因的蛋白丰度确实更高", 2)
    h.add_body(doc, "PaxDb 映射到 3747 个基因。核心必需基因 log10(ppm) 中位数为 2.408，约等于 256 ppm；高可信非必需基因为 1.029，约 10.7 ppm。两组中位数相差 1.379 个 log10 单位，P=1.70×10⁻⁶⁰。这说明蛋白丰度是必须控制的重要混杂因素。")
    h.add_body(doc, "但加入蛋白丰度后，essential 对 adjusted MAD 的回归系数仍为 −0.118（P=1.58×10⁻³⁷），对 adjusted OCER 为 −0.280（P=1.34×10⁻⁴⁴）。因此主现象不能被“必需蛋白只是更丰富”完全解释。")

    h.add_heading(doc, "17.2 必需基因更常出现在多蛋白复合体和泛基因组核心中", 2)
    h.add_body(doc, "42.2% 的核心必需基因属于至少一个可映射多蛋白复合体，而高可信非必需基因为 16.1%；Fisher OR=3.79，P=8.77×10⁻²⁶。91.4% 的核心必需基因属于泛基因组 core，而非必需基因为 50.9%；OR=10.25，P=6.09×10⁻⁵²。")
    h.add_body(doc, "这两项结果支持一个合理机制：许多必需基因既处在进化上广泛保留的基础功能中，又参与多亚基分子机器。但这是关联解释，不是证明“复合体成员身份导致表达约束”。")

    h.add_heading(doc, "17.3 复合体出现一个值得写进讨论的反直觉结果", 2)
    h.add_body(doc, "含核心必需亚基的复合体，RNA 层的亚基对表达相关中位数反而较低：0.448 对 0.718，FDR=2.59×10⁻⁹；但蛋白丰度除以化学计量份数后的 log10 离散度更小：0.248 对 0.469，FDR=1.00×10⁻⁴。")
    h.add_callout(doc, "怎么理解", "不能简单说“必需复合体所有亚基都一起转录”。更可能的情况是：不同亚基在 RNA 层允许由不同机制调节，但最终蛋白供给相对化学计量更紧。蛋白翻译和降解可能缓冲 RNA 差异。由于复合体大小、缺失丰度和注释完整性会影响结果，这一解释应写成假设，不写成因果定论。", h.PALE_GOLD)

    h.add_heading(doc, "17.4 调控网络解释了部分变异，但没有消除 essential 效应", 2)
    h.add_body(doc, "核心必需基因的独立上游调控因子中位数为 3，非必需基因为 2；但必需基因的最大 iModulon 绝对 z 负载更小（2.269 对 3.159）。这提示必需基因并不是“没人调控”，而是较少被单一、高振幅表达模块强烈支配。")
    h.add_body(doc, "在同时加入平均表达、基因长度、核糖体注释、蛋白丰度、上游调控数、iModulon 负载、复合体成员和泛基因组 core 后，essential 系数仍为：adjusted MAD −0.0719（P=4.09×10⁻²⁶），adjusted OCER −0.1684（P=4.50×10⁻³²）。机制变量能解释一部分，但不是全部。")

    h.add_heading(doc, "18. 稳健性终审：换标签、换阈值、换条件会怎样？", 1)
    h.add_figure(doc, "Figure8_sensitivity_and_negative_controls.png", "图 8｜标签/阈值敏感性、分层置换负对照和条件分层效应。", 6.25)
    h.add_heading(doc, "18.1 三套标签 × 五个阈值 × 四个指标", 2)
    h.add_body(doc, "分别使用 TL 标签、LB 标签和 TL+LB 共识标签；再依次要求基因中位 log2(TPM)≥无限制、0、1、2、3；每种组合比较 adjusted MAD、adjusted OCER、adjusted IQR 和 Q90−Q10 残差。60 个检验中，必需基因减非必需基因的效应方向全部为负。")
    h.add_body(doc, "这一步说明结论不依赖某一个 Goodall 表、不依赖把低表达基因留在或删掉，也不依赖只用 MAD/OCER 两个特定定义。")
    h.add_heading(doc, "18.2 2000 次表达分层置换", 2)
    h.add_body(doc, "adjusted MAD 的实际中位数差为 −0.0735，而随机标签分布均值为 0.0013，实际值离随机均值 −8.94 个标准差；adjusted OCER 实际差 −0.1688，离随机均值 −9.95 个标准差。两者经验双侧 P 均为 0.0005。")
    h.add_heading(doc, "18.3 不同条件子集", 2)
    h.add_body(doc, "在可形成至少 8 个独立条件的生长阶段、培养基、温度、培养方式和菌株层级中，一共得到 16 个 MAD/OCER 分层比较，16 个方向全部为负。多数层级显著；仅 12 个 stationary 条件中的 OCER 效应较弱且不显著（FDR≈0.138）。")
    h.add_callout(doc, "正确表述", "整体方向非常稳健，但小样本 stationary 子集的不显著结果仍应保留。‘不显著’不等于方向相反，而是现有 12 个条件无法精确估计该层级的 OCER 差异。", h.PALE_BLUE)

    h.add_heading(doc, "19. 两套 CRISPRi 为什么不一致？", 1)
    h.add_figure(doc, "Figure9_crispri_heterogeneity_and_prediction.png", "图 9｜共同基因终点一致性、两套数据的约束相关和 Silvis 分组预测。", 6.25)
    h.add_heading(doc, "19.1 共同基因说明两套实验不是完全无关", 2)
    h.add_body(doc, "Hawkins 与 Silvis 共有 270 个基因。在共同基因中，Hawkins strong loss 与 Silvis induced loss 的 Spearman ρ=0.518（P=6.08×10⁻²⁰）；Hawkins AUC loss 与 Silvis induced loss 的 ρ=0.537。它们都在测敲低后生长损失，但终点并不相同。")
    h.add_heading(doc, "19.2 真正异质的是“约束指标能否解释适应度损失”", 2)
    crispri_rows = [
        ("Hawkins", "adjusted MAD", "−0.030", "不显著"),
        ("Hawkins", "adjusted OCER", "−0.071", "不显著"),
        ("Silvis", "adjusted MAD", "−0.465", "显著"),
        ("Silvis", "adjusted OCER", "−0.473", "显著"),
    ]
    h.add_table(doc, ["数据集", "约束指标", "与主适应度损失的 ρ", "判断"], crispri_rows, [1800, 2100, 3000, 2460], 8.8)
    h.add_body(doc, "随机效应合并 adjusted MAD 得到 ρ=−0.262，但 95% CI 为 −0.625 到 0.194，I²=97.5%；adjusted OCER 合并 ρ=−0.285，CI −0.621 到 0.139，I²=97.1%。置信区间跨 0，而且异质性极高，所以不能宣称跨 CRISPRi 体系存在统一效应。")
    h.add_heading(doc, "19.3 哪些信息反而更跨数据集", 2)
    h.add_body(doc, "蛋白丰度与两套主适应度损失均为正相关：Hawkins ρ=0.353，Silvis ρ=0.246；随机效应合并 ρ=0.295，95% CI 0.188–0.396。复合体成员身份也与两套损失均为正，但 I²=86.3%，仍有明显强度差异。")
    h.add_callout(doc, "最合理解释", "Hawkins 用错配 guide 构造连续抑制强度，Silvis 更接近诱导/未诱导的 pooled growth 对比；guide 活性、培养环境、终点时间和极性效应会改变“自然表达约束”与实验敲低的映射。当前数据支持实验体系依赖，不支持把某一套结果删掉。", h.PALE_GOLD)

    h.add_heading(doc, "20. 严格预测：这些特征到底增加多少信息？", 1)
    h.add_figure(doc, "Figure10_interpretable_grouped_prediction.png", "图 10｜按操纵子分组的必需性预测：AUROC、AUPRC 和 Brier 误差。", 6.25)
    h.add_heading(doc, "20.1 必需性预测不是文章主线，但可作为信息增益检验", 2)
    prediction_rows = [
        ("Baseline", "表达、长度、核糖体、COG", "0.880", "0.534", "0.135", "0.401"),
        ("+ Constraint", "Baseline + adjusted MAD/OCER", "0.905", "0.610", "0.119", "0.450"),
        ("Full", "+ 蛋白、调控、iModulon、复合体、泛基因组", "0.917", "0.623", "0.109", "0.485"),
    ]
    h.add_table(doc, ["模型", "信息", "AUROC", "AUPRC", "Brier", "MCC"], prediction_rows, [1200, 3860, 1050, 1050, 1050, 1150], 8.1)
    h.add_body(doc, "与 baseline 相比，加入约束后 AUROC 每折中位提高 0.0239、AUPRC 提高 0.0846，50/50 折 AUROC 和 AUPRC 均提高；Full 模型 AUROC 中位提高 0.0356、AUPRC 提高 0.1002，也在 50/50 折提高。")
    h.add_body(doc, "这说明表达约束不是平均表达和基因功能类别的完全重复信息。但模型使用的是已有必需性标签，不能代替新菌株/新环境下的实验判定，也不应把 AUROC 当成生物机制证据。")

    h.add_heading(doc, "20.2 Silvis 适应度预测的消融实验", 2)
    silvis_rows = [
        ("Expression only", "0.330", "0.184"),
        ("+ Constraints", "0.594", "0.168"),
        ("+ All mechanisms", "0.584", "0.168"),
    ]
    h.add_table(doc, ["模型", "测试集 Spearman 中位数", "RMSE 中位数"], silvis_rows, [3000, 3300, 3060], 8.8)
    h.add_body(doc, "在 200 次按操纵子划分的训练/测试中，加入约束的 Spearman 中位增益为 0.268，200/200 次为正；RMSE 中位降低 0.0171，198/200 次改善。把所有机制变量继续加入后没有超过“表达+约束”模型，说明当前 Silvis 终点的主要增量信息来自约束指标，而不是堆更多特征。")

    h.add_heading(doc, "21. 功能富集和核心必需基因证据排序", 1)
    h.add_heading(doc, "21.1 GO/KEGG 富集", 2)
    h.add_body(doc, "先把 adjusted MAD 和 adjusted OCER 反向标准化，构造仅用于排序的 constraint score，再取最高 10% 基因做单侧 Fisher 富集。在 1201 个满足大小要求的 GO/KEGG 条目中，56 个经 BH 校正后 FDR<0.05。显著条目包括 ATP binding、tRNA aminoacylation for protein translation、aminoacyl-tRNA ligase activity、DNA binding、外膜装配以及 KEGG pathway map00970。")
    h.add_body(doc, "富集结果说明低自由度基因集中于能量利用、翻译、DNA 相关和细胞包膜基础过程。但 ATP binding、cytosol 等条目非常宽泛，论文正文应优先展示生物学清晰且相互不冗余的条目，完整结果放补充表。")
    h.add_heading(doc, "21.2 候选排序怎么构造", 2)
    h.add_equation(doc, "Priority = 0.50×ConstraintRank + 0.30×CRISPRiRank + 0.20×MechanismRank", "只在 325 个已知核心必需基因内部排序。ConstraintRank 越受约束越高；CRISPRiRank 使用 Silvis 损失；MechanismRank 综合复合体成员、调控数和泛基因组 core。缺失证据按中性 0.5 处理，并另给 evidence completeness。")
    top = pd.read_csv(ROOT / "10_tables/core_essential_integrated_candidate_ranking.tsv", sep="\t").head(15)
    rows = []
    for _, r in top.iterrows():
        rows.append((r.b_number, r.gene_name, str(r.gene_product)[:52], f(r.integrated_priority_score, 3), f(r.evidence_completeness, 2)))
    h.add_table(doc, ["b-number", "基因", "功能", "综合分", "证据完整度"], rows, [1200, 1150, 4460, 1250, 1300], 8.0)
    h.add_callout(doc, "重要限制", "这张表是“后续研究优先级”，不是药物靶点清单。药物靶点还需要可成药口袋、细菌/宿主选择性、通透性、耐药风险和体内感染模型等证据；本项目没有用表达约束替代这些步骤。", h.PALE_RED)

    h.add_heading(doc, "22. 现在可以下什么结论，不能下什么结论", 1)
    conclusions = [
        ("可以", "核心必需基因在已采样条件中的表达波动和观察范围更小；多种校正、标签、阈值、条件分层和负对照都支持。"),
        ("可以", "表达约束在 Silvis CRISPRi 中显著增加适应度损失预测信息。"),
        ("可以", "蛋白丰度、复合体、调控结构和进化保守性解释了部分差异，但 essential 效应仍存在。"),
        ("需要限定", "表达约束与 CRISPRi 剂量敏感性的关系具有数据集/实验体系依赖性。"),
        ("不能", "把 OCER 当成真实最低/最高耐受表达边界。"),
        ("不能", "把综合候选分直接称为药物靶点概率或临床成功概率。"),
        ("不能", "根据二次分析宣称复合体化学计量或某个转录因子造成了表达约束。"),
    ]
    h.add_table(doc, ["判断", "完整说法"], conclusions, [1750, 7610], 8.7)
    h.add_callout(doc, "终版论文主张", "Across diverse physiological conditions, core-essential E. coli genes occupy a more constrained observed expression space. This signal is robust to abundance, annotation, condition composition and gene-dependency controls, contributes to grouped prediction of essentiality and Silvis CRISPRi fitness loss, but shows strong between-assay heterogeneity and therefore should not be interpreted as a universal dosage-tolerance window.", h.PALE_BLUE)

    h.add_heading(doc, "23. 所有输出文件和一键复现", 1)
    h.add_body(doc, "项目根目录执行 bash run_all.sh。脚本会按顺序重建标签、表达矩阵、阶段分析、CRISPRi 终点、稳健性、机制整合和终版报告。主要新增输出如下。")
    output_rows = [
        ("06_metrics/integrated_gene_features.tsv", "4305 个基因的表达、蛋白、调控、iModulon、复合体、泛基因组和 CRISPRi 总表"),
        ("10_tables/label_and_expression_threshold_sensitivity.tsv", "60 个标签/阈值/指标敏感性检验"),
        ("10_tables/negative_control_permutation_summary.tsv", "2000 次表达分层置换摘要"),
        ("10_tables/condition_stratified_constraint_effects.tsv", "不同条件层级的效应方向和 FDR"),
        ("07_models/mechanism_adjusted_clustered_models.tsv", "加入蛋白和机制变量后的操纵子聚类回归"),
        ("10_tables/complex_level_coordination.tsv", "281 个复合体的转录协同和化学计量离散"),
        ("10_tables/crispri_harmonized_heterogeneity.tsv", "Hawkins/Silvis 子集、终点和预测因子相关"),
        ("10_tables/crispri_two_dataset_random_effects_meta.tsv", "两数据集随机效应合并与 I²"),
        ("07_models/essentiality_operon_grouped_cv.tsv", "10×5 折必需性预测原始成绩"),
        ("07_models/silvis_mechanistic_grouped_cv.tsv", "200 次 Silvis 消融预测原始成绩"),
        ("10_tables/GO_KEGG_constraint_enrichment.tsv", "1201 个 GO/KEGG 富集检验"),
        ("10_tables/core_essential_integrated_candidate_ranking.tsv", "325 个核心必需基因证据排序"),
    ]
    h.add_table(doc, ["文件", "用途"], output_rows, [4300, 5060], 7.9)
    h.add_body(doc, "如果只想重新跑新增分析：")
    h.add_equation(doc, "PYTHONPATH=/tmp/ecoli_statsmodels python 11_scripts/06_full_bioinformatics_extension.py", "正式环境中安装 requirements.txt 后通常不需要手工设置 PYTHONPATH。")
    h.add_body(doc, "数据下载地址、版本和 SHA-256 见 README_中文.md 与 12_logs/download_sha256.txt。PaxDb 和 Complex Portal 文件保留在 01_raw_data 中，PRECISE 压缩包内部机制文件已经提取到 01_raw_data/mechanism。")

    h.add_heading(doc, "24. 建议论文结构与答辩讲法", 1)
    paper = [
        ("Figure 1", "数据质量、样本和必需性标签"),
        ("Figure 2–3", "主现象与平均表达/多变量校正"),
        ("Figure 4", "生长阶段和营养限制复现"),
        ("Figure 5", "两套 CRISPRi 外部验证"),
        ("Figure 6", "留一项目、表达匹配和功能富集"),
        ("Figure 7", "蛋白、复合体和机制层解释"),
        ("Figure 8", "标签、阈值、负对照和条件分层终审"),
        ("Figure 9", "CRISPRi 共同基因与异质性"),
        ("Figure 10", "按操纵子分组的信息增益检验"),
    ]
    h.add_table(doc, ["图", "论文中回答的问题"], paper, [1800, 7560], 8.8)
    h.add_heading(doc, "24.1 向导师汇报的三句话", 2)
    h.add_number(doc, "现象层：必需基因不是简单“表达高”，而是在控制表达高度后仍具有更低的跨条件表达自由度。")
    h.add_number(doc, "功能层：该约束能稳定增加 Silvis CRISPRi 和必需性分组预测信息，但 Hawkins 阴性结果要求把结论限定为实验体系依赖。")
    h.add_number(doc, "机制层：复合体、蛋白丰度、调控结构和进化保守性解释了部分差异；它们提供可检验机制假设，但目前不冒充因果。")
    h.add_heading(doc, "24.2 纯生信部分是否已经完成？", 2)
    h.add_callout(doc, "完成判断", "是。以当前公开且可映射的数据为边界，主分析、独立阶段复现、两套 CRISPRi、标签/阈值/条件敏感性、负对照、蛋白丰度、复合体、调控网络、iModulon、泛基因组、GO/KEGG、严格分组预测和候选排序均已完成。继续增加更多模型的边际价值已低于解决当前生物学异质性的价值。", h.PALE_GREEN)
    h.add_body(doc, "如果以后允许湿实验，最佳增强仍是多档 CRISPRi 剂量—表达—适应度曲线；但它是把“observed constraint”升级为“causal dosage tolerance”的下一阶段，不是本次纯生信项目未完成的欠账。")

    h.add_heading(doc, "附录 E：新增数据源", 1)
    sources = [
        ("PaxDb downloads", "https://pax-db.org/download"),
        ("Complex Portal downloads", "https://www.ebi.ac.uk/complexportal/download"),
        ("Complex Portal data access guide", "https://www.ebi.ac.uk/training/online/courses/complex-portal-quick-tour/getting-data-from-complex-portal/"),
        ("Schmidt et al. quantitative E. coli proteome", "https://www.nature.com/articles/nbt.3418"),
        ("EcoCyc current database paper", "https://pmc.ncbi.nlm.nih.gov/articles/PMC12707148/"),
        ("PRECISE-MG1655 Zenodo", "https://zenodo.org/records/15665275"),
    ]
    h.add_table(doc, ["来源", "入口"], sources, [3700, 5660], 8.2)

    doc.core_properties.title = "大肠杆菌必需基因表达约束：全生信分析终版报告与执行教程"
    doc.core_properties.subject = "表达约束、蛋白丰度、复合体、调控网络、CRISPRi 异质性与严格分组预测"
    doc.core_properties.keywords = "Escherichia coli; essential genes; expression constraint; PaxDb; Complex Portal; iModulon; CRISPRi"
    doc.save(OUT)
    print(OUT)


if __name__ == "__main__":
    main()
