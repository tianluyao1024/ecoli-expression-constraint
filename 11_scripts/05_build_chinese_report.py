#!/usr/bin/env python3
"""Build the detailed Chinese beginner-facing analysis report."""

from pathlib import Path
from datetime import date
import math

import pandas as pd
from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.shared import Inches, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "13_report"
OUT.mkdir(exist_ok=True)
REPORT = OUT / "大肠杆菌必需基因表达约束_完整分析报告与执行教程.docx"

FONT = "Noto Sans CJK SC"
NAVY = "17365D"
BLUE = "2E74B5"
DARK_BLUE = "1F4D78"
LIGHT_BLUE = "E8EEF5"
PALE_BLUE = "F3F7FB"
PALE_GOLD = "FFF4CE"
PALE_GREEN = "E2F0D9"
PALE_RED = "FCE4D6"
GRAY = "666666"
GRID = "C7D3E3"


def set_font(run, size=None, bold=None, color=None, italic=None, font=FONT):
    run.font.name = font
    run._element.get_or_add_rPr().rFonts.set(qn("w:ascii"), font)
    run._element.get_or_add_rPr().rFonts.set(qn("w:hAnsi"), font)
    run._element.get_or_add_rPr().rFonts.set(qn("w:eastAsia"), font)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if italic is not None:
        run.italic = italic
    if color is not None:
        run.font.color.rgb = RGBColor.from_string(color)


def shade_cell(cell, fill):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = tcPr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        tcPr.append(shd)
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=80, start=120, bottom=80, end=120):
    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcMar = tcPr.first_child_found_in("w:tcMar")
    if tcMar is None:
        tcMar = OxmlElement("w:tcMar")
        tcPr.append(tcMar)
    for m, v in [("top", top), ("start", start), ("bottom", bottom), ("end", end)]:
        node = tcMar.find(qn(f"w:{m}"))
        if node is None:
            node = OxmlElement(f"w:{m}")
            tcMar.append(node)
        node.set(qn("w:w"), str(v))
        node.set(qn("w:type"), "dxa")


def set_table_geometry(table, widths_dxa):
    total = sum(widths_dxa)
    table.autofit = False
    table.alignment = WD_TABLE_ALIGNMENT.LEFT
    tblPr = table._tbl.tblPr
    tblW = tblPr.find(qn("w:tblW"))
    if tblW is None:
        tblW = OxmlElement("w:tblW")
        tblPr.append(tblW)
    tblW.set(qn("w:w"), str(total))
    tblW.set(qn("w:type"), "dxa")
    tblInd = tblPr.find(qn("w:tblInd"))
    if tblInd is None:
        tblInd = OxmlElement("w:tblInd")
        tblPr.append(tblInd)
    tblInd.set(qn("w:w"), "120")
    tblInd.set(qn("w:type"), "dxa")
    grid = table._tbl.tblGrid
    for child in list(grid):
        grid.remove(child)
    for width in widths_dxa:
        col = OxmlElement("w:gridCol")
        col.set(qn("w:w"), str(width))
        grid.append(col)
    for row in table.rows:
        for i, cell in enumerate(row.cells):
            tcPr = cell._tc.get_or_add_tcPr()
            tcW = tcPr.find(qn("w:tcW"))
            if tcW is None:
                tcW = OxmlElement("w:tcW")
                tcPr.append(tcW)
            tcW.set(qn("w:w"), str(widths_dxa[i]))
            tcW.set(qn("w:type"), "dxa")
            set_cell_margins(cell)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def repeat_header(row):
    trPr = row._tr.get_or_add_trPr()
    tblHeader = OxmlElement("w:tblHeader")
    tblHeader.set(qn("w:val"), "true")
    trPr.append(tblHeader)


def add_table(doc, headers, rows, widths, font_size=9.2):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    set_table_geometry(table, widths)
    for i, text in enumerate(headers):
        cell = table.rows[0].cells[i]
        shade_cell(cell, LIGHT_BLUE)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(str(text))
        set_font(r, font_size, True, NAVY)
    repeat_header(table.rows[0])
    for row in rows:
        cells = table.add_row().cells
        for i, value in enumerate(row):
            p = cells[i].paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if i == 0 else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(str(value))
            set_font(r, font_size)
    set_table_geometry(table, widths)
    doc.add_paragraph().paragraph_format.space_after = Pt(1)
    return table


def add_heading(doc, text, level=1):
    p = doc.add_paragraph(style=f"Heading {level}")
    p.add_run(text)
    return p


def add_body(doc, text, bold_lead=None):
    p = doc.add_paragraph()
    if bold_lead and text.startswith(bold_lead):
        r = p.add_run(bold_lead)
        set_font(r, bold=True, color=NAVY)
        r = p.add_run(text[len(bold_lead):])
        set_font(r)
    else:
        r = p.add_run(text)
        set_font(r)
    return p


def add_bullet(doc, text, level=0):
    p = doc.add_paragraph(style="List Bullet" if level == 0 else "List Bullet 2")
    p.paragraph_format.left_indent = Inches(0.375 + 0.25 * level)
    p.paragraph_format.first_line_indent = Inches(-0.188)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    set_font(p.add_run(text))
    return p


def add_number(doc, text):
    p = doc.add_paragraph(style="List Number")
    p.paragraph_format.left_indent = Inches(0.375)
    p.paragraph_format.first_line_indent = Inches(-0.188)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.25
    set_font(p.add_run(text))
    return p


def add_equation(doc, equation, explanation=None):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(4)
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), PALE_BLUE)
    pPr.append(shd)
    r = p.add_run(equation)
    set_font(r, size=11.5, bold=True, color=NAVY, font="DejaVu Serif")
    if explanation:
        q = doc.add_paragraph()
        q.alignment = WD_ALIGN_PARAGRAPH.CENTER
        q.paragraph_format.space_after = Pt(7)
        set_font(q.add_run(explanation), size=9.5, color=GRAY)


def add_callout(doc, label, text, fill=PALE_GOLD):
    table = doc.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    set_table_geometry(table, [9360])
    shade_cell(table.cell(0, 0), fill)
    trPr = table.rows[0]._tr.get_or_add_trPr()
    cant_split = OxmlElement("w:cantSplit")
    trPr.append(cant_split)
    p = table.cell(0, 0).paragraphs[0]
    set_font(p.add_run(label + "  "), bold=True, color=NAVY)
    set_font(p.add_run(text))
    doc.add_paragraph().paragraph_format.space_after = Pt(1)


