from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import fitz
from docx import Document


SUPPORTED_EXTENSIONS = {".pdf", ".docx"}


@dataclass(frozen=True)
class TextSegment:
    locator_type: str
    locator_value: str
    text: str


class ParseError(Exception):
    pass


def parse_document(path: Path, filename: str) -> list[TextSegment]:
    suffix = Path(filename).suffix.lower()
    if suffix == ".pdf":
        return parse_pdf(path)
    if suffix == ".docx":
        return parse_docx(path)
    raise ParseError("仅支持 PDF 和 Word .docx 文件。")


def parse_pdf(path: Path) -> list[TextSegment]:
    try:
        pdf = fitz.open(path)
    except Exception as exc:  # pragma: no cover - fitz exception types vary by file
        raise ParseError("PDF 无法打开或文件已损坏。") from exc

    segments: list[TextSegment] = []
    with pdf:
        for index, page in enumerate(pdf, start=1):
            text = page.get_text("text").strip()
            if text:
                segments.append(TextSegment("page", str(index), text))

    if not segments:
        raise ParseError("没有从 PDF 中提取到可整理文本。")
    return segments


def parse_docx(path: Path) -> list[TextSegment]:
    try:
        document = Document(path)
    except Exception as exc:  # pragma: no cover - python-docx exception types vary
        raise ParseError("Word 文档无法打开或文件已损坏。") from exc

    segments: list[TextSegment] = []
    for index, paragraph in enumerate(document.paragraphs, start=1):
        text = paragraph.text.strip()
        if text:
            segments.append(TextSegment("paragraph", str(index), text))

    if not segments:
        raise ParseError("没有从 Word 文档中提取到可整理文本。")
    return segments


def build_llm_context(segments: list[TextSegment], max_chars: int = 18000) -> str:
    pieces: list[str] = []
    total = 0
    for segment in segments:
        marker = "页码" if segment.locator_type == "page" else "段落"
        chunk = f"[{marker} {segment.locator_value}]\n{segment.text.strip()}\n"
        if total + len(chunk) > max_chars:
            remaining = max_chars - total
            if remaining > 200:
                pieces.append(chunk[:remaining])
            pieces.append("\n[系统提示] 后续内容因长度限制被截断。")
            break
        pieces.append(chunk)
        total += len(chunk)
    return "\n".join(pieces).strip()
