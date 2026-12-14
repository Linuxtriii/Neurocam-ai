"""Core RAG & GenAI engine powered by pypdf, LangChain splitters, FAISS, and Google GenAI."""

from __future__ import annotations

import io
import json
import logging
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any

import faiss
import numpy as np
import pymupdf
from google import genai
from google.genai import types
from langchain_text_splitters import RecursiveCharacterTextSplitter
from PIL import Image
from pypdf import PdfReader

from backend.config import (
    CHUNK_OVERLAP,
    CHUNK_SIZE,
    EMBEDDING_FALLBACK_MODEL,
    EMBEDDING_MODEL,
    GEMINI_TIMEOUT_MS,
    GENERATION_FALLBACK_MODEL,
    GENERATION_MODEL,
    MAX_CONTEXT_CHARS,
    MAX_FILE_SIZE_BYTES,
    TOP_K_CHUNKS,
)
from backend.schemas import ChatMessage, ExamHackerPayload, FlashNotesPayload

logger = logging.getLogger("neurocram.rag")

VALID_DOC_CATEGORIES = {"syllabus", "pyq", "notes"}


def normalize_doc_category(raw: str | None) -> str:
    val = (raw or "notes").strip().lower()
    return val if val in VALID_DOC_CATEGORIES else "notes"


@dataclass
class StoredDocument:
    doc_id: str
    filename: str
    pages: list[tuple[int, str]]
    page_count: int
    size_bytes: int
    total_chars: int
    doc_category: str = "notes"
    extraction_mode: str = "digital"
    ocr_pages: int = 0
    digital_pages: int = 0


@dataclass
class TextChunk:
    chunk_id: int
    doc_id: str
    filename: str
    page_num: int
    text: str
    doc_category: str = "notes"


