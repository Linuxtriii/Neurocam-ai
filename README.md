# NEUROCAM // AI

A GenZ Cyberpunk-themed AI Exam & Study Assistant built with **FastAPI**, **FAISS**, **LangChain Text Splitters**, **pypdf**, and **Google GenAI (`gemini-2.5-flash` + `models/text-embedding-004`)**....

## Project Structure

```text
.
├── backend/
│   ├── __init__.py
│   ├── config.py        # Environment config & Gemini API key resolution
│   ├── main.py          # FastAPI server & REST API endpoints
│   ├── rag_engine.py    # pypdf extraction, LangChain chunking, FAISS & Gemini pipeline
│   └── schemas.py       # Pydantic request & structured output schemas
├── frontend/
│   ├── index.html       # Cyberpunk HUD layout (Tailwind CDN + Google Fonts)
│   ├── styles.css       # Neon mesh, cyber-grid, glassmorphic chamfered panels, glitch effects
│   └── app.js           # Upload, indexing, RAG chat, Flash Notes & Exam Hacker logic
├── .env.example
└── requirements.txt
```

## Setup & Run

1. **Install dependencies**
   ```powershell
   pip install -r requirements.txt
   ```

2. **Configure your Gemini API Key** (optional if entering directly in the UI sidebar)
   ```powershell
   Copy-Item .env.example .env
   # Edit .env and set GEMINI_API_KEY=your_actual_key
   ```

3. **Start the FastAPI server**
   ```powershell
   uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
   ```

4. **Open in browser**
   Visit `http://127.0.0.1:8000`
