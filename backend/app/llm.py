from __future__ import annotations

import json
from typing import Any

import httpx

from .config import Settings
from .parsers import TextSegment, build_llm_context


class LLMError(Exception):
    pass


class ResearchLLMClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    async def generate_card(
        self,
        *,
        filename: str,
        document_type: str,
        segments: list[TextSegment],
    ) -> dict[str, Any]:
        if not self.settings.llm_api_key or not self.settings.llm_model:
            return self._generate_local_draft(filename, document_type, segments)

        context = build_llm_context(segments)
        prompt = f"""
请把下面科研资料整理成严格 JSON，不要输出 Markdown 或解释。

文件名：{filename}
资料类型：{document_type}

JSON schema:
{{
  "title": "资料标题",
  "document_type": "论文或资料",
  "research_question": "研究问题",
  "methods": "方法",
  "data_materials": "数据/材料",
  "key_findings": [
    {{
      "text": "关键发现",
      "evidences": [
        {{"locator_type": "page|paragraph|file", "locator_value": "页码或段落编号", "quote": "不超过80字的原文依据"}}
      ]
    }}
  ],
  "limitations": "局限",
  "quotable_points": ["可引用观点"],
  "keywords": ["关键词"],
  "personal_notes": ""
}}

要求：
- key_findings 至少 3 条，尽量每条带页码或段落编号。
- 不确定的信息写空字符串，不要编造。
- quote 只摘录必要短句。

资料正文：
{context}
"""
        payload = {
            "model": self.settings.llm_model,
            "messages": [
                {
                    "role": "system",
                    "content": "你是严谨的科研资料整理智能体，只输出可解析 JSON。",
                },
                {"role": "user", "content": prompt},
            ],
            "temperature": 0.2,
            "response_format": {"type": "json_object"},
        }
        headers = {
            "Authorization": f"Bearer {self.settings.llm_api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.settings.llm_base_url.rstrip('/')}/chat/completions"

        try:
            async with httpx.AsyncClient(timeout=90) as client:
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
                content = data["choices"][0]["message"]["content"]
                return normalize_card_payload(json.loads(content), filename, document_type, segments)
        except Exception as exc:
            raise LLMError(f"LLM 调用失败：{exc}") from exc

    def _generate_local_draft(
        self,
        filename: str,
        document_type: str,
        segments: list[TextSegment],
    ) -> dict[str, Any]:
        first = segments[0] if segments else TextSegment("file", filename, "")
        snippets = [segment for segment in segments[:3] if segment.text.strip()]
        findings = []
        for segment in snippets:
            summary = segment.text.strip().replace("\n", " ")[:160]
            findings.append(
                {
                    "text": summary or "待补充关键发现。",
                    "evidences": [
                        {
                            "locator_type": segment.locator_type,
                            "locator_value": segment.locator_value,
                            "quote": summary[:80],
                        }
                    ],
                }
            )

        if not findings:
            findings.append(
                {
                    "text": "待补充关键发现。",
                    "evidences": [
                        {
                            "locator_type": "file",
                            "locator_value": filename,
                            "quote": "",
                        }
                    ],
                }
            )

        return normalize_card_payload(
            {
                "title": filename.rsplit(".", 1)[0],
                "document_type": document_type,
                "research_question": "未配置 LLM_API_KEY/LLM_MODEL，已生成本地草稿；配置 .env 后可重新分析。",
                "methods": "",
                "data_materials": "",
                "key_findings": findings,
                "limitations": "",
                "quotable_points": [],
                "keywords": [],
                "personal_notes": "",
            },
            filename,
            document_type,
            segments or [first],
        )


def normalize_card_payload(
    raw: dict[str, Any],
    filename: str,
    document_type: str,
    segments: list[TextSegment],
) -> dict[str, Any]:
    first_segment = segments[0] if segments else TextSegment("file", filename, "")

    def string_value(key: str, default: str = "") -> str:
        value = raw.get(key, default)
        if value is None:
            return default
        if isinstance(value, str):
            return value.strip()
        return str(value).strip()

    def string_list(key: str) -> list[str]:
        value = raw.get(key, [])
        if isinstance(value, str):
            return [value.strip()] if value.strip() else []
        if not isinstance(value, list):
            return []
        return [str(item).strip() for item in value if str(item).strip()]

    findings: list[dict[str, Any]] = []
    raw_findings = raw.get("key_findings", [])
    if isinstance(raw_findings, list):
        for item in raw_findings:
            if isinstance(item, str):
                text = item.strip()
                evidences = []
            elif isinstance(item, dict):
                text = str(item.get("text", "")).strip()
                evidences = item.get("evidences", item.get("evidence", []))
            else:
                continue

            if not text:
                continue
            findings.append({"text": text, "evidences": normalize_evidences(evidences, first_segment, filename)})

    if not findings:
        findings.append(
            {
                "text": "待补充关键发现。",
                "evidences": normalize_evidences([], first_segment, filename),
            }
        )

    return {
        "title": string_value("title", filename.rsplit(".", 1)[0]) or filename.rsplit(".", 1)[0],
        "document_type": string_value("document_type", document_type) or document_type,
        "research_question": string_value("research_question"),
        "methods": string_value("methods"),
        "data_materials": string_value("data_materials"),
        "key_findings": findings,
        "limitations": string_value("limitations"),
        "quotable_points": string_list("quotable_points"),
        "keywords": string_list("keywords"),
        "personal_notes": string_value("personal_notes"),
    }


def normalize_evidences(
    raw_evidences: Any,
    first_segment: TextSegment,
    filename: str,
) -> list[dict[str, str]]:
    if not isinstance(raw_evidences, list):
        raw_evidences = []

    normalized: list[dict[str, str]] = []
    for evidence in raw_evidences:
        if not isinstance(evidence, dict):
            continue
        locator_type = str(evidence.get("locator_type", "")).strip()
        if locator_type not in {"page", "paragraph", "file"}:
            locator_type = first_segment.locator_type if first_segment.locator_type in {"page", "paragraph"} else "file"
        locator_value = str(evidence.get("locator_value", "")).strip()
        if not locator_value:
            locator_value = first_segment.locator_value if locator_type != "file" else filename
        quote = str(evidence.get("quote", "")).strip()
        normalized.append(
            {
                "locator_type": locator_type,
                "locator_value": locator_value,
                "quote": quote[:240],
            }
        )

    if not normalized:
        fallback_type = first_segment.locator_type if first_segment.locator_type in {"page", "paragraph"} else "file"
        normalized.append(
            {
                "locator_type": fallback_type,
                "locator_value": first_segment.locator_value if fallback_type != "file" else filename,
                "quote": first_segment.text.strip().replace("\n", " ")[:120],
            }
        )
    return normalized