class NeuroCramEngine:
    """Thread-safe in-memory document store, FAISS vector index, and Gemini pipeline."""

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self.documents: dict[str, StoredDocument] = {}
        self.chunks: list[TextChunk] = []
        self.index: faiss.IndexFlatIP | None = None
        self.embedding_dim: int | None = None
        self.active_embedding_model: str = EMBEDDING_MODEL
        self.active_generation_model: str = GENERATION_MODEL
        self.is_indexed: bool = False
        self._splitter = RecursiveCharacterTextSplitter(
            chunk_size=CHUNK_SIZE,
            chunk_overlap=CHUNK_OVERLAP,
            separators=["\n\n", "\n", ". ", " ", ""],
        )

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            files = [
                {
                    "doc_id": doc.doc_id,
                    "filename": doc.filename,
                    "page_count": doc.page_count,
                    "size_bytes": doc.size_bytes,
                    "total_chars": doc.total_chars,
                    "doc_category": doc.doc_category,
                    "extraction_mode": doc.extraction_mode,
                    "ocr_pages": doc.ocr_pages,
                    "digital_pages": doc.digital_pages,
                }
                for doc in self.documents.values()
            ]
            category_counts = {
                "syllabus": sum(1 for d in self.documents.values() if d.doc_category == "syllabus"),
                "pyq": sum(1 for d in self.documents.values() if d.doc_category == "pyq"),
                "notes": sum(1 for d in self.documents.values() if d.doc_category == "notes"),
            }
            return {
                "files": files,
                "file_count": len(files),
                "category_counts": category_counts,
                "total_pages": sum(d.page_count for d in self.documents.values()),
                "is_indexed": self.is_indexed,
                "total_chunks": len(self.chunks) if self.is_indexed else 0,
                "embedding_model": self.active_embedding_model,
                "generation_model": self.active_generation_model,
            }

    def list_files(self) -> list[dict[str, Any]]:
        with self._lock:
            return [
                {
                    "doc_id": doc.doc_id,
                    "filename": doc.filename,
                    "page_count": doc.page_count,
                    "size_bytes": doc.size_bytes,
                    "total_chars": doc.total_chars,
                    "doc_category": doc.doc_category,
                    "extraction_mode": doc.extraction_mode,
                    "ocr_pages": doc.ocr_pages,
                    "digital_pages": doc.digital_pages,
                }
                for doc in self.documents.values()
            ]

    def _ocr_page_image(
        self,
        client: genai.Client,
        page_num: int,
        image_bytes: bytes,
        mime_type: str,
    ) -> tuple[int, str]:
        """Run Gemini Vision OCR on a single rendered PDF page image."""
        ocr_prompt = (
            "Extract all text, mathematical formulas, question numbers, marks, and diagrams/tables "
            "accurately from this page image. Preserve structure and do not add commentary."
        )
        response, _ = self._generate_with_fallback(
            client=client,
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type=mime_type),
                ocr_prompt,
            ],
            system_instruction="You are a high-precision academic OCR engine.",
            temperature=0.1,
        )
        text = (response.text or "").strip()
        return page_num, text

    def parse_pdf(
        self,
        file_bytes: bytes,
        filename: str,
        doc_category: str = "notes",
        api_key: str | None = None,
    ) -> StoredDocument:
        """Extract text page-by-page using fast digital extraction with Gemini Vision OCR fallback."""
        if not file_bytes:
            raise ValueError(f"'{filename}' is empty.")
        if len(file_bytes) > MAX_FILE_SIZE_BYTES:
            raise ValueError(f"'{filename}' exceeds the 50 MB size limit.")

        try:
            pdf_doc = pymupdf.open(stream=file_bytes, filetype="pdf")
        except Exception as exc:
            raise ValueError(f"Failed to read '{filename}' as a valid PDF: {exc}") from exc

        try:
            if pdf_doc.needs_pass:
                if not pdf_doc.authenticate(""):
                    raise ValueError(f"'{filename}' is password-protected.")

            page_count = len(pdf_doc)
            if page_count == 0:
                raise ValueError(f"'{filename}' contains zero pages.")

            pypdf_reader: PdfReader | None = None
            try:
                pypdf_reader = PdfReader(io.BytesIO(file_bytes))
                if pypdf_reader.is_encrypted:
                    pypdf_reader.decrypt("")
            except Exception:
                pypdf_reader = None

            page_texts: dict[int, str] = {}
            digital_pages = 0
            ocr_targets: list[tuple[int, bytes, str]] = []

            for idx in range(page_count):
                page_num = idx + 1
                page = pdf_doc[idx]
                raw_text = ""
                try:
                    raw_text = page.get_text("text") or ""
                except Exception:
                    raw_text = ""

                cleaned = "\n".join(line.rstrip() for line in raw_text.splitlines()).strip()

                if len(cleaned) < 30 and pypdf_reader is not None and idx < len(pypdf_reader.pages):
                    try:
                        alt_text = pypdf_reader.pages[idx].extract_text() or ""
                        alt_cleaned = "\n".join(line.rstrip() for line in alt_text.splitlines()).strip()
                        if len(alt_cleaned) > len(cleaned):
                            cleaned = alt_cleaned
                    except Exception:
                        pass

                if len(cleaned) >= 30:
                    page_texts[page_num] = cleaned
                    digital_pages += 1
                    continue

                # Fallback OCR: render page at 200 DPI via PyMuPDF and check if non-blank via Pillow
                pix = page.get_pixmap(dpi=200, alpha=False)
                img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
                lo, hi = img.convert("L").getextrema()
                if lo == hi:
                    if cleaned:
                        page_texts[page_num] = cleaned
                        digital_pages += 1
                    continue

                buf = io.BytesIO()
                img.save(buf, format="PNG", optimize=True)
                img_bytes = buf.getvalue()
                mime_type = "image/png"
                if len(img_bytes) > 3_500_000:
                    buf = io.BytesIO()
                    img.save(buf, format="JPEG", quality=88, optimize=True)
                    img_bytes = buf.getvalue()
                    mime_type = "image/jpeg"

                ocr_targets.append((page_num, img_bytes, mime_type))
                if cleaned:
                    page_texts[page_num] = cleaned
        finally:
            pdf_doc.close()

        ocr_pages = 0
        if ocr_targets:
            if not (api_key and api_key.strip()):
                raise ValueError(
                    f"Scanned/image pages detected in '{filename}' ({len(ocr_targets)} page(s)). "
                    "Enter your Gemini API key in the sidebar or .env to activate Vision OCR."
                )

            client = self._make_client(api_key.strip())
            workers = min(4, len(ocr_targets))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                ocr_results = list(
                    pool.map(
                        lambda item: self._ocr_page_image(client, item[0], item[1], item[2]),
                        ocr_targets,
                    )
                )

            for page_num, ocr_text in ocr_results:
                if ocr_text:
                    page_texts[page_num] = ocr_text
                    ocr_pages += 1

        extracted_pages: list[tuple[int, str]] = []
        total_chars = 0
        for page_num in sorted(page_texts):
            text = page_texts[page_num].strip()
            if text:
                extracted_pages.append((page_num, text))
                total_chars += len(text)

        if not extracted_pages:
            raise ValueError(
                f"No extractable text found in '{filename}' even after Vision OCR."
            )

        if ocr_pages > 0 and digital_pages > 0:
            extraction_mode = "hybrid"
        elif ocr_pages > 0:
            extraction_mode = "ocr"
        else:
            extraction_mode = "digital"

        return StoredDocument(
            doc_id=uuid.uuid4().hex[:12],
            filename=filename,
            pages=extracted_pages,
            page_count=page_count,
            size_bytes=len(file_bytes),
            total_chars=total_chars,
            doc_category=normalize_doc_category(doc_category),
            extraction_mode=extraction_mode,
            ocr_pages=ocr_pages,
            digital_pages=digital_pages,
        )

    def add_document(self, doc: StoredDocument) -> dict[str, Any]:
        """Store a parsed document (replacing any prior upload with the same filename)."""
        with self._lock:
            existing_ids = [
                did for did, d in self.documents.items() if d.filename.lower() == doc.filename.lower()
            ]
            for old_id in existing_ids:
                del self.documents[old_id]

            self.documents[doc.doc_id] = doc
            self.is_indexed = False
            self.index = None
            self.chunks = []

            return {
                "doc_id": doc.doc_id,
                "filename": doc.filename,
                "page_count": doc.page_count,
                "size_bytes": doc.size_bytes,
                "total_chars": doc.total_chars,
                "doc_category": doc.doc_category,
                "extraction_mode": doc.extraction_mode,
                "ocr_pages": doc.ocr_pages,
                "digital_pages": doc.digital_pages,
            }

    def update_document_category(self, doc_id: str, doc_category: str) -> dict[str, Any] | None:
        """Update the category tag of an uploaded document and its indexed chunks."""
        normalized = normalize_doc_category(doc_category)
        with self._lock:
            doc = self.documents.get(doc_id)
            if doc is None:
                return None
            doc.doc_category = normalized
            for chunk in self.chunks:
                if chunk.doc_id == doc_id:
                    chunk.doc_category = normalized
            return {
                "doc_id": doc.doc_id,
                "filename": doc.filename,
                "page_count": doc.page_count,
                "size_bytes": doc.size_bytes,
                "total_chars": doc.total_chars,
                "doc_category": doc.doc_category,
                "extraction_mode": doc.extraction_mode,
                "ocr_pages": doc.ocr_pages,
                "digital_pages": doc.digital_pages,
            }

    def remove_document(self, doc_id: str) -> bool:
        """Remove a document by ID and invalidate the current index."""
        with self._lock:
            if doc_id not in self.documents:
                return False
            del self.documents[doc_id]
            self.is_indexed = False
            self.index = None
            self.chunks = []
            return True

    @staticmethod
    def _make_client(api_key: str) -> genai.Client:
        return genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=GEMINI_TIMEOUT_MS),
        )

    def _embed_batch(
        self,
        client: genai.Client,
        batch: list[str],
        model_name: str,
        task_type: str,
    ) -> list[list[float]]:
        resp = client.models.embed_content(
            model=model_name,
            contents=batch,
            config=types.EmbedContentConfig(task_type=task_type),
        )
        if not resp.embeddings:
            raise RuntimeError("Embedding API returned an empty embedding list.")
        return [list(emb.values) for emb in resp.embeddings]

    def _embed_texts(
        self,
        client: genai.Client,
        texts: list[str],
        task_type: str = "RETRIEVAL_DOCUMENT",
    ) -> tuple[np.ndarray, str]:
        """Generate normalized float32 embeddings using Google GenAI SDK."""
        if not texts:
            raise ValueError("No text chunks available to embed.")

        model_to_use = self.active_embedding_model
        batch_size = 100
        batches = [texts[start : start + batch_size] for start in range(0, len(texts), batch_size)]

        # Run batch 0 first to confirm active model (and handle fallback once if needed)
        try:
            first_vectors = self._embed_batch(client, batches[0], model_to_use, task_type)
        except Exception as exc:
            err_msg = str(exc).lower()
            if (
                model_to_use == EMBEDDING_MODEL
                and ("not_found" in err_msg or "404" in err_msg or "not found" in err_msg)
            ):
                logger.warning(
                    "Primary embedding model %s unavailable; falling back to %s",
                    EMBEDDING_MODEL,
                    EMBEDDING_FALLBACK_MODEL,
                )
                model_to_use = EMBEDDING_FALLBACK_MODEL
                first_vectors = self._embed_batch(client, batches[0], model_to_use, task_type)
            else:
                raise

        vectors: list[list[float]] = list(first_vectors)
        if len(batches) > 1:
            workers = min(4, len(batches) - 1)
            with ThreadPoolExecutor(max_workers=workers) as pool:
                rest_results = list(
                    pool.map(
                        lambda b: self._embed_batch(client, b, model_to_use, task_type),
                        batches[1:],
                    )
                )
            for batch_vecs in rest_results:
                vectors.extend(batch_vecs)

        matrix = np.array(vectors, dtype=np.float32)
        if matrix.ndim != 2 or matrix.shape[0] != len(texts):
            raise RuntimeError("Unexpected embedding matrix shape returned by Gemini API.")
        faiss.normalize_L2(matrix)
        return matrix, model_to_use

    def build_index(self, api_key: str) -> dict[str, Any]:
        """Chunk all uploaded documents, embed them, and build a FAISS cosine index."""
        with self._lock:
            if not self.documents:
                raise ValueError("Upload at least one PDF before initializing the neural index.")
            docs_snapshot = list(self.documents.values())

        built_chunks: list[TextChunk] = []
        chunk_counter = 0
        for doc in docs_snapshot:
            for page_num, page_text in doc.pages:
                pieces = self._splitter.split_text(page_text)
                for piece in pieces:
                    clean_piece = piece.strip()
                    if not clean_piece:
                        continue
                    built_chunks.append(
                        TextChunk(
                            chunk_id=chunk_counter,
                            doc_id=doc.doc_id,
                            filename=doc.filename,
                            page_num=page_num,
                            text=clean_piece,
                            doc_category=doc.doc_category,
                        )
                    )
                    chunk_counter += 1

        if not built_chunks:
            raise ValueError("Unable to produce text chunks from the uploaded PDFs.")

        client = self._make_client(api_key)
        self.active_embedding_model = EMBEDDING_MODEL
        matrix, used_model = self._embed_texts(
            client,
            [c.text for c in built_chunks],
            task_type="RETRIEVAL_DOCUMENT",
        )

        dim = int(matrix.shape[1])
        index = faiss.IndexFlatIP(dim)
        index.add(matrix)

        with self._lock:
            self.chunks = built_chunks
            self.index = index
            self.embedding_dim = dim
            self.active_embedding_model = used_model
            self.is_indexed = True

        return {
            "files_indexed": len(docs_snapshot),
            "total_pages": sum(d.page_count for d in docs_snapshot),
            "total_chunks": len(built_chunks),
            "embedding_dim": dim,
            "embedding_model": used_model,
        }

    def retrieve(
        self,
        query: str,
        api_key: str,
        top_k: int = TOP_K_CHUNKS,
        category_filter: set[str] | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve top-k matching chunks from the FAISS index, optionally filtered by doc category."""
        with self._lock:
            if not self.is_indexed or self.index is None or not self.chunks:
                raise ValueError(
                    "Neural index is not initialized. Upload PDFs and click INITIALIZE NEURAL INDEX."
                )
            index = self.index
            chunks = self.chunks

        client = self._make_client(api_key)
        query_vec, _ = self._embed_texts(client, [query], task_type="RETRIEVAL_QUERY")

        search_k = min(len(chunks), top_k * 5 if category_filter else top_k)
        scores, indices = index.search(query_vec, search_k)

        results: list[dict[str, Any]] = []
        for score, idx in zip(scores[0], indices[0]):
            if idx < 0 or idx >= len(chunks):
                continue
            chunk = chunks[idx]
            if category_filter and chunk.doc_category not in category_filter:
                continue
            results.append(
                {
                    "chunk_id": chunk.chunk_id,
                    "filename": chunk.filename,
                    "page_num": chunk.page_num,
                    "doc_category": chunk.doc_category,
                    "text": chunk.text,
                    "score": round(float(score), 4),
                }
            )
            if len(results) >= top_k:
                break
        return results

    def _build_corpus_context(
        self,
        max_chars: int = MAX_CONTEXT_CHARS,
        prioritize_exam_docs: bool = False,
    ) -> tuple[str, list[dict[str, Any]]]:
        """Build a balanced, category-labeled multi-document context string."""
        with self._lock:
            if not self.documents:
                raise ValueError("No PDFs uploaded. Upload lecture notes, syllabus, or PYQs first.")
            docs = list(self.documents.values())

        # Group by category so Syllabus and PYQ papers retain dedicated budget
        grouped: dict[str, list[StoredDocument]] = {"syllabus": [], "pyq": [], "notes": []}
        for doc in docs:
            grouped[normalize_doc_category(doc.doc_category)].append(doc)

        if prioritize_exam_docs:
            weights = {"syllabus": 0.34, "pyq": 0.42, "notes": 0.24}
        else:
            weights = {"syllabus": 0.25, "pyq": 0.25, "notes": 0.50}

        active_cats = [cat for cat, items in grouped.items() if items]
        total_active_weight = sum(weights[c] for c in active_cats) or 1.0

        sections: list[str] = []
        sources: list[dict[str, Any]] = []

        cat_labels = {
            "syllabus": "SYLLABUS",
            "pyq": "PYQ PAPER",
            "notes": "STUDY NOTES",
        }

        for cat in ("syllabus", "pyq", "notes"):
            cat_docs = grouped[cat]
            if not cat_docs:
                continue
            cat_budget = int(max_chars * (weights[cat] / total_active_weight))
            per_doc_budget = max(3500, cat_budget // len(cat_docs))

            for doc in cat_docs:
                sources.append(
                    {
                        "filename": doc.filename,
                        "page_count": doc.page_count,
                        "doc_category": doc.doc_category,
                    }
                )
                label = cat_labels.get(doc.doc_category, "STUDY NOTES")
                doc_parts: list[str] = [
                    f"=== [{label}] DOCUMENT: {doc.filename} ({doc.page_count} pages) ==="
                ]
                used = 0

                pages = doc.pages
                total_doc_chars = sum(len(text) for _, text in pages)
                if total_doc_chars <= per_doc_budget:
                    selected_pages = pages
                else:
                    step = max(1, len(pages) // max(1, per_doc_budget // 1800))
                    selected_pages = pages[::step]
                    if pages[-1] not in selected_pages:
                        selected_pages.append(pages[-1])

                for page_num, text in selected_pages:
                    block = f"[Source ({label}): {doc.filename}, p. {page_num}]\n{text}\n"
                    if used + len(block) > per_doc_budget and used > 0:
                        remaining = per_doc_budget - used
                        if remaining > 300:
                            doc_parts.append(block[:remaining] + "\n...[truncated]...")
                        break
                    doc_parts.append(block)
                    used += len(block)

                sections.append("\n".join(doc_parts))

        return "\n\n".join(sections), sources

    def chat(self, question: str, history: list[ChatMessage], api_key: str) -> dict[str, Any]:
        """Answer a student's question grounded in retrieved FAISS context."""
        retrieved = self.retrieve(question, api_key=api_key, top_k=TOP_K_CHUNKS)
        if not retrieved:
            raise ValueError("No relevant context found in the indexed documents.")

        context_blocks = [
            f"[{i}] Source: {item['filename']} (Page {item['page_num']}, Relevance {item['score']:.2f})\n{item['text']}"
            for i, item in enumerate(retrieved, start=1)
        ]
        context_text = "\n\n---\n\n".join(context_blocks)

        history_lines: list[str] = []
        for msg in history[-6:]:
            role_label = "STUDENT" if msg.role == "user" else "NEUROCRAM"
            history_lines.append(f"{role_label}: {msg.content}")
        history_block = "\n".join(history_lines) if history_lines else "None"

        system_instruction = (
            "You are NEUROCRAM // AI, a sharp, high-precision academic & exam study assistant. "
            "Answer the student's question strictly using the provided retrieved study context. "
            "Rules:\n"
            "1. Cite sources inline as [filename, p. X] wherever facts, definitions, or formulas come from the context.\n"
            "2. Format responses cleanly with Markdown: headings, concise bullet points, bold key terms, and fenced code blocks (with language tags) for code/algorithms.\n"
            "3. If the uploaded notes do not contain the exact answer, clearly state what is missing rather than fabricating facts, while summarizing any related concepts present in the notes.\n"
            "4. Be crisp, student-friendly, and exam-oriented."
        )

        prompt = (
            f"RECENT CONVERSATION:\n{history_block}\n\n"
            f"RETRIEVED STUDY CONTEXT:\n{context_text}\n\n"
            f"STUDENT QUESTION:\n{question}"
        )

        client = self._make_client(api_key)
        response, used_model = self._generate_with_fallback(
            client=client,
            contents=prompt,
            system_instruction=system_instruction,
            temperature=0.3,
        )

        answer = (response.text or "").strip()
        if not answer:
            raise RuntimeError("Gemini returned an empty response.")

        citations = []
        seen_cites: set[tuple[str, int]] = set()
        for item in retrieved:
            key = (item["filename"], item["page_num"])
            if key in seen_cites:
                continue
            seen_cites.add(key)
            snippet = item["text"][:180].replace("\n", " ").strip()
            if len(item["text"]) > 180:
                snippet += "..."
            citations.append(
                {
                    "filename": item["filename"],
                    "page_num": item["page_num"],
                    "score": item["score"],
                    "snippet": snippet,
                }
            )

        return {
            "answer": answer,
            "citations": citations,
            "model_used": used_model,
        }

    def summarize(self, api_key: str, focus_topic: str | None = None) -> dict[str, Any]:
        """Generate structured Flash Notes (TL;DR, Core Concepts, Formulas, Cheat-Sheet)."""
        with self._lock:
            if not self.is_indexed:
                raise ValueError(
                    "Neural index is not initialized. Upload PDFs and click INITIALIZE NEURAL INDEX first."
                )

        # If a focus topic is specified, augment corpus with top RAG hits
        corpus_text, sources = self._build_corpus_context()
        rag_focus_block = ""
        if focus_topic and focus_topic.strip():
            hits = self.retrieve(focus_topic.strip(), api_key=api_key, top_k=6)
            rag_focus_block = "\n\nHIGH-PRIORITY FOCUS EXCERPTS:\n" + "\n\n".join(
                f"[{h['filename']}, p. {h['page_num']}] {h['text']}" for h in hits
            )

        system_instruction = (
            "You are NEUROCRAM // AI's Flash Notes Synthesizer. "
            "Transform the provided lecture notes/syllabus into ultra-high-yield revision material. "
            "Be accurate, dense with insight, and crystal clear. "
            "Produce valid JSON matching the exact schema requested: "
            "tldr (concise 3-5 sentence executive summary), "
            "core_concepts (4-8 essential concepts with title, explanation, importance), "
            "formulas_definitions (4-10 critical formulas, theorems, syntax rules, or formal definitions with term, expression_or_definition, usage_note), "
            "cheat_sheet_bullets (8-12 punchy, memorable night-before revision bullets)."
        )

        focus_note = f"Focus specifically on: {focus_topic.strip()}\n" if focus_topic and focus_topic.strip() else ""
        prompt = f"{focus_note}{rag_focus_block}\n\nSTUDY MATERIAL:\n{corpus_text}"

        client = self._make_client(api_key)
        response, used_model = self._generate_with_fallback(
            client=client,
            contents=prompt,
            system_instruction=system_instruction,
            temperature=0.25,
            response_schema=FlashNotesPayload,
        )

        parsed = self._parse_structured(response.text, FlashNotesPayload)
        data = parsed.model_dump()
        data["sources"] = sources
        data["markdown_export"] = self._format_flash_notes_markdown(data, focus_topic)
        data["model_used"] = used_model
        return data

    def suggest_exam(
        self,
        exam_mode: str,
        api_key: str,
        custom_focus: str | None = None,
        target_exam: str | None = None,
        paper_pattern: str | None = None,
        pyq_predictor: bool = True,
    ) -> dict[str, Any]:
        """Cross-analyze PYQs, Syllabus, and Study Notes for pattern-matched exam predictions."""
        with self._lock:
            if not self.is_indexed:
                raise ValueError(
                    "Neural index is not initialized. Upload PDFs and click INITIALIZE NEURAL INDEX first."
                )
            cat_counts = {
                "syllabus": sum(1 for d in self.documents.values() if d.doc_category == "syllabus"),
                "pyq": sum(1 for d in self.documents.values() if d.doc_category == "pyq"),
                "notes": sum(1 for d in self.documents.values() if d.doc_category == "notes"),
            }

        corpus_text, sources = self._build_corpus_context(prioritize_exam_docs=True)

        # Targeted FAISS retrieval across Syllabus & PYQ chunks
        rag_blocks: list[str] = []
        if cat_counts["syllabus"] > 0:
            syl_query = (
                f"{target_exam or exam_mode} syllabus modules units weightage topics "
                f"{custom_focus or ''}"
            ).strip()
            syl_hits = self.retrieve(
                syl_query, api_key=api_key, top_k=5, category_filter={"syllabus"}
            )
            if syl_hits:
                rag_blocks.append(
                    "SYLLABUS STRUCTURE HIGHLIGHTS:\n"
                    + "\n\n".join(
                        f"[{h['filename']}, p. {h['page_num']}] {h['text']}" for h in syl_hits
                    )
                )

        if cat_counts["pyq"] > 0:
            pyq_query = (
                f"{target_exam or exam_mode} question paper marks OR section module "
                f"{paper_pattern or ''} {custom_focus or ''}"
            ).strip()
            pyq_hits = self.retrieve(
                pyq_query, api_key=api_key, top_k=6, category_filter={"pyq"}
            )
            if pyq_hits:
                rag_blocks.append(
                    "PYQ QUESTION PAPER ARCHETYPE HIGHLIGHTS:\n"
                    + "\n\n".join(
                        f"[{h['filename']}, p. {h['page_num']}] {h['text']}" for h in pyq_hits
                    )
                )

        if custom_focus and custom_focus.strip():
            hits = self.retrieve(custom_focus.strip(), api_key=api_key, top_k=5)
            if hits:
                rag_blocks.append(
                    "TARGETED FOCUS EXCERPTS:\n"
                    + "\n\n".join(
                        f"[{h['filename']} ({h['doc_category'].upper()}), p. {h['page_num']}] {h['text']}"
                        for h in hits
                    )
                )

        rag_focus_block = ("\n\n" + "\n\n".join(rag_blocks)) if rag_blocks else ""

        mode_guidance = {
            "MAKAUT / Semester": (
                "Tailor predictions to university semester exams (such as MAKAUT B.Tech/BCA/MCA): "
                "emphasize Group A/B/C style 2-mark definitions/MCQs/short proofs, 5-mark derivations/worked examples, "
                "and 10-mark or 15-mark long multi-part questions with OR choice alternatives."
            ),
            "GATE CSE": (
                "Tailor predictions to GATE CSE competitive exam standards: "
                "prioritize conceptual traps, time/space complexity, numerical/MSQ/MCQ problem solving, "
                "and deep theoretical mastery across 1-mark/2-mark and multi-concept tiers."
            ),
            "Rapid Night-Before Cram": (
                "Tailor for maximum marks in minimal hours (80/20 Pareto rule): "
                "highlight guaranteed-hit topics, quick-win definitions, standard scoring templates, "
                "and high-weightage anchor questions."
            ),
        }.get(
            exam_mode,
            f"Tailor predictions specifically for the '{exam_mode}' exam format.",
        )

        target_label = (target_exam or "").strip() or f"{exam_mode} Target Exam"
        pattern_label = (paper_pattern or "").strip() or (
            "Match uploaded PYQ structure (module-wise weightage, 2-mark short/MCQ, 5-mark medium, 10-mark long with OR choices)"
        )

        system_instruction = (
            "You are NEUROCRAM // AI's PYQ Pattern & Exam Predictor Engine. "
            f"{mode_guidance} "
            "Strict Analytical Mandate:\n"
            "1. Cross-map every question found in the [PYQ PAPER] documents to its corresponding module/unit in the [SYLLABUS] documents (or infer modules from the available notes if no separate syllabus file is tagged).\n"
            "2. Detect recurring question archetypes and repeated topics, tagging frequency honestly (e.g. 'ASKED 3x', 'ASKED 2x', 'DUE THIS YEAR') and probability labels ('HIGH PROBABILITY', 'VERY HIGH', 'GAP TOPIC'). Never fabricate a count you cannot observe in the text.\n"
            "3. Identify syllabus gaps: topics explicitly in the Syllabus that were skipped or under-tested in recent PYQs and are due this year.\n"
            "4. Compute module-wise marks distribution (weight_pct summing cleanly toward ~100 across modules, estimated_marks, and trend_note).\n"
            "5. Build an exact, exam-ready Current-Year Predictive Question Paper (`predictive_paper`) structured strictly according to the PYQ's question pattern and the user's Paper Pattern Rules, including `or_alternative` choice questions where university/section format uses OR options (set `or_alternative` to empty string \"\" when a question has no OR alternative), plus concise `answer_outline` bullets.\n"
            "6. Also populate `high_roi_topics`, `probable_questions` (`two_mark`, `five_mark`, `ten_mark`), and `boss_fight_checklist` (6-10 items with unique ids 'bf-1'..'bf-10')."
        )

        focus_note = f"Extra user focus: {custom_focus.strip()}\n" if custom_focus and custom_focus.strip() else ""
        prompt = (
            f"SELECTED EXAM MODE: {exam_mode}\n"
            f"TARGET EXAM / YEAR: {target_label}\n"
            f"PAPER PATTERN RULES: {pattern_label}\n"
            f"PYQ PREDICTOR ACTIVE: {pyq_predictor}\n"
            f"UPLOADED CATEGORY COUNTS: Syllabus={cat_counts['syllabus']}, PYQ={cat_counts['pyq']}, Study Notes={cat_counts['notes']}\n"
            f"{focus_note}"
            f"{rag_focus_block}\n\n"
            f"CATEGORIZED CORPUS:\n{corpus_text}"
        )

        client = self._make_client(api_key)
        response, used_model = self._generate_with_fallback(
            client=client,
            contents=prompt,
            system_instruction=system_instruction,
            temperature=0.25,
            response_schema=ExamHackerPayload,
        )

        parsed = self._parse_structured(response.text, ExamHackerPayload)
        data = parsed.model_dump()
        data["exam_mode"] = exam_mode
        data["target_exam"] = target_label
        data["paper_pattern"] = pattern_label
        data["category_counts"] = cat_counts
        data["sources"] = sources
        data["model_used"] = used_model
        data["predictive_paper_markdown"] = self._format_predictive_paper_markdown(data)
        return data

    def _generate_with_fallback(
        self,
        client: genai.Client,
        contents: Any,
        system_instruction: str,
        temperature: float,
        response_schema: type[Any] | None = None,
    ) -> tuple[Any, str]:
        """Call Gemini generate_content with automatic model fallback and safe thinking config."""
        candidates = [self.active_generation_model]
        if GENERATION_FALLBACK_MODEL not in candidates:
            candidates.append(GENERATION_FALLBACK_MODEL)
        if GENERATION_MODEL not in candidates:
            candidates.append(GENERATION_MODEL)

        last_exc: Exception | None = None
        for model_name in candidates:
            cfg_kwargs: dict[str, Any] = {
                "system_instruction": system_instruction,
                "temperature": temperature,
            }
            if response_schema is not None:
                cfg_kwargs["response_mime_type"] = "application/json"
                cfg_kwargs["response_schema"] = response_schema
            if "2.5" in model_name:
                cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=0)

            retry_delays = (1.2, 2.5)
            for attempt in range(len(retry_delays) + 1):
                try:
                    resp = client.models.generate_content(
                        model=model_name,
                        contents=contents,
                        config=types.GenerateContentConfig(**cfg_kwargs),
                    )
                    return resp, model_name
                except Exception as exc:
                    msg = str(exc).lower()
                    if "thinking" in msg and "thinking_config" in cfg_kwargs:
                        cfg_kwargs.pop("thinking_config", None)
                        continue
                    if "503" in msg or "unavailable" in msg or "high demand" in msg or "overloaded" in msg:
                        last_exc = exc
                        if attempt < len(retry_delays):
                            delay = retry_delays[attempt]
                            logger.warning(
                                "Model %s busy (503/unavailable); retrying in %.1fs (attempt %d/%d).",
                                model_name,
                                delay,
                                attempt + 1,
                                len(retry_delays),
                            )
                            time.sleep(delay)
                            continue
                        logger.warning("Model %s still busy after retries; trying next fallback.", model_name)
                        break
                    if "not_found" in msg or "404" in msg or "no longer available" in msg:
                        logger.warning("Model %s unavailable (%s); trying next fallback.", model_name, exc)
                        if model_name == self.active_generation_model:
                            self.active_generation_model = GENERATION_FALLBACK_MODEL
                        last_exc = exc
                        break
                    raise

        assert last_exc is not None
        raise last_exc

    @staticmethod
    def _parse_structured(raw_text: str | None, model_cls: type[Any]) -> Any:
        if not raw_text:
            raise RuntimeError("Gemini returned an empty structured response.")
        cleaned = raw_text.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if lines and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()
        data = json.loads(cleaned)
        return model_cls.model_validate(data)

    @staticmethod
    def _format_flash_notes_markdown(data: dict[str, Any], focus_topic: str | None) -> str:
        lines = ["# NEUROCRAM // AI — FLASH NOTES"]
        if focus_topic and focus_topic.strip():
            lines.append(f"> **Focus:** {focus_topic.strip()}")
        source_names = ", ".join(s["filename"] for s in data.get("sources", []))
        if source_names:
            lines.append(f"> **Sources:** {source_names}")
        lines.append("")
        lines.append("## // TL;DR SUMMARY")
        lines.append(data.get("tldr", ""))
        lines.append("")
        lines.append("## // CORE CONCEPTS")
        for item in data.get("core_concepts", []):
            lines.append(f"### {item['title']}")
            lines.append(item["explanation"])
            lines.append(f"- **Exam Importance:** {item['importance']}")
            lines.append("")
        lines.append("## // MUST-KNOW FORMULAS & DEFINITIONS")
        for item in data.get("formulas_definitions", []):
            lines.append(f"- **{item['term']}:** `{item['expression_or_definition']}` — {item['usage_note']}")
        lines.append("")
        lines.append("## // CHEAT-SHEET BULLETS")
        for bullet in data.get("cheat_sheet_bullets", []):
            lines.append(f"- {bullet}")
        lines.append("")
        return "\n".join(lines)

    @staticmethod
    def _format_predictive_paper_markdown(data: dict[str, Any]) -> str:
        paper = data.get("predictive_paper") or {}
        title = paper.get("paper_title") or f"{data.get('target_exam', 'Exam')} — Suggestive Paper"
        lines = [
            f"# {title}",
            f"> **Mode:** {data.get('exam_mode', '')} | **Total Marks:** {paper.get('total_marks', 'N/A')} | **Duration:** {paper.get('duration', 'N/A')}",
        ]
        if data.get("paper_pattern"):
            lines.append(f"> **Pattern Rules:** {data['paper_pattern']}")
        lines.extend(["", "## // TACTICAL STRATEGY BRIEF", data.get("strategy_brief", ""), ""])

        repeated = data.get("repeated_hot_topics") or []
        if repeated:
            lines.append("## // REPEATED & HOT TOPICS (PYQ RADAR)")
            for item in repeated:
                lines.append(
                    f"- **{item['topic']}** `{item['frequency_badge']}` `{item['probability_label']} ({item['probability_pct']}%)` — *{item['module_name']}*: {item['gap_analysis']}"
                )
            lines.append("")

        dist = data.get("module_distribution") or []
        if dist:
            lines.append("## // MODULE-WISE MARKS DISTRIBUTION")
            for mod in dist:
                lines.append(
                    f"- **{mod['module_name']}**: {mod['weight_pct']}% ({mod['estimated_marks']}) — {mod['trend_note']}"
                )
            lines.append("")

        lines.append("## // PREDICTIVE QUESTION PAPER")
        lines.append("")
        for sec in paper.get("sections", []):
            lines.append(f"### {sec.get('section_name', 'SECTION')}")
            if sec.get("instructions"):
                lines.append(f"*{sec['instructions']}*")
            lines.append("")
            for q in sec.get("questions", []):
                lines.append(
                    f"**{q['q_no']}.** {q['question_text']} **[{q['marks']} Marks]** `[{q['module_ref']} | Prob: {q['probability_pct']}%]`"
                )
                or_alt = (q.get("or_alternative") or "").strip()
                if or_alt:
                    lines.append(f"  - **OR:** {or_alt}")
                outlines = q.get("answer_outline") or []
                if outlines:
                    lines.append(f"  - *Key Answering Points:* {' ; '.join(outlines)}")
                lines.append("")
        return "\n".join(lines)
