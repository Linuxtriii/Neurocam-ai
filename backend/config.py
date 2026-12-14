"""Configuration and environment helpers for NEUROCRAM // AI."""

from __future__ import annotations

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"

load_dotenv(BASE_DIR / ".env")

EMBEDDING_MODEL = "models/text-embedding-004"
EMBEDDING_FALLBACK_MODEL = "models/gemini-embedding-001"
GENERATION_MODEL = "gemini-3.5-flash-lite"
GENERATION_FALLBACK_MODEL = "gemini-2.5-flash"

CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200
TOP_K_CHUNKS = 5
MAX_CONTEXT_CHARS = 48000
MAX_FILE_SIZE_BYTES = 50 * 1024 * 1024  # 50 MB per PDF
GEMINI_TIMEOUT_MS = 60000  # 60s HTTP timeout per Gemini request


def resolve_api_key(provided_key: str | None = None) -> str:
    """Resolve Gemini API key from user input or .env fallback."""
    candidate = (provided_key or "").strip()
    if candidate:
        return candidate
    load_dotenv(BASE_DIR / ".env", override=False)
    env_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if env_key and env_key != "your_gemini_api_key_here":
        return env_key
    raise ValueError(
        "Gemini API key missing. Enter your key in the sidebar or set GEMINI_API_KEY in .env."
    )


def has_env_api_key() -> bool:
    """Check whether a non-placeholder GEMINI_API_KEY exists in the environment."""
    load_dotenv(BASE_DIR / ".env", override=False)
    env_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    return bool(env_key and env_key != "your_gemini_api_key_here")