def add_figure(doc, filename, caption, width=6.3):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(str(ROOT / "09_figures" / filename), width=Inches(width))
    c = doc.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    c.paragraph_format.space_before = Pt(3)
    c.paragraph_format.space_after = Pt(9)
    set_font(c.add_run(caption), size=9.5, color=GRAY)


def page_number(paragraph):
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    run = paragraph.add_run("第 ")
    set_font(run, size=9, color=GRAY)
    fldChar1 = OxmlElement("w:fldChar")
    fldChar1.set(qn("w:fldCharType"), "begin")
    instrText = OxmlElement("w:instrText")
    instrText.set(qn("xml:space"), "preserve")
    instrText.text = " PAGE "
    fldChar2 = OxmlElement("w:fldChar")
    fldChar2.set(qn("w:fldCharType"), "end")
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    set_font(paragraph.add_run(" 页"), size=9, color=GRAY)


def configure_styles(doc):
    section = doc.sections[0]
    section.page_width = Inches(8.5)
    section.page_height = Inches(11)
    section.top_margin = Inches(1)
    section.bottom_margin = Inches(1)
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)
    section.header_distance = Inches(0.492)
    section.footer_distance = Inches(0.492)
    section.different_first_page_header_footer = True
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
    normal.font.size = Pt(11)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.25
    for level, size, color, before, after in [
        (1, 16, BLUE, 18, 10), (2, 13, BLUE, 14, 7), (3, 12, DARK_BLUE, 10, 5)
    ]:
        style = doc.styles[f"Heading {level}"]
        style.font.name = FONT
        style._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        style.font.size = Pt(size)
        style.font.bold = True
        style.font.color.rgb = RGBColor.from_string(color)
        style.paragraph_format.space_before = Pt(before)
        style.paragraph_format.space_after = Pt(after)
        style.paragraph_format.keep_with_next = True
    for name in ["List Bullet", "List Bullet 2", "List Number"]:
        style = doc.styles[name]
        style.font.name = FONT
        style._element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
        style.font.size = Pt(11)
    header = section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.LEFT
    set_font(header.add_run("大肠杆菌必需基因表达约束研究｜完整分析报告"), size=9, color=GRAY)
    page_number(section.footer.paragraphs[0])


def add_cover(doc):
    for _ in range(5):
        doc.add_paragraph()
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run("完整分析报告与执行教程"), size=12, bold=True, color=BLUE)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(10)
    set_font(p.add_run("大肠杆菌必需基因的\n跨条件表达约束与 CRISPRi 敏感性"), size=28, bold=True, color=NAVY)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(p.add_run("从 584 个转录组样本到两套独立扰动数据的可复现证据链"), size=14, color=DARK_BLUE)
    for _ in range(4):
        doc.add_paragraph()
    add_table(doc, ["项目状态", "完成内容", "分析日期"], [["已完成第一版全流程", "主分析＋阶段分析＋外部验证＋稳健性分析", "2026-08-23"]], [2200, 4460, 2700], 9.5)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.space_before = Pt(16)
    set_font(p.add_run("适用对象：刚入门的研究生；可用于向导师汇报、继续完善论文和复现实验"), size=10.5, color=GRAY)


