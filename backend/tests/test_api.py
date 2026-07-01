from __future__ import annotations

from pathlib import Path

import fitz
import pytest
from docx import Document
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture()
def client(tmp_path: Path) -> TestClient:
    settings = Settings(
        project_root=tmp_path,
        data_dir=tmp_path / "data",
        database_path=tmp_path / "data" / "test.db",
        uploads_dir=tmp_path / "data" / "uploads",
        llm_api_key="",
        llm_base_url="https://example.test/v1",
        llm_model="",
    )
    return TestClient(create_app(settings))


def create_project(client: TestClient) -> int:
    response = client.post("/api/projects", json={"name": "因果推断", "description": "测试项目"})
    assert response.status_code == 200
    return response.json()["id"]


def build_pdf(path: Path) -> None:
    document = fitz.open()
    page = document.new_page()
    page.insert_text((72, 72), "This paper studies causal inference with observational data.")
    page.insert_text((72, 96), "The method combines matching and regression adjustment.")
    document.save(path)
    document.close()


def build_docx(path: Path) -> None:
    document = Document()
    document.add_paragraph("本资料讨论科研项目的研究背景。")
    document.add_paragraph("核心方法是把文献证据整理成结构化卡片。")
    document.save(path)


def test_upload_pdf_analyze_and_export(client: TestClient, tmp_path: Path) -> None:
    project_id = create_project(client)
    pdf_path = tmp_path / "paper.pdf"
    build_pdf(pdf_path)

    with pdf_path.open("rb") as handle:
        upload = client.post(
            f"/api/projects/{project_id}/documents",
            files={"file": ("paper.pdf", handle, "application/pdf")},
        )
    assert upload.status_code == 200
    document = upload.json()
    assert document["status"] == "ready"

    analyze = client.post(f"/api/documents/{document['id']}/analyze")
    assert analyze.status_code == 200
    card = analyze.json()
    assert card["title"] == "paper"
    assert card["key_findings"][0]["evidences"][0]["locator_type"] == "page"

    export = client.get(f"/api/projects/{project_id}/export.md")
    assert export.status_code == 200
    assert "# 因果推断" in export.text
    assert "paper.pdf" in export.text
    assert "p. 1" in export.text


def test_upload_docx_preserves_paragraph_evidence(client: TestClient, tmp_path: Path) -> None:
    project_id = create_project(client)
    docx_path = tmp_path / "notes.docx"
    build_docx(docx_path)

    with docx_path.open("rb") as handle:
        upload = client.post(
            f"/api/projects/{project_id}/documents",
            files={
                "file": (
                    "notes.docx",
                    handle,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
    assert upload.status_code == 200
    document = upload.json()
    assert document["status"] == "ready"

    analyze = client.post(f"/api/documents/{document['id']}/analyze")
    assert analyze.status_code == 200
    evidence = analyze.json()["key_findings"][0]["evidences"][0]
    assert evidence["locator_type"] == "paragraph"
    assert evidence["locator_value"] == "1"


def test_rejects_unsupported_file(client: TestClient, tmp_path: Path) -> None:
    project_id = create_project(client)
    text_path = tmp_path / "notes.txt"
    text_path.write_text("not supported", encoding="utf-8")

    with text_path.open("rb") as handle:
        response = client.post(
            f"/api/projects/{project_id}/documents",
            files={"file": ("notes.txt", handle, "text/plain")},
        )
    assert response.status_code == 400
    assert "仅支持" in response.json()["detail"]


def test_damaged_docx_is_recorded_as_failed(client: TestClient, tmp_path: Path) -> None:
    project_id = create_project(client)
    broken_path = tmp_path / "broken.docx"
    broken_path.write_bytes(b"this is not a docx")

    with broken_path.open("rb") as handle:
        response = client.post(
            f"/api/projects/{project_id}/documents",
            files={
                "file": (
                    "broken.docx",
                    handle,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
    assert response.status_code == 200
    assert response.json()["status"] == "failed"
    assert "Word" in response.json()["status_message"]

    analyze = client.post(f"/api/documents/{response.json()['id']}/analyze")
    assert analyze.status_code == 400


def test_card_update_does_not_require_reanalysis(client: TestClient, tmp_path: Path) -> None:
    project_id = create_project(client)
    docx_path = tmp_path / "editable.docx"
    build_docx(docx_path)

    with docx_path.open("rb") as handle:
        upload = client.post(
            f"/api/projects/{project_id}/documents",
            files={"file": ("editable.docx", handle, "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
    card = client.post(f"/api/documents/{upload.json()['id']}/analyze").json()

    update = client.put(
        f"/api/cards/{card['id']}",
        json={
            "personal_notes": "这篇适合放进开题背景。",
            "keywords": ["文献整理", "科研智能体"],
            "key_findings": [
                {
                    "text": "结构化卡片能降低后续综述整理成本。",
                    "evidences": card["key_findings"][0]["evidences"],
                }
            ],
        },
    )
    assert update.status_code == 200
    assert update.json()["personal_notes"] == "这篇适合放进开题背景。"
    assert "科研智能体" in update.json()["keywords"]
    assert update.json()["key_findings"][0]["text"] == "结构化卡片能降低后续综述整理成本。"
