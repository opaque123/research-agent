from __future__ import annotations

from .models import CardOut, DocumentOut, ProjectOut


def evidence_label(locator_type: str, locator_value: str) -> str:
    if locator_type == "page":
        return f"p. {locator_value}"
    if locator_type == "paragraph":
        return f"para. {locator_value}"
    return locator_value or "file"


def render_project_markdown(
    *,
    project: ProjectOut,
    documents: list[DocumentOut],
    cards: list[CardOut],
) -> str:
    lines: list[str] = [f"# {project.name}", ""]
    if project.description:
        lines.extend([project.description, ""])

    lines.extend(["## 资料清单", ""])
    if documents:
        for document in documents:
            lines.append(f"- {document.filename} ({document.status})")
    else:
        lines.append("- 暂无资料")
    lines.append("")

    lines.extend(["## 科研卡片", ""])
    if not cards:
        lines.append("暂无卡片。")
        lines.append("")
        return "\n".join(lines)

    for card in cards:
        filename = card.document.filename if card.document else f"document-{card.document_id}"
        lines.extend(
            [
                f"### {card.title}",
                "",
                f"- 文件：{filename}",
                f"- 类型：{card.document_type}",
                f"- 研究问题：{card.research_question or '待补充'}",
                f"- 方法：{card.methods or '待补充'}",
                f"- 数据/材料：{card.data_materials or '待补充'}",
                f"- 局限：{card.limitations or '待补充'}",
                "",
                "#### 关键发现",
                "",
            ]
        )
        for finding in card.key_findings:
            evidence = "; ".join(
                evidence_label(item.locator_type, item.locator_value) for item in finding.evidences
            )
            suffix = f" [{evidence}]" if evidence else ""
            lines.append(f"- {finding.text}{suffix}")
            for item in finding.evidences:
                if item.quote:
                    lines.append(f"  - 原文：{item.quote}")
        lines.append("")

        if card.quotable_points:
            lines.extend(["#### 可引用观点", ""])
            lines.extend([f"- {point}" for point in card.quotable_points])
            lines.append("")

        if card.keywords:
            lines.append(f"关键词：{', '.join(card.keywords)}")
            lines.append("")

        if card.personal_notes:
            lines.extend(["#### 个人备注", "", card.personal_notes, ""])

    return "\n".join(lines).rstrip() + "\n"