def main():
    doc = Document()
    configure_styles(doc)
    add_cover(doc)

    navigation_heading = add_heading(doc, "阅读导航", 1)
    navigation_heading.paragraph_format.page_break_before = True
    add_body(doc, "这份报告不是只给出一个结论，而是把整个研究拆成“科学问题—数据—公式—计算—统计检验—结果—边界—下一步”八个环节。第一次阅读建议先看第 1、2、10、11 节；真正开始复现时，再按第 4 至第 9 节逐步操作。")
    toc_rows = [
        ("1", "先说结论：课题做出来了吗？"), ("2", "整体到底完成了哪些分析？"),
        ("3", "从零理解核心概念"), ("4", "数据来源、下载方式和每个数据的用途"),
        ("5", "数据整理与质量控制"), ("6", "主分析：跨条件表达约束"),
        ("7", "如何排除平均表达造成的假象"), ("8", "生长阶段与营养限制分析"),
        ("9", "CRISPRi 外部验证"), ("10", "实际结果与图表解读"),
        ("11", "哪些结论能写，哪些不能写"), ("12", "复现操作与文件说明"),
        ("13", "下一步论文和实验方案"), ("附录", "术语、字段和参考文献")]
    add_table(doc, ["编号", "内容"], toc_rows, [1100, 8260], 9.6)

    add_heading(doc, "1. 先说结论：课题做出来了吗？", 1)
    add_callout(doc, "最终判断", "第一版完整计算已经做完。最核心的“必需基因表达更受约束”得到强而稳健的支持；但“表达约束能普遍预测剂量脆弱性”只得到部分支持。因此，这个课题可继续做、也有论文潜力，但文章措辞必须比最初设想更谨慎。", PALE_GREEN)
    add_body(doc, "我们观察到 325 个高可信核心必需基因，相比 3401 个高可信非必需基因，跨环境表达波动更小、观察到的表达范围更窄。这个差异在控制平均表达、基因长度、功能类别、核糖体基因和操纵子结构以后仍存在，而且删除任何一个 PRECISE 项目都不会改变方向。")
    add_body(doc, "生长阶段数据进一步显示：从 3 小时到 24 小时的表达转换，在氮限制和硫限制条件下，必需基因的校正后转换幅度更小。说明“约束”不是只出现在混合环境大数据中，在明确的生理转换过程中也能看到。")
    add_body(doc, "CRISPRi 验证出现了最值得重视的结果：Silvis 2021 数据中，表达越受约束的基因，诱导敲低后的适应度损失越大，而且加入约束指标后交叉验证 R² 的中位提升为 0.072；Hawkins 2020 的全基因结果则没有显示额外预测价值。因此，目前最科学的表述是“表达约束与剂量—适应度关系存在，但依赖扰动体系和终点定义”。")
    add_callout(doc, "一句话论文故事", "大肠杆菌核心必需基因在多环境与营养应激阶段转换中具有较窄的表达变化；这种约束可在一套独立 CRISPRi 数据中预测敲低适应度损失，但并非跨实验体系普遍成立。")

    add_heading(doc, "2. 整体到底完成了哪些分析？", 1)
    completed = [
        ("A", "数据核验", "核验 5 类来源、表格结构、样本数、基因 ID 和下载文件哈希值", "完成"),
        ("B", "标签构建", "用 Goodall 的转座子插入文库与 LB outgrowth 两张表建立保守标签", "完成"),
        ("C", "主表达分析", "584 样本→288 条件；计算 median、MAD、OCER、IQR 等", "完成"),
        ("D", "混杂校正", "表达匹配、非线性残差校正、多变量回归、操纵子聚类稳健标准误", "完成"),
        ("E", "阶段分析", "3、4、6、8、12、24 小时；对照、氮限制、硫限制三条时间序列", "完成"),
        ("F", "外部验证", "Hawkins mismatch-CRISPRi 与 Silvis CRISPRi 两套独立适应度数据", "完成"),
        ("G", "稳健性", "替代指标、去核糖体、逐项目剔除、功能富集、分组交叉验证", "完成"),
        ("H", "结论门槛", "预先定义 PASS/FAIL，避免看到结果后随意改变标准", "完成"),
    ]
    add_table(doc, ["模块", "分析", "具体内容", "状态"], completed, [650, 1700, 5710, 1300], 8.8)
    add_body(doc, "整个逻辑不是“做很多图”，而是一条逐层变强的证据链：先证明现象存在，再排除最明显的统计假象，然后在独立时间序列中复现，最后用真实基因扰动数据检验它是否具有适应度意义。")
    add_equation(doc, "跨条件现象  →  混杂校正  →  生理转换复现  →  CRISPRi 外部验证", "每向右一步，证据从描述性关联更接近功能相关性，但仍不等同于因果证明。")

    add_heading(doc, "3. 从零理解核心概念", 1)
    add_heading(doc, "3.1 什么是必需基因？", 2)
    add_body(doc, "必需基因是指在给定菌株和给定培养条件下，失去该基因后细胞无法存活或无法继续增殖的基因。这里必须强调“给定条件”：某基因在富营养培养基中可能不是必需的，在营养缺乏或压力条件下却可能变成条件必需。")
    add_body(doc, "本项目没有把任何单一数据库当成绝对真理，而是要求同一基因在 Goodall 数据的“转座子文库（TL）”和“LB 培养后（LB outgrowth）”中都被判为 essential，才列为 core essential；两边都判为 nonessential 才列为 high-confidence nonessential；其余归为 uncertain，不用于主组间比较。")
    add_heading(doc, "3.2 什么叫表达量？", 2)
    add_body(doc, "RNA-seq 会统计每个基因产生了多少 RNA。TPM（Transcripts Per Million）把测序深度和基因长度等因素标准化，使同一样本中的不同基因以及不同样本更容易比较。项目读取的是数据库已经提供的 log2(TPM) 矩阵。log2 变换会压缩极大值：例如表达量从 8 变成 16，log2 值只增加 1。")
    add_equation(doc, "x(g,c) = 数据库提供的基因 g 在条件 c 下的 log2(TPM)", "g 表示 gene，c 表示 condition；每个基因在每个条件都有一个表达值。")
    add_heading(doc, "3.3 什么叫“表达约束”？", 2)
    add_body(doc, "表达约束不是说一个基因表达低，也不是说它永远不变，而是说：在已经采样的各种生理条件中，它允许出现的表达变化相对更小。这个定义关注的是“变化自由度”，不是“平均高度”。")
    add_callout(doc, "容易混淆的地方", "一个基因可以同时“高表达且受约束”，也可以“低表达但变化很大”。所以必须把平均表达和表达波动分开计算，并在统计模型中控制平均表达。")
    add_heading(doc, "3.4 观察范围不是耐受范围", 2)
    add_body(doc, "OCER 只描述数据库中实际观察到的第 5 百分位到第 95 百分位范围。它不能告诉我们把表达量人为降低 50% 是否致死，也不能告诉我们真正的最低或最高耐受边界。因此本报告使用 Observed Cross-condition Expression Range（观察到的跨条件表达范围），不称作“剂量窗口”。")

    doc.add_page_break()
    add_heading(doc, "4. 数据来源、下载方式和每个数据的用途", 1)
    data_rows = [
        ("PRECISE-MG1655", "584 个 MG1655 野生型、单实验协议 RNA-seq 样本", "构建跨环境表达空间，计算主约束指标", "Zenodo 15665275"),
        ("Goodall 2018", "高密度 TraDIS 必需性分类；TL 与 LB outgrowth", "给基因贴高可信必需/非必需标签", "PMCID: PMC5821084"),
        ("GSE226643", "36 个时间序列 RNA-seq；3 种营养条件×6 时间点×2 重复", "观察指数期到稳定期的表达转换", "GEO GSE226643"),
        ("Hawkins 2020", "mismatch-CRISPRi，多条不同效力 guide 形成剂量梯度", "验证自然表达约束能否预测强抑制损失", "PMCID: PMC7704046"),
        ("Silvis 2021", "诱导/不诱导 CRISPRi pooled growth 相对适应度", "第二套独立外部验证", "PMCID: PMC8510551"),
    ]
    add_table(doc, ["数据库", "里面有什么", "本研究拿它做什么", "入口"], data_rows, [1700, 3100, 3300, 1260], 8.3)
    add_heading(doc, "4.1 PRECISE-MG1655：主数据为什么选它？", 2)
    add_body(doc, "PRECISE-MG1655 是野生型 E. coli K-12 MG1655 的高精度转录组知识库。它的优势是：584 个样本来自同一研究团队、采用统一的实验和处理协议，条件覆盖碳源、培养基、抗生素、温度和生长阶段等。这样比随意拼接不同实验室的数据更少受到批次差异影响。")
    add_number(doc, "打开 https://zenodo.org/records/15665275。")
    add_number(doc, "下载 precise-mg1655-dataset.zip（约 263 MB，工作区实际下载文件约 291 MB，取决于显示单位）。")
    add_number(doc, "解压后保留 data/QC/log_tpm.csv、最终 sample table 和 gene information。")
    add_number(doc, "用 sample table 的 qc_id 把通过最终质控的 584 个样本映射到未中心化的 log2(TPM) 表。")
    add_callout(doc, "关键技术修正", "不要直接拿 log_tpm_final.csv 比较绝对平均表达。该文件按项目参考样本中心化，适合某些相对变化/iModulon 分析，但会破坏跨项目的绝对平均表达关系。本项目改用 data/QC/log_tpm.csv，再只保留最终 584 个合格样本。", PALE_RED)
    add_heading(doc, "4.2 Goodall 2018：它是什么数据库？", 2)
    add_body(doc, "Goodall 等用高密度转座子插入测序（TraDIS）研究 E. coli K-12。直观地说，研究者把转座子随机插入大量细菌基因组：如果某个基因几乎插不进去，说明破坏它的细胞活不下来，因此这个基因可能是必需的。补充表 S1 是初始转座子文库分类，S4 是 LB 培养后的分类。")
    add_body(doc, "下载入口为 https://pmc.ncbi.nlm.nih.gov/articles/PMC5821084/。在 Supplementary materials 中下载 Table S1 和 Table S4。项目已把两个表合并，并把两边结论不一致的基因标为 uncertain。")
    add_heading(doc, "4.3 GSE226643：为什么还要单独的时间序列？", 2)
    add_body(doc, "PRECISE 条件多，但不是围绕同一批细胞连续采样。GSE226643 专门记录从指数生长到早期稳定期的变化：对照 M9、氮限制和硫限制各有 3、4、6、8、12、24 小时，每个时间点两个重复。它让我们回答“在明确生长阶段转换中，必需基因是否更不容易大幅改变”。")
    add_body(doc, "GEO 入口：https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE226643；作者整理的表达矩阵与注释代码：https://github.com/hyungyulim/Ecoli_transition_stationary。")
    add_heading(doc, "4.4 Hawkins 与 Silvis：为什么必须用 CRISPRi？", 2)
    add_body(doc, "RNA-seq 只能观察活着的细胞曾经采用过哪些表达状态。CRISPRi 则用 dCas9 和 guide RNA 阻挡基因转录，真正把基因表达往下压，再测量细胞生长。因此它提供了从“自然波动”走向“扰动后适应度损失”的外部验证。")
    add_body(doc, "Hawkins 数据利用错配 guide 产生不同强度的抑制，适合构造剂量梯度；Silvis 数据比较诱导和未诱导时的相对适应度，终点更直接。两者实验设计不同，结果不一致并不等于其中一个错误，而是提醒我们结论可能依赖扰动方式。")

    add_heading(doc, "5. 数据整理与质量控制", 1)
    add_heading(doc, "5.1 为什么先合并生物学重复？", 2)
    add_body(doc, "同一条件通常有两个或多个生物学重复。若把每个重复都当成独立条件，重复多的实验会被人为赋予更大权重。项目先检查重复的一致性，然后对同一 full_name 条件取中位数，最终得到 288 个条件向量。")
    add_equation(doc, "x̄(g,c) = median{x(g,s) : 样本 s 属于条件 c}", "这里的横线不是普通平均数，而是对重复取中位数；这样更不怕单个异常样本。")
    add_body(doc, "584 个样本的生物学重复 Pearson 相关系数中位数为 0.989，说明数据重复性很高。项目内共有 32 个进入最终条件矩阵的项目分组。")
    add_heading(doc, "5.2 基因 ID 为什么统一用 b-number？", 2)
    add_body(doc, "同一基因可能有 gene name、locus tag、旧 locus tag 等多个名字。例如基因名可能更新，短名也可能重复。E. coli MG1655 的 b-number（如 b0002）相对稳定，所以所有表达、必需性、阶段和 CRISPRi 数据最终都映射到 b-number。")
    add_heading(doc, "5.3 操纵子为什么要控制？", 2)
    add_body(doc, "细菌中多个相邻基因可能由同一启动子一起转录，这一组叫操纵子。同一操纵子内基因的表达和 CRISPRi 效应不完全独立。如果把它们当成互不相关的样本，P 值会过于乐观。项目使用作者时间序列仓库中的 curated operon 注释，并在回归与交叉验证中按操纵子聚类或分组。")

    add_heading(doc, "6. 主分析：跨条件表达约束", 1)
    add_heading(doc, "6.1 中位表达量", 2)
    add_equation(doc, "MedianExpr(g) = median_c x̄(g,c)", "对一个基因在 288 个条件中的表达值取中位数，代表它的典型表达水平。")
    add_body(doc, "平均表达不是本研究的创新指标，但它是最重要的混杂因素。必需基因通常高表达，而高表达基因的相对噪音往往更小。如果不控制它，可能错误地把“高表达”解释为“必需性导致稳定”。")
    add_heading(doc, "6.2 MAD：典型波动有多大", 2)
    add_equation(doc, "MAD(g) = median_c |x̄(g,c) − MedianExpr(g)|", "先算每个条件离基因中位表达有多远，再取这些距离的中位数。MAD 越小，典型条件下越稳定。")
    add_body(doc, "为什么不用标准差？标准差会被极端条件明显拉大，而 MAD 对少数异常值更稳健。跨 288 个复杂条件时，稳健统计量更合适。")
    add_heading(doc, "6.3 OCER：观察到的表达范围", 2)
    add_equation(doc, "OCER(g) = Q95(g) − Q05(g)", "Q95 是第 95 百分位，Q05 是第 5 百分位；去掉两端各 5% 的极端值后再计算范围。")
    add_body(doc, "使用 Q95−Q05 而不是最大值−最小值，是为了防止一个异常样本决定整个范围。作为敏感性分析，项目还计算 Q90−Q10 和 IQR（Q75−Q25），结果方向一致。")
    add_heading(doc, "6.4 组间差异怎么检验？", 2)
    add_body(doc, "主比较使用 Mann–Whitney U 检验，因为表达波动指标不是正态分布；同时报告中位数差和 Cliff's delta，避免只看 P 值。置信区间通过 2000 次 bootstrap：每次从必需和非必需基因中有放回抽样，再重新计算中位数差。")
    add_equation(doc, "Effect = median(metric | essential) − median(metric | nonessential)", "若 Effect < 0，表示必需基因的波动或范围更小；若 95% bootstrap 区间也全部低于 0，证据更稳。")

    add_heading(doc, "7. 如何排除平均表达造成的假象", 1)
    add_heading(doc, "7.1 非线性残差校正", 2)
    add_body(doc, "MAD 与平均表达的关系不是一条简单直线，所以项目用三次样条拟合“平均表达→预期波动”。先对波动取 log(1+metric)，再用样条＋岭回归拟合。一个基因的校正后约束值，就是实际波动减去在该平均表达水平下的预测波动。")
    add_equation(doc, "AdjustedMAD(g) = log[1 + MAD(g)] − ŝ{MedianExpr(g)}", "ŝ 表示由样条模型估计的非线性曲线。AdjustedMAD < 0：比同表达水平基因更稳定。")
    add_equation(doc, "AdjustedOCER(g) = log[1 + OCER(g)] − ŝ{MedianExpr(g)}", "同理，值越负表示观察表达范围比同等表达量的基因更窄。")
    add_heading(doc, "7.2 表达分层匹配", 2)
    add_body(doc, "把所有基因按中位表达量分成 20 层。在每一层中保留必需基因，并随机抽取最多两倍数量的非必需基因，重复 500 次。这样比较双方的表达量分布更相近。如果 500 次结果方向都一致，就说明不是某一次抽样巧合。")
    add_heading(doc, "7.3 多变量回归", 2)
    add_equation(doc, "AdjustedMetric = β0 + β1·Essential + β2·log(Length+1) + β3·Ribosomal + COG + ε", "标准误按 operon 聚类。β1 < 0 且显著，说明控制长度、核糖体属性和功能类别后，必需性仍关联更小波动。")
    add_heading(doc, "7.4 逐项目剔除", 2)
    add_body(doc, "每次删除 PRECISE 的一个项目，再重新计算必需—非必需差异。若某一个大项目决定了结果，删除它以后方向会消失或翻转。本项目 MAD 与 OCER 都在 32/32 次剔除中保持负方向。")

    add_heading(doc, "8. 生长阶段与营养限制分析", 1)
    add_body(doc, "时间序列数据先对每个“营养条件×时间点”的两个重复取中位数，得到 18 个表达向量。对每条营养序列，主要关注 3 小时到 24 小时的绝对变化。")
    add_equation(doc, "Amplitude(g,n) = |x(g,n,24h) − x(g,n,3h)|", "n 分别是碳限制、氮限制、硫限制。绝对值只问变化多大，不问上调还是下调。")
    add_equation(doc, "OverallAmplitude(g) = median_n Amplitude(g,n)", "对三种营养条件的幅度取中位数，避免由单一营养条件完全决定。")
    add_body(doc, "阶段幅度也会受平均表达影响，因此使用和主分析相同的样条残差方法校正。随后比较必需/非必需基因，并用“基因重复出现在三种营养条件”的聚类稳健模型检验 essential 主效应和 essential×nutrient 交互。")

    add_heading(doc, "9. CRISPRi 外部验证", 1)
    add_heading(doc, "9.1 Silvis 2021 终点", 2)
    add_body(doc, "Silvis 表中 RF.mean_i 是诱导 CRISPRi 后的相对适应度。RF 越低，敲低后长得越差。为让数值方向直观，项目定义损失为 1−RF。")
    add_equation(doc, "Silvis induced loss(g) = 1 − median{RF_induced(g)}", "值越大，表示诱导敲低该基因后适应度损失越严重。")
    add_body(doc, "还计算 induction-specific loss = RF_uninduced−RF_induced 作为替代终点；主报告使用 induced loss，因为含义最直接。共有 454 个基因成功映射。")
    add_heading(doc, "9.2 Hawkins 2020 终点", 2)
    add_body(doc, "Hawkins 使用不同错配程度的 guide，形成不同 CRISPRi 效力。项目保留通过 family_retained 质量标记的 guide，并要求每个基因至少 20 条 guide、至少 3 条弱 guide、至少 3 条强 guide、效力跨度至少 0.5。最终得到 296 个稳健基因终点。")
    add_equation(doc, "Hawkins strong loss(g) = median(Fitness_weak) − median(Fitness_strong)", "弱 guide：activity≤0.30；强 guide：activity≥0.80。损失越大，说明从弱到强抑制时适应度下降越多。")
    add_heading(doc, "9.3 相关与预测有什么区别？", 2)
    add_body(doc, "Spearman 相关回答“约束指标排序与适应度损失排序是否一起变化”。但是相关不代表模型能预测新基因，所以项目还做按操纵子分组的 200 次训练/测试划分。baseline 模型只含中位表达、长度、核糖体和 COG；full 模型再加入 adjusted MAD、adjusted OCER 和阶段幅度。")
    add_equation(doc, "ΔR² = R²(full model) − R²(baseline model)", "ΔR² > 0 表示加入表达约束后，对未见测试基因的解释能力提高；同时报告 200 次划分中 ΔR² 为正的比例。")

    doc.add_page_break()
    add_heading(doc, "10. 实际结果与图表解读", 1)
    add_heading(doc, "10.1 数据质量", 2)
    add_figure(doc, "Figure1_data_quality.png", "图 1｜PRECISE-MG1655 数据质量。A：样本 PCA；B：重复相关性中位数 0.989；C：各项目样本量。")
    add_body(doc, "PCA 中不同项目/条件形成结构，但没有出现所有样本混成一团或单个异常点控制全局的情况。重复相关性非常高，说明表达矩阵适合做跨条件稳健统计。样本量在项目之间不均衡，因此主计算先合并成条件中位数，并额外做逐项目剔除。")

    add_heading(doc, "10.2 未校正的主结果", 2)
    add_figure(doc, "Figure2_primary_expression_constraints.png", "图 2｜必需与非必需基因的中位表达、MAD、OCER Q95–Q05 与替代范围 Q90–Q10。橙色为核心必需基因。")
    raw_rows = [
        ("中位表达", "+2.9027", "必需基因更高表达", "1.29×10⁻⁸⁵"),
        ("MAD", "−0.0900", "必需基因典型波动更小", "3.91×10⁻²⁴"),
        ("OCER Q95−Q05", "−0.4519", "必需基因观察范围更窄", "1.30×10⁻¹⁹"),
    ]
    add_table(doc, ["指标", "必需−非必需中位数差", "含义", "P 值"], raw_rows, [1800, 2200, 3800, 1560], 8.8)
    add_body(doc, "这一步只能说明“现象存在”，不能直接证明必需性带来约束，因为必需基因的平均表达明显更高。真正决定结论的是下一步校正。")

    add_heading(doc, "10.3 控制平均表达后，主结论仍成立", 2)
    add_figure(doc, "Figure3_mean_expression_adjustment.png", "图 3｜平均表达校正。A：MAD 与中位表达的非线性关系；B：校正后的 MAD；C：500 次表达匹配的效应分布，全部位于 0 左侧。")
    adj_rows = [
        ("Adjusted MAD", "−0.0735", "[−0.0839, −0.0631]", "−0.0812", "3.40×10⁻²⁸", "PASS"),
        ("Adjusted OCER", "−0.1688", "[−0.1994, −0.1364]", "−0.1968", "1.69×10⁻³⁰", "PASS"),
    ]
    add_table(doc, ["指标", "中位数差", "bootstrap 95% CI", "多变量 βessential", "模型 P 值", "门槛"], adj_rows, [1500, 1250, 1900, 1850, 1650, 1210], 8.3)
    add_body(doc, "500 次表达匹配中，adjusted MAD 和 adjusted OCER 的必需−非必需差异全部小于 0（负方向比例 1.000）。排除核糖体基因后，adjusted MAD 差异为 −0.0850，adjusted OCER 为 −0.2018，结论反而没有减弱。")
    add_body(doc, "替代指标同样支持结论：校正后 IQR 差异 −0.1224，校正后 Q90−Q10 差异 −0.1708，FDR 都远小于 0.05。这说明结果不是由 MAD 或 Q95−Q05 的特殊定义造成。")

    add_heading(doc, "10.4 生长阶段转换：营养压力下最明显", 2)
    add_figure(doc, "Figure4_growth_phase_transition.png", "图 4｜3–24 小时阶段转换。前三幅是对照、氮限制、硫限制相对 3 小时的轨迹；第四幅是校正后总体转换幅度。")
    growth_rows = [
        ("三种营养条件中位数（原始幅度）", "+0.0542", "[−0.0337, 0.1206]", "0.736", "不支持"),
        ("三种营养条件中位数（校正后）", "−0.0315", "[−0.0698, 0.0110]", "0.00587", "效应小；CI 跨 0"),
        ("碳限制（校正后）", "−0.0305", "[−0.0603, 0.0081]", "0.0440", "弱趋势"),
        ("氮限制（校正后）", "−0.0941", "[−0.1366, −0.0330]", "0.00374", "PASS"),
        ("硫限制（校正后）", "−0.1221", "[−0.1621, −0.0559]", "3.27×10⁻⁶", "PASS"),
    ]
    add_table(doc, ["比较", "中位数差", "bootstrap 95% CI", "FDR", "解释"], growth_rows, [2850, 1250, 2050, 1450, 1760], 8.2)
    add_body(doc, "原始总体幅度没有差异；校正平均表达后，氮和硫限制出现稳定的负差异。这里不能说“所有生长阶段都更稳定”，最合适的表述是“营养限制下的阶段转换约束更明显”。重复营养模型的 essential 主效应 β=−0.0749，P=0.000253。")

    add_heading(doc, "10.5 CRISPRi：一套成功，一套失败", 2)
    add_figure(doc, "Figure5_crispri_external_validation.png", "图 5｜两套 CRISPRi 外部验证。上：约束指标与适应度损失；下：加入约束指标后 200 次分组交叉验证的 ΔR²。")
    crispri_rows = [
        ("Silvis 2021", "Adjusted MAD", "−0.465", "9.40×10⁻²⁶", "+0.0721", "93.0%", "PASS"),
        ("Silvis 2021", "Adjusted OCER", "−0.473", "1.18×10⁻²⁶", "+0.0721*", "93.0%*", "PASS"),
        ("Hawkins 2020", "Adjusted MAD", "−0.030", "0.611", "−0.0092", "35.0%", "FAIL"),
        ("Hawkins 2020", "Adjusted OCER", "−0.071", "0.225", "−0.0092*", "35.0%*", "FAIL"),
    ]
    add_table(doc, ["数据集", "指标", "Spearman ρ", "P 值", "中位 ΔR²", "ΔR²>0", "门槛"], crispri_rows, [1500, 1600, 1200, 1450, 1300, 1150, 1160], 8.0)
    add_body(doc, "星号表示 ΔR² 是 full 模型同时加入多个约束变量后的整体增益，不能拆给单个指标。Silvis 中控制中位表达、长度、核糖体和 COG 后，单独加入 adjusted MAD 的回归系数为 −0.406（P=4.21×10⁻¹¹），单独加入 adjusted OCER 为 −0.173（P=2.93×10⁻¹¹）。在同时加入多个约束变量的 full 模型里，两者仍显著。")
    add_body(doc, "Hawkins 全基因分析中，平均表达本身与损失相关（ρ=0.466），但校正约束指标没有提供稳定增量。排除核糖体基因后出现负的边际相关（ρ≈−0.21 至 −0.23），但分组交叉验证 ΔR² 仍为负，因此不能据此宣布 Hawkins 验证成功。")

    add_heading(doc, "10.6 功能富集与稳健性", 2)
    add_figure(doc, "Figure6_robustness_and_enrichment.png", "图 6｜左：最受约束的 adjusted-MAD 最低 10% 基因中的 COG 富集；右：排除核糖体后两套 CRISPRi 的边际相关。")
    add_body(doc, "adjusted MAD 最低 10% 代表“比同等表达量基因更稳定”的最受约束组。核心必需基因在该组中显著富集：优势比 OR=4.22，P=8.96×10⁻²²。功能上，复制/重组/修复（OR≈3.00）、翻译/核糖体生物发生（OR≈2.46）和转录（OR≈1.87）富集；能量产生与功能未知类相对缺失。")
    add_body(doc, "这个富集结果提供机制线索：复制与翻译机器常由多组分复合体构成，化学计量和协调表达可能限制单个组分的自由变化。但它仍是富集关联，下一步需要复合体注释或蛋白水平数据来验证机制。")

    add_heading(doc, "11. 哪些结论能写，哪些不能写", 1)
    gate_rows = [
        ("A1", "必需基因 adjusted MAD 更低", "PASS", "CI 不跨 0；匹配 500/500 为负；多变量模型显著"),
        ("A2", "必需基因 adjusted OCER 更低", "PASS", "CI 不跨 0；匹配 500/500 为负；多变量模型显著"),
        ("B1", "氮限制阶段转换更受约束", "PASS", "校正差异 −0.0941，FDR 0.00374"),
        ("B2", "硫限制阶段转换更受约束", "PASS", "校正差异 −0.1221，FDR 3.27×10⁻⁶"),
        ("C1", "Silvis 中约束增加 CRISPRi 预测信息", "PASS", "ρ≈−0.47；中位 ΔR² +0.0721；93% 划分为正"),
        ("C2", "Hawkins 中约束增加 CRISPRi 预测信息", "FAIL", "ρ不显著；中位 ΔR² −0.0092"),
    ]
    add_table(doc, ["门槛", "命题", "判断", "证据"], gate_rows, [800, 3550, 1100, 3910], 8.4)
    add_heading(doc, "11.1 可以写进摘要/结论的内容", 2)
    add_bullet(doc, "核心必需基因在多条件中具有更低 MAD 和更窄 OCER，而且该关系独立于平均表达、基因长度、功能类别、核糖体属性和操纵子聚类。")
    add_bullet(doc, "这种约束在氮、硫限制下从指数期到稳定期的转换中得到支持。")
    add_bullet(doc, "跨条件表达约束在 Silvis CRISPRi 数据中能够增加对诱导适应度损失的预测信息。")
    add_bullet(doc, "跨 CRISPRi 数据集的可重复性有限，提示表达约束—剂量敏感性关系依赖实验体系。")
    add_heading(doc, "11.2 目前不能写的内容", 2)
    add_bullet(doc, "不能把 OCER 称为真实最低/最高耐受剂量窗口。")
    add_bullet(doc, "不能宣称表达约束普遍预测所有 CRISPRi 或所有基因剂量效应。")
    add_bullet(doc, "不能直接推出“最受约束基因就是最好药物靶点”；药物可成药性、蛋白结构、细胞可达性和宿主毒性都没有分析。")
    add_bullet(doc, "不能把相关或预测增益说成因果关系。需要定量表达梯度实验才能确定因果剂量—适应度曲线。")
    add_callout(doc, "最重要的科学取舍", "暂不构建 DVI/剂量脆弱性总分。因为两个外部验证并不一致，贸然把多个指标压成一个分数，会隐藏冲突而不是解决冲突。先发表“表达约束＋条件依赖的 CRISPRi 预测”更稳。", PALE_RED)

    add_heading(doc, "12. 复现操作与文件说明", 1)
    add_heading(doc, "12.1 软件准备", 2)
    add_body(doc, "推荐 Linux/macOS、Python 3.12。在项目根目录创建虚拟环境并安装 requirements.txt。若使用 Windows，建议通过 WSL 或 conda 运行。")
    add_equation(doc, "python -m venv .venv\nsource .venv/bin/activate\npip install -r requirements.txt", "Windows 激活命令可改为 .venv\\Scripts\\activate。")
    add_heading(doc, "12.2 数据放置", 2)
    add_body(doc, "交付包为了控制体积，没有重复打包 291 MB 的 PRECISE 原始 zip。按第 4 节地址下载后，把解压文件放到 01_raw_data/precise_mg1655/。其余分析所需关键原始表、清洗表、结果和脚本已在完整工作目录生成。")
    add_heading(doc, "12.3 一键运行", 2)
    add_equation(doc, "cd ecoli_constraint_project\nbash run_all.sh", "脚本遇到错误会立即停止；每一步的屏幕输出也会保存到 12_logs/。")
    add_heading(doc, "12.4 逐步运行和每一步产物", 2)
    run_rows = [
        ("01_primary_expression_analysis.py", "03_mapping、04_labels、主指标、图 1–3", "约束现象是否存在且独立于平均表达"),
        ("02_growth_phase_analysis.py", "阶段指标、营养模型、图 4", "约束是否出现在明确生理转换中"),
        ("03_crispri_validation.py", "两套 CRISPRi 终点、CV、图 5", "约束是否有扰动适应度意义"),
        ("04_robustness_enrichment_and_gates.py", "替代指标、富集、门槛、图 6", "结论是否稳健、哪些能写"),
    ]
    add_table(doc, ["脚本", "输出", "回答的问题"], run_rows, [2950, 3100, 3310], 8.5)
    add_heading(doc, "12.5 最值得先打开的结果文件", 2)
    file_rows = [
        ("10_tables/go_no_go_decision_gates.tsv", "每个核心命题的 PASS/FAIL 与理由"),
        ("06_metrics/primary_expression_metrics.tsv", "4305 个基因的表达与约束指标"),
        ("04_labels/essential_gene_master.tsv", "必需/非必需/不确定标签和证据"),
        ("10_tables/primary_group_comparisons.tsv", "主组间差异"),
        ("10_tables/growth_phase_group_comparisons.tsv", "时间序列差异"),
        ("10_tables/crispri_constraint_correlations.tsv", "两套 CRISPRi 相关"),
        ("10_tables/crispri_grouped_cv_summary.tsv", "baseline 与 full 预测比较"),
        ("07_models/crispri_clustered_regressions.tsv", "控制协变量后的回归系数"),
    ]
    add_table(doc, ["文件", "用途"], file_rows, [4100, 5260], 9.0)
    add_heading(doc, "12.6 如何检查自己是否复现成功", 2)
    add_bullet(doc, "主摘要应显示 584 个样本、4305 个基因、288 个条件、325 个核心必需基因。")
    add_bullet(doc, "重复 Pearson r 中位数应约为 0.989。")
    add_bullet(doc, "Adjusted MAD 必需−非必需中位数差应约为 −0.0735；Adjusted OCER 应约为 −0.1688。")
    add_bullet(doc, "Silvis 的 adjusted MAD Spearman ρ 应约为 −0.465；Hawkins 全基因应接近 0。")
    add_bullet(doc, "6 张 PNG/PDF 图应在 09_figures/ 中生成，日志中不应出现脚本异常退出。")

    add_heading(doc, "13. 下一步论文和实验方案", 1)
    add_heading(doc, "13.1 推荐论文题目", 2)
    add_body(doc, "英文建议：Cross-condition expression constraints of essential genes predict CRISPRi fitness sensitivity in a perturbation-dependent manner in Escherichia coli。")
    add_body(doc, "中文建议：大肠杆菌必需基因的跨条件表达约束及其对 CRISPRi 适应度敏感性的条件依赖预测。")
    add_heading(doc, "13.2 推荐论文结构", 2)
    paper_rows = [
        ("结果 1", "PRECISE 数据质量与高可信必需性标签", "图 1"),
        ("结果 2", "必需基因平均表达更高，但 MAD/OCER 更小", "图 2"),
        ("结果 3", "控制平均表达和多种混杂后，表达约束仍存在", "图 3"),
        ("结果 4", "氮/硫限制阶段转换支持生理约束", "图 4"),
        ("结果 5", "CRISPRi 预测在 Silvis 成立、Hawkins 不成立", "图 5"),
        ("结果 6", "功能富集与稳健性揭示潜在机制和边界", "图 6"),
    ]
    add_table(doc, ["章节", "核心内容", "主图"], paper_rows, [1300, 6660, 1400], 8.8)
    add_heading(doc, "13.3 最值得补的三个分析", 2)
    add_number(doc, "蛋白丰度校正：加入 PaxDB 或定量蛋白组，检验 RNA 约束是否独立于蛋白丰度。")
    add_number(doc, "蛋白复合体化学计量：用 EcoCyc/Complex Portal 标注复合体成员，检验多亚基复合体是否更受约束，并解释复制、翻译富集。")
    add_number(doc, "CRISPRi 不一致来源：比较两套实验的培养基、诱导强度、终点时间、guide 数量和基因覆盖；对共同基因做严格交集分析。")
    add_heading(doc, "13.4 最有价值的实验验证", 2)
    add_body(doc, "从四类基因中各挑选 8–12 个：高约束必需、高约束非必需、低约束必需、低约束非必需。为每个基因设计多档 CRISPRi 强度或可调启动子，实测表达量与生长速率。真正需要拟合的是“表达剩余比例—适应度”曲线，而不是只比较诱导/不诱导两个点。")
    add_equation(doc, "Fitness(E) = bottom + (top − bottom) / {1 + (EC50 / E)^h}", "E 为剩余表达量；EC50 表示适应度下降到一半效应时的表达水平；h 是曲线陡峭度。该实验才能直接讨论剂量耐受边界。")
    add_heading(doc, "13.5 预计工作量", 2)
    timeline = [
        ("1–2 周", "整理共同基因、补蛋白丰度/复合体注释、完善补充表"),
        ("2–3 周", "深入解释 Hawkins 与 Silvis 差异，做共同基因和不同终点敏感性分析"),
        ("2 周", "完成论文初稿、图注、方法和代码整理"),
        ("2–4 月", "若导师要求实验：设计并测量多档 CRISPRi/可调启动子剂量曲线"),
    ]
    add_table(doc, ["时间", "任务"], timeline, [1700, 7660], 9.0)
    add_callout(doc, "给导师汇报时最诚实也最有力量的说法", "主假设的“表达约束”部分已经得到多层证据支持；功能意义在 Silvis 中成立、Hawkins 中未能普遍复现。下一步不是掩盖阴性结果，而是解释这种实验体系依赖性，并用共同基因/定量剂量曲线缩小机制范围。", PALE_GREEN)

    add_heading(doc, "附录 A：常用术语速查", 1)
    glossary = [
        ("TPM", "标准化 RNA 丰度；本项目使用数据库给出的 log2(TPM)"),
        ("MAD", "每个条件与基因中位表达之差的绝对值，再取中位数；代表典型波动"),
        ("OCER", "Q95−Q05；已采样条件中的稳健观察范围，不是耐受范围"),
        ("Adjusted metric", "实际波动减去同等平均表达下预测波动的残差"),
        ("CRISPRi", "用 dCas9＋guide RNA 阻挡转录，通常不切割 DNA"),
        ("Relative fitness", "相对对照的生长/倍增表现"),
        ("Spearman ρ", "两个变量排序的一致程度，范围 −1 到 1"),
        ("R²", "模型解释测试数据变异的比例；测试集上可为负"),
        ("FDR", "多重检验校正后的错误发现率"),
        ("Bootstrap", "反复重抽样估计效应不确定性"),
        ("Operon", "由共同调控元件协同转录的一组相邻细菌基因"),
        ("COG", "基于同源关系的基因功能大类"),
    ]
    add_table(doc, ["术语", "通俗解释"], glossary, [1850, 7510], 9.0)

    add_heading(doc, "附录 B：主要局限", 1)
    add_bullet(doc, "观察条件虽多，但并不覆盖所有温度、培养基、应激或自然生态环境。")
    add_bullet(doc, "必需性标签来自 BW25113/相关 K-12 背景，映射到 MG1655 时仍可能有菌株差异。")
    add_bullet(doc, "RNA 水平不等于蛋白水平；翻译效率和蛋白降解可能改变真正的剂量效应。")
    add_bullet(doc, "CRISPRi 可能有极性效应，尤其在操纵子中；按操纵子分组只能降低统计偏差，不能完全消除实验偏差。")
    add_bullet(doc, "两个 CRISPRi 数据集的终点定义和 guide 设计不同，直接比较需要谨慎。")
    add_bullet(doc, "目前仍是观察数据＋二次分析，缺少为本课题专门设计的多档表达扰动实验。")

    add_heading(doc, "附录 C：数据和文献入口", 1)
    sources = [
        ("PRECISE-MG1655 dataset", "https://zenodo.org/records/15665275"),
        ("Bajpe et al., 2026, Nucleic Acids Research", "https://academic.oup.com/nar/article/54/3/gkag059/8454529"),
        ("Growth-to-stationary transition paper", "https://journals.asm.org/doi/10.1128/msystems.01315-24"),
        ("GEO GSE226643", "https://www.ncbi.nlm.nih.gov/geo/query/acc.cgi?acc=GSE226643"),
        ("Goodall et al., 2018", "https://pmc.ncbi.nlm.nih.gov/articles/PMC5821084/"),
        ("Hawkins et al., 2020", "https://pmc.ncbi.nlm.nih.gov/articles/PMC7704046/"),
        ("Silvis et al., 2021", "https://pmc.ncbi.nlm.nih.gov/articles/PMC8510551/"),
        ("分析仓库（本地）", str(ROOT)),
    ]
    add_table(doc, ["来源", "入口"], sources, [3300, 6060], 8.8)
    add_body(doc, "数据文件的 SHA-256 校验值见 12_logs/download_sha256.txt。GSE226643 代码仓库固定到提交 bfdc156464fe10a06208ebe6894b83b2138d1424，以便以后复现时避免上游代码变化。")

    add_heading(doc, "附录 D：本次分析的最终结论模板", 1)
    add_callout(doc, "可直接写进论文讨论部分", "Across 584 wild-type MG1655 transcriptomes, core-essential genes exhibited narrower cross-condition expression variation than high-confidence nonessential genes after nonlinear adjustment for mean expression and control for gene length, functional class, ribosomal annotation, and operon structure. This constraint was also evident during nitrogen- and sulfur-limited growth transitions. Expression-constraint features improved prediction of induced CRISPRi fitness loss in the Silvis dataset but not in the Hawkins mismatch-CRISPRi dataset, indicating perturbation-dependent rather than universal dosage-fitness predictability.", PALE_BLUE)
    add_body(doc, "中文理解：主现象可靠，阶段证据在营养压力下成立，功能预测有数据集依赖。现在最合适的研究重点是解释“为什么 Silvis 成立而 Hawkins 不成立”，而不是急着创造一个统一总分。")

    # Add core properties and save.
    doc.core_properties.title = "大肠杆菌必需基因表达约束：完整分析报告与执行教程"
    doc.core_properties.subject = "跨条件表达约束、生长阶段与 CRISPRi 外部验证"
    doc.core_properties.author = "OpenAI Codex（分析整理）"
    doc.core_properties.keywords = "Escherichia coli; essential genes; expression constraint; CRISPRi; PRECISE-MG1655"
    doc.save(REPORT)
    print(REPORT)


if __name__ == "__main__":
    main()
