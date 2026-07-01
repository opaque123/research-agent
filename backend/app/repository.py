from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from .database import utc_now
from .models import CardOut, DocumentOut, EvidenceOut, FindingOut, ProjectOut
from .parsers import TextSegment


def _loads_list(value: str) -> list[Any]:
    try:
        parsed = json.loads(value)
        return parsed if isinstance(parsed, list) else []
    except json.JSONDecodeError:
        return []


def row_to_project(row: sqlite3.Row) -> ProjectOut:
    return ProjectOut(
        id=row["id"],
        name=row["name"],
        description=row["description"],
        created_at=row["created_at"],
    )


def row_to_document(row: sqlite3.Row) -> DocumentOut:
    return DocumentOut(
        id=row["id"],
        project_id=row["project_id"],
        filename=row["filename"],
        mime_type=row["mime_type"],
        status=row["status"],
        status_message=row["status_message"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def create_project(connection: sqlite3.Connection, name: str, description: str) -> ProjectOut:
    now = utc_now()
    cursor = connection.execute(
        "INSERT INTO projects (name, description, created_at) VALUES (?, ?, ?)",
        (name.strip(), description.strip(), now),
    )
    row = connection.execute("SELECT * FROM projects WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return row_to_project(row)


def list_projects(connection: sqlite3.Connection) -> list[ProjectOut]:
    rows = connection.execute("SELECT * FROM projects ORDER BY created_at DESC, id DESC").fetchall()
    return [row_to_project(row) for row in rows]


def get_project(connection: sqlite3.Connection, project_id: int) -> ProjectOut | None:
    row = connection.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
    return row_to_project(row) if row else None


def create_document(
    connection: sqlite3.Connection,
    *,
    project_id: int,
    filename: str,
    stored_path: Path,
    mime_type: str,
) -> DocumentOut:
    now = utc_now()
    cursor = connection.execute(
        """
        INSERT INTO documents
        (project_id, filename, stored_path, mime_type, status, status_message, created_at, updated_at)
        VALUES (?, ?, ?, ?, 'parsing', '', ?, ?)
        """,
        (project_id, filename, str(stored_path), mime_type, now, now),
    )
    row = connection.execute("SELECT * FROM documents WHERE id = ?", (cursor.lastrowid,)).fetchone()
    return row_to_document(row)


def list_documents(connection: sqlite3.Connection, project_id: int) -> list[DocumentOut]:
    rows = connection.execute(
        "SELECT * FROM documents WHERE project_id = ? ORDER BY created_at DESC, id DESC",
        (project_id,),
    ).fetchall()
    return [row_to_document(row) for row in rows]


def get_document_row(connection: sqlite3.Connection, document_id: int) -> sqlite3.Row | None:
    return connection.execute("SELECT * FROM documents WHERE id = ?", (document_id,)).fetchone()


def get_document(connection: sqlite3.Connection, document_id: int) -> DocumentOut | None:
    row = get_document_row(connection, document_id)
    return row_to_document(row) if row else None


def set_document_status(
    connection: sqlite3.Connection,
    document_id: int,
    status: str,
    status_message: str = "",
) -> None:
    connection.execute(
        "UPDATE documents SET status = ?, status_message = ?, updated_at = ? WHERE id = ?",
        (status, status_message, utc_now(), document_id),
    )


def store_segments(connection: sqlite3.Connection, document_id: int, segments: list[TextSegment]) -> None:
    connection.execute("DELETE FROM text_segments WHERE document_id = ?", (document_id,))
    connection.executemany(
        "INSERT INTO text_segments (document_id, locator_type, locator_value, text) VALUES (?, ?, ?, ?)",
        [(document_id, item.locator_type, item.locator_value, item.text) for item in segments],
    )
    extracted_text = "\n\n".join(
        f"[{segment.locator_type}:{segment.locator_value}] {segment.text}" for segment in segments
    )
    connection.execute(
        "UPDATE documents SET extracted_text = ?, status = 'ready', status_message = '', updated_at = ? WHERE id = ?",
        (extracted_text, utc_now(), document_id),
    )


def get_segments(connection: sqlite3.Connection, document_id: int) -> list[TextSegment]:
    rows = connection.execute(
        "SELECT locator_type, locator_value, text FROM text_segments WHERE document_id = ? ORDER BY id",
        (document_id,),
    ).fetchall()
    return [TextSegment(row["locator_type"], row["locator_value"], row["text"]) for row in rows]


def upsert_card(
    connection: sqlite3.Connection,
    *,
    project_id: int,
    document_id: int,
    payload: dict[str, Any],
    overwrite: bool,
) -> CardOut:
    existing = connection.execute("SELECT * FROM cards WHERE document_id = ?", (document_id,)).fetchone()
    now = utc_now()

    if existing and not overwrite:
        return get_card(connection, existing["id"])

    values = (
        project_id,
        document_id,
        payload["title"],
        payload["document_type"],
        payload["research_question"],
        payload["methods"],
        payload["data_materials"],
        payload["limitations"],
        json.dumps(payload["quotable_points"], ensure_ascii=False),
        json.dumps(payload["keywords"], ensure_ascii=False),
        payload["personal_notes"],
        now,
        now,
    )

    if existing:
        connection.execute(
            """
            UPDATE cards
            SET title = ?, document_type = ?, research_question = ?, methods = ?, data_materials = ?,
                limitations = ?, quotable_points_json = ?, keywords_json = ?, personal_notes = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (
                payload["title"],
                payload["document_type"],
                payload["research_question"],
                payload["methods"],
                payload["data_materials"],
                payload["limitations"],
                json.dumps(payload["quotable_points"], ensure_ascii=False),
                json.dumps(payload["keywords"], ensure_ascii=False),
                payload["personal_notes"],
                now,
                existing["id"],
            ),
        )
        card_id = existing["id"]
    else:
        cursor = connection.execute(
            """
            INSERT INTO cards
            (project_id, document_id, title, document_type, research_question, methods, data_materials,
             limitations, quotable_points_json, keywords_json, personal_notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            values,
        )
        card_id = cursor.lastrowid

    connection.execute("DELETE FROM findings WHERE card_id = ?", (card_id,))
    connection.executemany(
        "INSERT INTO findings (card_id, text, evidence_json) VALUES (?, ?, ?)",
        [
            (card_id, finding["text"], json.dumps(finding["evidences"], ensure_ascii=False))
            for finding in payload["key_findings"]
        ],
    )
    return get_card(connection, card_id)


def list_cards(connection: sqlite3.Connection, project_id: int) -> list[CardOut]:
    rows = connection.execute(
        "SELECT * FROM cards WHERE project_id = ? ORDER BY updated_at DESC, id DESC",
        (project_id,),
    ).fetchall()
    return [card_from_row(connection, row, include_document=True) for row in rows]


def get_card(connection: sqlite3.Connection, card_id: int) -> CardOut | None:
    row = connection.execute("SELECT * FROM cards WHERE id = ?", (card_id,)).fetchone()
    return card_from_row(connection, row, include_document=True) if row else None


def get_card_by_document(connection: sqlite3.Connection, document_id: int) -> CardOut | None:
    row = connection.execute("SELECT * FROM cards WHERE document_id = ?", (document_id,)).fetchone()
    return card_from_row(connection, row, include_document=True) if row else None


def card_from_row(
    connection: sqlite3.Connection,
    row: sqlite3.Row,
    *,
    include_document: bool,
) -> CardOut:
    findings_rows = connection.execute(
        "SELECT * FROM findings WHERE card_id = ? ORDER BY id",
        (row["id"],),
    ).fetchall()
    findings = []
    for finding in findings_rows:
        evidences = [
            EvidenceOut(**item)
            for item in _loads_list(finding["evidence_json"])
            if isinstance(item, dict)
        ]
        findings.append(FindingOut(id=finding["id"], text=finding["text"], evidences=evidences))

    document = None
    if include_document:
        doc_row = connection.execute("SELECT * FROM documents WHERE id = ?", (row["document_id"],)).fetchone()
        document = row_to_document(doc_row) if doc_row else None

    return CardOut(
        id=row["id"],
        project_id=row["project_id"],
        document_id=row["document_id"],
        title=row["title"],
        document_type=row["document_type"],
        research_question=row["research_question"],
        methods=row["methods"],
        data_materials=row["data_materials"],
        key_findings=findings,
        limitations=row["limitations"],
        quotable_points=[str(item) for item in _loads_list(row["quotable_points_json"])],
        keywords=[str(item) for item in _loads_list(row["keywords_json"])],
        personal_notes=row["personal_notes"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        document=document,
    )


def update_card_fields(
    connection: sqlite3.Connection,
    card_id: int,
    fields: dict[str, Any],
) -> CardOut | None:
    existing = get_card(connection, card_id)
    if not existing:
        return None

    allowed = {
        "title": "title",
        "research_question": "research_question",
        "methods": "methods",
        "data_materials": "data_materials",
        "limitations": "limitations",
        "personal_notes": "personal_notes",
    }
    updates: list[str] = []
    values: list[Any] = []
    for api_name, db_name in allowed.items():
        if api_name in fields and fields[api_name] is not None:
            updates.append(f"{db_name} = ?")
            values.append(str(fields[api_name]))

    if "quotable_points" in fields and fields["quotable_points"] is not None:
        updates.append("quotable_points_json = ?")
        values.append(json.dumps(fields["quotable_points"], ensure_ascii=False))
    if "keywords" in fields and fields["keywords"] is not None:
        updates.append("keywords_json = ?")
        values.append(json.dumps(fields["keywords"], ensure_ascii=False))

    if updates:
        updates.append("updated_at = ?")
        values.append(utc_now())
        values.append(card_id)
        connection.execute(f"UPDATE cards SET {', '.join(updates)} WHERE id = ?", values)

    if "key_findings" in fields and fields["key_findings"] is not None:
        connection.execute("DELETE FROM findings WHERE card_id = ?", (card_id,))
        cleaned_findings = []
        for item in fields["key_findings"]:
            text = str(item.get("text", "")).strip()
            if not text:
                continue
            evidences = item.get("evidences", [])
            cleaned_findings.append((card_id, text, json.dumps(evidences, ensure_ascii=False)))
        if not cleaned_findings:
            cleaned_findings.append(
                (
                    card_id,
                    "待补充关键发现。",
                    json.dumps([{"locator_type": "file", "locator_value": "", "quote": ""}], ensure_ascii=False),
                )
            )
        connection.executemany(
            "INSERT INTO findings (card_id, text, evidence_json) VALUES (?, ?, ?)",
            cleaned_findings,
        )
        connection.execute("UPDATE cards SET updated_at = ? WHERE id = ?", (utc_now(), card_id))
    return get_card(connection, card_id)
