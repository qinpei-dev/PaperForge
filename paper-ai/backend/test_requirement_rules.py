from __future__ import annotations

from pathlib import Path

from docx import Document

from services import paper_agent
from services.requirement_rules import validate_candidates

TEXT = "正文用宋体小四号字，首行缩进2字符。上边距3厘米。一级标题黑体三号居中。页眉写学校名称。"


def rule(target: str, prop: str, value: str, quote: str) -> dict[str, str]:
    return {"target": target, "property": prop, "value": value, "quote": quote}


RULES = [
    rule("body", "font_size", "小四", "宋体小四号字"),
    rule("body", "first_line_indent_chars", "2", "首行缩进2字符"),
    rule("page", "margin_top_cm", "3", "上边距3厘米"),
    rule("heading1", "alignment", "居中", "一级标题黑体三号居中"),
]


def test_invented_out_of_range_and_conflicting_rules_are_rejected() -> None:
    result = validate_candidates(TEXT, {"rules": [
        *RULES,
        rule("body", "line_spacing", "1.5", "1.5倍行距"),
        rule("page", "margin_left_cm", "5", "上边距3厘米"),
        rule("page", "paper_size", "A4", "页眉写学校名称"),
        rule("heading1", "font_size", "三号", "黑体三号"),
        rule("heading1", "font_size", "小四", "宋体小四号字"),
    ], "unsupported": ["页眉写学校名称"]})
    assert {(item["target"], item["property"]): item["expected"] for item in result["accepted"]} == {
        ("body", "font_size"): 12, ("body", "first_line_indent_chars"): 2,
        ("page", "margin_top_cm"): 3, ("heading1", "alignment"): 1,
    }
    assert len(result["rejected"]) == 5
    assert result["unsupported"] == ["页眉写学校名称"]


def make_paper(path: Path) -> None:
    document = Document()
    for text in ("图像识别方法研究", "摘要：本文研究图像识别方法。", "关键词：图像识别"):
        document.add_paragraph(text)
    document.add_heading("1 引言", 1)
    document.add_paragraph("图像识别是计算机视觉领域的重要研究方向，本节讨论其主要思路[1]。")
    document.add_heading("2 方法", 1)
    document.add_paragraph("本文方法由特征提取与分类两部分组成，结构如图1所示。")
    document.add_paragraph("图1 模型结构")
    document.add_heading("参考文献", 1)
    document.add_paragraph("[1] 张三. 图像识别综述[J]. 计算机学报, 2020.")
    document.save(path)


def test_requirements_are_applied_and_verified_in_output(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(paper_agent, "extract_requirement_rules", lambda text: validate_candidates(text, {"rules": RULES, "unsupported": ["页眉写学校名称"]}))
    make_paper(tmp_path / "paper.docx")
    result = paper_agent.run_paper_agent(tmp_path / "paper.docx", tmp_path, mode="local", allow_non_paper=True, requirements=TEXT)
    assert result["status"] == "ok", result.get("error")
    assert result["verification"]["verification_summary"]["failed"] == 0
    assert result["verification"]["failed_rules"] == []
    output = Document(tmp_path / result["filename"])
    assert round(output.sections[0].top_margin.cm, 1) == 3.0
    assert output.paragraphs[3].alignment == 1
    assert output.paragraphs[4].runs[0].font.size.pt == 12
    assert any("页眉写学校名称" in item for item in result["modification_report"]["manual_review_items"])
