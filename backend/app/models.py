from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""


class ProjectOut(BaseModel):
    id: int
    name: str
    description: str
    created_at: str


class DocumentOut(BaseModel):
    id: int
    project_id: int
    filename: str
    mime_type: str
    status: str
    status_message: str
    created_at: str
    updated_at: str


class EvidenceOut(BaseModel):
    locator_type: Literal["page", "paragraph", "file"]
    locator_value: str
    quote: str = ""


class FindingOut(BaseModel):
    id: int
    text: str
    evidences: list[EvidenceOut] = Field(default_factory=list)


class FindingUpdate(BaseModel):
    text: str
    evidences: list[EvidenceOut] = Field(default_factory=list)


class CardOut(BaseModel):
    id: int
    project_id: int
    document_id: int
    title: str
    document_type: str
    research_question: str
    methods: str
    data_materials: str
    key_findings: list[FindingOut] = Field(default_factory=list)
    limitations: str
    quotable_points: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    personal_notes: str
    created_at: str
    updated_at: str
    document: DocumentOut | None = None


class CardUpdate(BaseModel):
    title: str | None = None
    research_question: str | None = None
    methods: str | None = None
    data_materials: str | None = None
    key_findings: list[FindingUpdate] | None = None
    limitations: str | None = None
    quotable_points: list[str] | None = None
    keywords: list[str] | None = None
    personal_notes: str | None = None
