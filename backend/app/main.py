from __future__ import annotations

import shutil
import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from .config import Settings
from .database import connect, init_db
from .exporter import render_project_markdown
from .llm import LLMError, ResearchLLMClient
from .models import CardOut, CardUpdate, DocumentOut, ProjectCreate, ProjectOut
from .parsers import SUPPORTED_EXTENSIONS, ParseError, parse_document
from . import repository


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    settings.ensure_dirs()
    init_db(settings.database_path)

    app = FastAPI(title="科研资料整理智能体", version="0.1.0")
    app.state.settings = settings
    app.state.llm_client = ResearchLLMClient(settings)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def connection():
        db = connect(settings.database_path)
        try:
            yield db
            db.commit()
        finally:
            db.close()

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/projects", response_model=list[ProjectOut])
    def list_projects(db=Depends(connection)) -> list[ProjectOut]:
        return repository.list_projects(db)

    @app.post("/api/projects", response_model=ProjectOut)
    def create_project(payload: ProjectCreate, db=Depends(connection)) -> ProjectOut:
        return repository.create_project(db, payload.name, payload.description)

    @app.get("/api/projects/{project_id}/documents", response_model=list[DocumentOut])
    def list_documents(project_id: int, db=Depends(connection)) -> list[DocumentOut]:
        ensure_project(db, project_id)
        return repository.list_documents(db, project_id)

    @app.post("/api/projects/{project_id}/documents", response_model=DocumentOut)
    async def upload_document(
        project_id: int,
        file: UploadFile = File(...),
        db=Depends(connection),
    ) -> DocumentOut:
        ensure_project(db, project_id)
        original_name = Path(file.filename or "upload").name
        suffix = Path(original_name).suffix.lower()
        if suffix not in SUPPORTED_EXTENSIONS:
            raise HTTPException(status_code=400, detail="仅支持 PDF 和 Word .docx 文件。")

        document_id = uuid.uuid4().hex
        target_dir = settings.uploads_dir / str(project_id)
        target_dir.mkdir(parents=True, exist_ok=True)
        target_path = target_dir / f"{document_id}{suffix}"

        try:
            with target_path.open("wb") as buffer:
                shutil.copyfileobj(file.file, buffer)
        finally:
            await file.close()

        document = repository.create_document(
            db,
            project_id=project_id,
            filename=original_name,
            stored_path=target_path,
            mime_type=file.content_type or "application/octet-stream",
        )

        try:
            segments = parse_document(target_path, original_name)
            repository.store_segments(db, document.id, segments)
        except ParseError as exc:
            repository.set_document_status(db, document.id, "failed", str(exc))

        updated = repository.get_document(db, document.id)
        return updated

    @post_analyze_route(app, repository)
    async def analyze_document(
        document_id: int,
        overwrite: bool = Query(False, description="确认重跑并覆盖 AI 字段时传 true"),
        db=Depends(connection),
    ) -> CardOut:
        document_row = repository.get_document_row(db, document_id)
        if not document_row:
            raise HTTPException(status_code=404, detail="资料不存在。")
        if document_row["status"] == "failed":
            raise HTTPException(status_code=400, detail=document_row["status_message"] or "资料解析失败。")

        existing = repository.get_card_by_document(db, document_id)
        if existing and not overwrite:
            return existing

        segments = repository.get_segments(db, document_id)
        if not segments:
            raise HTTPException(status_code=400, detail="资料还没有可分析文本。")

        repository.set_document_status(db, document_id, "analyzing", "正在调用模型整理。")
        try:
            payload = await app.state.llm_client.generate_card(
                filename=document_row["filename"],
                document_type="论文" if document_row["filename"].lower().endswith(".pdf") else "资料",
                segments=segments,
            )
            card = repository.upsert_card(
                db,
                project_id=document_row["project_id"],
                document_id=document_id,
                payload=payload,
                overwrite=True,
            )
            repository.set_document_status(db, document_id, "complete", "")
            return card
        except LLMError as exc:
            repository.set_document_status(db, document_id, "failed", str(exc))
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    @app.get("/api/projects/{project_id}/cards", response_model=list[CardOut])
    def list_cards(project_id: int, db=Depends(connection)) -> list[CardOut]:
        ensure_project(db, project_id)
        return repository.list_cards(db, project_id)

    @app.get("/api/cards/{card_id}", response_model=CardOut)
    def get_card(card_id: int, db=Depends(connection)) -> CardOut:
        card = repository.get_card(db, card_id)
        if not card:
            raise HTTPException(status_code=404, detail="卡片不存在。")
        return card

    @app.put("/api/cards/{card_id}", response_model=CardOut)
    def update_card(card_id: int, payload: CardUpdate, db=Depends(connection)) -> CardOut:
        card = repository.update_card_fields(db, card_id, payload.model_dump(exclude_unset=True))
        if not card:
            raise HTTPException(status_code=404, detail="卡片不存在。")
        return card

    @app.get("/api/projects/{project_id}/export.md", response_class=PlainTextResponse)
    def export_markdown(project_id: int, db=Depends(connection)) -> PlainTextResponse:
        project = ensure_project(db, project_id)
        documents = repository.list_documents(db, project_id)
        cards = repository.list_cards(db, project_id)
        markdown = render_project_markdown(project=project, documents=documents, cards=cards)
        return PlainTextResponse(
            markdown,
            media_type="text/markdown; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="project-{project_id}.md"'},
        )

    mount_frontend(app, settings.project_root / "frontend" / "dist")
    return app


def post_analyze_route(app: FastAPI, _repository):
    return app.post("/api/documents/{document_id}/analyze", response_model=CardOut)


def ensure_project(db, project_id: int) -> ProjectOut:
    project = repository.get_project(db, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在。")
    return project


def mount_frontend(app: FastAPI, frontend_dist: Path) -> None:
    index_path = frontend_dist / "index.html"
    assets_path = frontend_dist / "assets"
    if not index_path.exists():
        return
    if assets_path.exists():
        app.mount("/assets", StaticFiles(directory=assets_path), name="assets")

    @app.get("/", include_in_schema=False)
    def frontend_index() -> FileResponse:
        return FileResponse(index_path)


app = create_app()
