"""FastAPI server for NEUROCRAM // AI — serving static UI and RAG/GenAI REST endpoints."""

from __future__ import annotations

import asyncio
import logging
from typing import Annotated

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.config import FRONTEND_DIR, has_env_api_key, resolve_api_key
from backend.rag_engine import NeuroCramEngine, normalize_doc_category
from backend.schemas import (
    ChatRequest,
    IndexRequest,
    SuggestRequest,
    SummarizeRequest,
    UpdateFileCategoryRequest,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("neurocram.api")

app = FastAPI(
    title="NEUROCRAM // AI",
    description="GenZ Cyberpunk AI Exam & Study Assistant powered by FastAPI, FAISS, and Gemini 2.5 Flash",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

engine = NeuroCramEngine()


def _extract_key(body_key: str | None, header_key: str | None) -> str:
    try:
        return resolve_api_key(body_key or header_key)
    except ValueError as exc:
        raise HTTPException(status_code=401, detail=str(exc)) from exc


def _classify_gemini_error(exc: Exception) -> HTTPException:
    msg = str(exc)
    lower = msg.lower()
    if "api_key" in lower or "api key" in lower or "permission_denied" in lower or "403" in lower or "401" in lower:
        return HTTPException(status_code=401, detail=f"Gemini API authentication failed: {msg}")
    if "quota" in lower or "429" in lower or "resource_exhausted" in lower:
        return HTTPException(status_code=429, detail=f"Gemini API rate limit or quota exceeded: {msg}")
    if "503" in lower or "unavailable" in lower or "high demand" in lower or "overloaded" in lower:
        return HTTPException(
            status_code=503,
            detail="Gemini servers are temporarily experiencing high demand (503). Auto-retries finished — please try again in a few seconds.",
        )
    return HTTPException(status_code=500, detail=f"AI engine error: {msg}")


@app.get("/api/health")
async def health_check() -> dict:
    status = engine.get_status()
    status["status"] = "online"
    status["has_env_api_key"] = has_env_api_key()
    return status


@app.get("/api/files")
async def list_files() -> dict:
    return {"files": engine.list_files(), "is_indexed": engine.is_indexed}


@app.delete("/api/files/{doc_id}")
async def delete_file(doc_id: str) -> dict:
    removed = engine.remove_document(doc_id)
    if not removed:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")
    return {
        "deleted": doc_id,
        "status": engine.get_status(),
    }


@app.patch("/api/files/{doc_id}")
async def update_file_category(doc_id: str, payload: UpdateFileCategoryRequest) -> dict:
    updated = engine.update_document_category(doc_id, payload.doc_category)
    if updated is None:
        raise HTTPException(status_code=404, detail=f"Document '{doc_id}' not found.")
    return {
        "updated": updated,
        "status": engine.get_status(),
    }


@app.post("/api/upload")
async def upload_pdfs(
    files: Annotated[list[UploadFile], File(...)],
    api_key: Annotated[str, Form()] = "",
    build_index: Annotated[bool, Form()] = True,
    doc_category: Annotated[str, Form()] = "notes",
    x_gemini_api_key: Annotated[str | None, Header()] = None,
) -> dict:
    """Ingest one or more PDF files with category tag (syllabus|pyq|notes) and optionally build FAISS."""
    if not files:
        raise HTTPException(status_code=400, detail="No files provided.")

    category = normalize_doc_category(doc_category)
    uploaded_meta: list[dict] = []
    errors: list[str] = []

    try:
        optional_key: str | None = resolve_api_key(api_key or x_gemini_api_key)
    except ValueError:
        optional_key = None

    for upload in files:
        filename = upload.filename or "untitled.pdf"
        if not filename.lower().endswith(".pdf"):
            errors.append(f"'{filename}' skipped: only PDF files are supported.")
            continue
        try:
            content = await upload.read()
            parsed_doc = await asyncio.to_thread(
                engine.parse_pdf, content, filename, category, optional_key
            )
            meta = engine.add_document(parsed_doc)
            uploaded_meta.append(meta)
        except ValueError as exc:
            errors.append(str(exc))
        except Exception as exc:
            logger.exception("Unexpected upload failure for %s", filename)
            errors.append(f"'{filename}' failed: {exc}")

    if not uploaded_meta:
        detail = "; ".join(errors) if errors else "No valid PDFs were ingested."
        raise HTTPException(status_code=400, detail=detail)

    index_stats = None
    if build_index:
        resolved_key = _extract_key(api_key, x_gemini_api_key)
        try:
            index_stats = await asyncio.to_thread(engine.build_index, resolved_key)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:
            logger.exception("Index build failed during upload")
            raise _classify_gemini_error(exc) from exc

    return {
        "uploaded": uploaded_meta,
        "warnings": errors,
        "index_stats": index_stats,
        "status": engine.get_status(),
    }


@app.post("/api/index")
async def initialize_neural_index(
    payload: IndexRequest | None = None,
    x_gemini_api_key: Annotated[str | None, Header()] = None,
) -> dict:
    """Chunk, embed, and index all currently uploaded PDFs into FAISS."""
    resolved_key = _extract_key(payload.api_key if payload else None, x_gemini_api_key)
    try:
        stats = await asyncio.to_thread(engine.build_index, resolved_key)
        return {
            "message": "Neural index initialized.",
            "index_stats": stats,
            "status": engine.get_status(),
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Index initialization failed")
        raise _classify_gemini_error(exc) from exc


@app.post("/api/chat")
async def neural_chat(
    payload: ChatRequest,
    x_gemini_api_key: Annotated[str | None, Header()] = None,
) -> dict:
    """Answer a question via RAG over the indexed PDFs."""
    resolved_key = _extract_key(payload.api_key, x_gemini_api_key)
    try:
        return await asyncio.to_thread(
            engine.chat, payload.question.strip(), payload.history, resolved_key
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Chat endpoint failed")
        raise _classify_gemini_error(exc) from exc


@app.post("/api/summarize")
async def flash_notes_summary(
    payload: SummarizeRequest | None = None,
    x_gemini_api_key: Annotated[str | None, Header()] = None,
) -> dict:
    """Generate Bento-grid Flash Notes from uploaded documents."""
    req = payload or SummarizeRequest()
    resolved_key = _extract_key(req.api_key, x_gemini_api_key)
    try:
        return await asyncio.to_thread(
            engine.summarize, resolved_key, focus_topic=req.focus_topic
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Summarize endpoint failed")
        raise _classify_gemini_error(exc) from exc


@app.post("/api/suggest")
async def exam_hacker_suggest(
    payload: SuggestRequest | None = None,
    x_gemini_api_key: Annotated[str | None, Header()] = None,
) -> dict:
    """Generate Exam Hacker predictions and Boss Fight Checklist."""
    req = payload or SuggestRequest()
    resolved_key = _extract_key(req.api_key, x_gemini_api_key)
    try:
        return await asyncio.to_thread(
            engine.suggest_exam,
            exam_mode=req.exam_mode,
            api_key=resolved_key,
            custom_focus=req.custom_focus,
            target_exam=req.target_exam,
            paper_pattern=req.paper_pattern,
            pyq_predictor=req.pyq_predictor,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Suggest endpoint failed")
        raise _classify_gemini_error(exc) from exc


if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")


@app.get("/", include_in_schema=False)
async def serve_index() -> FileResponse:
    index_path = FRONTEND_DIR / "index.html"
    if not index_path.exists():
        raise HTTPException(status_code=404, detail="Frontend index.html not found.")
    return FileResponse(str(index_path))


@app.get("/favicon.ico", include_in_schema=False)
async def serve_favicon() -> FileResponse:
    icon_path = FRONTEND_DIR / "favicon.svg"
    if not icon_path.exists():
        raise HTTPException(status_code=404, detail="Favicon not found.")
    return FileResponse(str(icon_path), media_type="image/svg+xml")
