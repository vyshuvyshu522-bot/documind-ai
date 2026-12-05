import json
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, File, HTTPException, Response, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

import database
import services

MAX_UPLOAD_BYTES = 20 * 1024 * 1024


@asynccontextmanager
async def lifespan(app: FastAPI):
    database.init_db()
    services.get_model()
    yield


app = FastAPI(title="DocuMind AI", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class AskRequest(BaseModel):
    doc_id: int
    question: str = Field(min_length=1, max_length=2000)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def doc_to_dict(row) -> dict:
    summary = json.loads(row["summary"]) if row["summary"] else None
    return {
        "id": row["id"],
        "filename": row["filename"],
        "page_count": row["page_count"],
        "upload_date": row["upload_date"],
        "summary": summary,
    }


def message_to_dict(row) -> dict:
    return {
        "id": row["id"],
        "role": row["role"],
        "content": row["content"],
        "sources": json.loads(row["sources"]) if row["sources"] else [],
        "created_at": row["created_at"],
    }


def get_document_or_404(conn, doc_id: int):
    row = conn.execute("SELECT * FROM documents WHERE id = ?", (doc_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return row


@app.get("/api/health")
def health():
    return {"status": "ok", "model": services.MODEL_NAME}


@app.post("/api/upload", status_code=201)
def upload(file: UploadFile = File(...)):
    filename = os.path.basename(file.filename or "")
    ext = os.path.splitext(filename)[1].lower()
    if ext not in (".pdf", ".txt"):
        raise HTTPException(status_code=400, detail="Only .pdf and .txt files are supported.")

    data = file.file.read(MAX_UPLOAD_BYTES + 1)
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="File is too large. The limit is 20 MB.")

    try:
        pages = services.extract_pages(filename, data)
    except services.ExtractionError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    chunks = services.build_chunks(pages)
    if not chunks:
        raise HTTPException(
            status_code=422,
            detail="No readable text found. Scanned PDFs need OCR before they can be searched.",
        )

    vectors = services.embed([c["text"] for c in chunks])

    with database.get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO documents (filename, page_count, upload_date, summary) VALUES (?, ?, ?, NULL)",
            (filename, len(pages), now_iso()),
        )
        doc_id = cur.lastrowid
        conn.executemany(
            "INSERT INTO chunks (document_id, page_number, chunk_index, text, embedding) VALUES (?, ?, ?, ?, ?)",
            [
                (doc_id, c["page_number"], c["chunk_index"], c["text"], vectors[i].tobytes())
                for i, c in enumerate(chunks)
            ],
        )
        row = get_document_or_404(conn, doc_id)
        return doc_to_dict(row)


@app.get("/api/documents")
def list_documents():
    with database.get_conn() as conn:
        rows = conn.execute("SELECT * FROM documents ORDER BY upload_date DESC, id DESC").fetchall()
        return [doc_to_dict(r) for r in rows]


@app.get("/api/documents/{doc_id}")
def get_document(doc_id: int):
    with database.get_conn() as conn:
        doc = get_document_or_404(conn, doc_id)
        messages = conn.execute(
            "SELECT * FROM messages WHERE document_id = ? ORDER BY id", (doc_id,)
        ).fetchall()
        return {**doc_to_dict(doc), "messages": [message_to_dict(m) for m in messages]}


@app.delete("/api/documents/{doc_id}", status_code=204)
def delete_document(doc_id: int):
    with database.get_conn() as conn:
        get_document_or_404(conn, doc_id)
        conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    return Response(status_code=204)


@app.post("/api/ask")
def ask(req: AskRequest):
    question = req.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="Question cannot be empty.")

    with database.get_conn() as conn:
        get_document_or_404(conn, req.doc_id)
        rows = services.load_chunks(conn, req.doc_id)

    sources = services.retrieve_top_chunks(rows, question, k=3)
    answer, mode = services.answer_question(question, sources)

    with database.get_conn() as conn:
        get_document_or_404(conn, req.doc_id)
        created = now_iso()
        user_id = conn.execute(
            "INSERT INTO messages (document_id, role, content, sources, created_at) VALUES (?, 'user', ?, NULL, ?)",
            (req.doc_id, question, created),
        ).lastrowid
        assistant_id = conn.execute(
            "INSERT INTO messages (document_id, role, content, sources, created_at) VALUES (?, 'assistant', ?, ?, ?)",
            (req.doc_id, answer, json.dumps(sources), created),
        ).lastrowid
        user_row = conn.execute("SELECT * FROM messages WHERE id = ?", (user_id,)).fetchone()
        assistant_row = conn.execute("SELECT * FROM messages WHERE id = ?", (assistant_id,)).fetchone()
        return {
            "answer": answer,
            "sources": sources,
            "mode": mode,
            "user_message": message_to_dict(user_row),
            "assistant_message": message_to_dict(assistant_row),
        }


@app.post("/api/summarize/{doc_id}")
def summarize(doc_id: int):
    with database.get_conn() as conn:
        get_document_or_404(conn, doc_id)
        rows = services.load_chunks(conn, doc_id)

    bullets = services.key_takeaways(rows, n=5)

    with database.get_conn() as conn:
        get_document_or_404(conn, doc_id)
        conn.execute("UPDATE documents SET summary = ? WHERE id = ?", (json.dumps(bullets), doc_id))
    return {"doc_id": doc_id, "bullets": bullets}


@app.post("/api/brief/{doc_id}")
def generate_brief(doc_id: int):
    with database.get_conn() as conn:
        get_document_or_404(conn, doc_id)
        rows = services.load_chunks(conn, doc_id)

    sections = services.generate_full_brief(rows)

    formatted_lines = []
    sources = []
    for sec in sections:
        formatted_lines.append(f"### {sec['title']}")
        for pt in sec["points"]:
            cite = f" (p. {pt['page_number']})" if pt["page_number"] else ""
            formatted_lines.append(f"• {pt['text']}{cite}")
            if pt["page_number"]:
                sources.append({
                    "page_number": pt["page_number"],
                    "chunk_index": len(sources),
                    "similarity_score": 0.95,
                    "snippet": pt["text"],
                })
        formatted_lines.append("")

    full_report = "\n".join(formatted_lines).strip()
    question_label = "Generate Complete 6-Part Document Brief (Summary, Advantages, Limitations, Usefulness, Outcomes & Improvements)"

    with database.get_conn() as conn:
        get_document_or_404(conn, doc_id)
        created = now_iso()
        user_id = conn.execute(
            "INSERT INTO messages (document_id, role, content, sources, created_at) VALUES (?, 'user', ?, NULL, ?)",
            (doc_id, question_label, created),
        ).lastrowid
        assistant_id = conn.execute(
            "INSERT INTO messages (document_id, role, content, sources, created_at) VALUES (?, 'assistant', ?, ?, ?)",
            (doc_id, full_report, json.dumps(sources[:6]), created),
        ).lastrowid
        user_row = conn.execute("SELECT * FROM messages WHERE id = ?", (user_id,)).fetchone()
        assistant_row = conn.execute("SELECT * FROM messages WHERE id = ?", (assistant_id,)).fetchone()
        return {
            "user_message": message_to_dict(user_row),
            "assistant_message": message_to_dict(assistant_row),
        }