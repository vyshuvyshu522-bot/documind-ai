import io
import os
import re
import threading
from typing import Dict, List, Optional, Tuple

import httpx
import numpy as np
from pypdf import PdfReader

CHUNK_SIZE = 450
CHUNK_OVERLAP = 80
MODEL_NAME = "all-MiniLM-L6-v2"
MIN_RELEVANCE = 0.15

SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")
TOC_PATTERN = re.compile(r"\.{4,}|…{2,}")

_model = None
_model_lock = threading.Lock()


class ExtractionError(ValueError):
    pass


def is_noise_text(text: str) -> bool:
    """Detect Table of Contents dot-leaders, spaced index listings, or non-prose boilerplate."""
    if TOC_PATTERN.search(text):
        return True
    lower = text.lower()
    if any(k in lower for k in ("table of contents", "list of figures", "list of tables", "appendix a: abbreviation")):
        return True
    if len(re.findall(r"\bfigure\s+\d+\.\d+", lower)) >= 2:
        return True
    if len(re.findall(r"\b\d+\.\d+(?:\.\d+)?\b", text)) >= 4:
        return True
    dots = text.count(".")
    if len(text) > 0 and (dots / len(text)) > 0.12:
        return True
    words = text.split()
    if len(words) >= 6:
        caps_ratio = sum(1 for w in words if w.isupper() and len(w) > 1) / len(words)
        if caps_ratio > 0.65:
            return True
    return False


# --------------------------------------------------------------------------- #
# Embeddings
# --------------------------------------------------------------------------- #
def get_model():
    global _model
    if _model is None:
        with _model_lock:
            if _model is None:
                from sentence_transformers import SentenceTransformer

                _model = SentenceTransformer(MODEL_NAME)
    return _model


def embed(texts: List[str]) -> np.ndarray:
    vectors = get_model().encode(
        texts,
        batch_size=32,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return vectors.astype(np.float32)


def cosine_scores(matrix: np.ndarray, vector: np.ndarray) -> np.ndarray:
    denom = np.linalg.norm(matrix, axis=1) * np.linalg.norm(vector)
    return (matrix @ vector) / np.maximum(denom, 1e-12)


# --------------------------------------------------------------------------- #
# Extraction & chunking
# --------------------------------------------------------------------------- #
def extract_pages(filename: str, data: bytes) -> List[Tuple[int, str]]:
    """Return [(page_number, text), ...]. Page numbers start at 1."""
    ext = os.path.splitext(filename)[1].lower()

    if ext == ".pdf":
        try:
            reader = PdfReader(io.BytesIO(data))
            if reader.is_encrypted and reader.decrypt("") == 0:
                raise ExtractionError("This PDF is password-protected. Remove the password and upload it again.")
            return [(i + 1, page.extract_text() or "") for i, page in enumerate(reader.pages)]
        except ExtractionError:
            raise
        except Exception:
            raise ExtractionError("Could not read this PDF. The file may be corrupted.")

    if ext == ".txt":
        text = data.decode("utf-8", errors="replace").lstrip("\ufeff")
        parts = text.split("\f")
        while len(parts) > 1 and not parts[-1].strip():
            parts.pop()
        return [(i + 1, part) for i, part in enumerate(parts)]

    raise ExtractionError("Only .pdf and .txt files are supported.")


def chunk_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> List[str]:
    """Split into ~size-character chunks with `overlap` characters shared between neighbours."""
    text = " ".join(text.split())
    if not text or is_noise_text(text):
        return []

    chunks: List[str] = []
    n = len(text)
    start = 0
    while start < n:
        end = min(start + size, n)
        if end < n:
            cut = text.rfind(" ", start + size // 2, end)
            if cut != -1:
                end = cut
        piece = text[start:end].strip()
        if piece and not is_noise_text(piece):
            chunks.append(piece)
        if end >= n:
            break

        next_start = end - overlap
        snap = text.find(" ", next_start, end)
        if snap != -1:
            next_start = snap + 1
        start = next_start if next_start > start else end
    return chunks


def build_chunks(pages: List[Tuple[int, str]]) -> List[Dict]:
    result: List[Dict] = []
    index = 0
    for page_number, text in pages:
        for piece in chunk_text(text):
            result.append({"page_number": page_number, "chunk_index": index, "text": piece})
            index += 1
    return result


# --------------------------------------------------------------------------- #
# Retrieval
# --------------------------------------------------------------------------- #
def load_chunks(conn, doc_id: int):
    return conn.execute(
        "SELECT id, page_number, chunk_index, text, embedding FROM chunks "
        "WHERE document_id = ? ORDER BY chunk_index",
        (doc_id,),
    ).fetchall()


def stack_embeddings(rows) -> np.ndarray:
    return np.vstack([np.frombuffer(r["embedding"], dtype=np.float32) for r in rows])


def retrieve_top_chunks(rows, question: str, k: int = 4) -> List[Dict]:
    if not rows:
        return []
    valid_rows = [r for r in rows if not is_noise_text(r["text"])] or rows
    matrix = stack_embeddings(valid_rows)
    query = embed([question])[0]
    scores = cosine_scores(matrix, query)
    top = np.argsort(-scores)[:k]
    return [
        {
            "page_number": valid_rows[i]["page_number"],
            "chunk_index": valid_rows[i]["chunk_index"],
            "similarity_score": round(float(scores[i]), 4),
            "snippet": valid_rows[i]["text"],
        }
        for i in top
    ]


# --------------------------------------------------------------------------- #
# Answer synthesis
# --------------------------------------------------------------------------- #
NOT_FOUND = (
    "I couldn't find anything in this document that clearly answers that. "
    "Try rephrasing, or use terms that appear in the document."
)


def extractive_answer(question: str, sources: List[Dict]) -> str:
    candidates: List[Tuple[str, int, int]] = []
    for rank, src in enumerate(sources):
        for sentence in SENTENCE_SPLIT.split(src["snippet"]):
            sentence = sentence.strip()
            if len(sentence) >= 35 and not is_noise_text(sentence):
                candidates.append((sentence, src["page_number"], rank))

    if not candidates:
        top = sources[0]
        return f'{top["snippet"]} (p. {top["page_number"]})'

    vectors = embed([question] + [c[0] for c in candidates])
    scores = vectors[1:] @ vectors[0]

    chosen: List[int] = []
    seen: List[str] = []
    for i in np.argsort(-scores):
        key = re.sub(r"\W+", " ", candidates[i][0].lower()).strip()
        if any(key in other or other in key for other in seen):
            continue
        seen.append(key)
        chosen.append(int(i))
        if len(chosen) == 3:
            break

    chosen.sort(key=lambda i: (candidates[i][2], i))
    return " ".join(f"{candidates[i][0]} (p. {candidates[i][1]})" for i in chosen)


def llm_answer(question: str, sources: List[Dict]) -> Optional[str]:
    """Optional grounded answer from an LLM. Returns None on any problem so callers can fall back."""
    anthropic_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not anthropic_key and not openai_key:
        return None

    context = "\n\n".join(f"[Page {s['page_number']}] {s['snippet']}" for s in sources)
    system = (
        "You answer questions using only the document excerpts provided. "
        "Be direct and concise. Cite pages like (p. 3). "
        "If the excerpts do not contain the answer, say so plainly."
    )
    user = f"Excerpts:\n{context}\n\nQuestion: {question}"
    model = os.getenv("LLM_MODEL", "").strip()

    try:
        with httpx.Client(timeout=30) as client:
            if anthropic_key:
                resp = client.post(
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": anthropic_key,
                        "anthropic-version": "2023-06-01",
                        "content-type": "application/json",
                    },
                    json={
                        "model": model or "claude-haiku-5-5",
                        "max_tokens": 600,
                        "system": system,
                        "messages": [{"role": "user", "content": user}],
                    },
                )
                resp.raise_for_status()
                blocks = resp.json().get("content", [])
                text = "".join(b.get("text", "") for b in blocks if b.get("type") == "text")
            else:
                resp = client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {openai_key}"},
                    json={
                        "model": model or "gpt-4o-mini",
                        "max_tokens": 600,
                        "messages": [
                            {"role": "system", "content": system},
                            {"role": "user", "content": user},
                        ],
                    },
                )
                resp.raise_for_status()
                text = resp.json()["choices"][0]["message"]["content"]
        return text.strip() or None
    except Exception:
        return None


def answer_question(question: str, sources: List[Dict]) -> Tuple[str, str]:
    """Returns (answer, mode) where mode is 'llm' or 'extractive'."""
    if not sources or sources[0]["similarity_score"] < MIN_RELEVANCE:
        return NOT_FOUND, "extractive"
    generated = llm_answer(question, sources)
    if generated:
        return generated, "llm"
    return extractive_answer(question, sources), "extractive"


# --------------------------------------------------------------------------- #
# Key takeaways (centroid similarity)
# --------------------------------------------------------------------------- #
def tidy_bullet(text: str, limit: int = 280) -> str:
    if is_noise_text(text):
        return ""
    parts = [p.strip() for p in SENTENCE_SPLIT.split(text) if p.strip() and not is_noise_text(p)]
    if len(parts) > 1 and parts[0][0].islower():
        parts = parts[1:]
    if len(parts) > 1 and parts[-1][-1] not in ".!?\"')":
        parts = parts[:-1]

    out = ""
    for part in parts:
        candidate = f"{out} {part}".strip()
        if out and len(candidate) > limit:
            break
        out = candidate
    if len(out) > limit:
        out = out[:limit].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return out


def key_takeaways(rows, n: int = 5) -> List[Dict]:
    if not rows:
        return []
    valid_rows = [r for r in rows if not is_noise_text(r["text"])] or rows
    matrix = stack_embeddings(valid_rows)
    centroid = matrix.mean(axis=0)
    centrality = cosine_scores(matrix, centroid)

    selected: List[int] = []
    for i in np.argsort(-centrality):
        if len(selected) >= n:
            break
        if len(tidy_bullet(valid_rows[i]["text"])) < 40:
            continue
        if selected and cosine_scores(matrix[selected], matrix[i]).max() > 0.85:
            continue
        selected.append(int(i))

    selected.sort(key=lambda i: valid_rows[i]["chunk_index"])
    return [
        {
            "text": tidy_bullet(valid_rows[i]["text"]),
            "page_number": valid_rows[i]["page_number"],
            "similarity_score": round(float(centrality[i]), 4),
        }
        for i in selected
    ]


# --------------------------------------------------------------------------- #
# Structured 6-Dimension Document Brief (One-Click Full Analysis)
# --------------------------------------------------------------------------- #
REPORT_ASPECTS = [
    ("summary", "Executive Summary", "main objective overview introduction purpose scope"),
    ("advantages", "Advantages & Strengths", "advantages benefits strengths features merits efficiency"),
    ("limitations", "Limitations & Challenges", "limitations disadvantages drawbacks challenges constraints problems issues"),
    ("usefulness", "Usefulness & Why Use This", "applications usefulness importance why use significance target users"),
    ("outcomes", "Key Outcomes & Results", "results outcomes conclusion findings performance metrics achieved"),
    ("improvements", "How to Improve & Future Scope", "future scope enhancements improvements recommendations next steps"),
]


def generate_full_brief(rows) -> List[Dict]:
    """Generate a structured 6-section analytical brief across the entire document."""
    if not rows:
        return []

    valid_rows = [r for r in rows if not is_noise_text(r["text"])] or rows
    matrix = stack_embeddings(valid_rows)
    sections = []

    for key, title, query_terms in REPORT_ASPECTS:
        if key == "summary":
            items = key_takeaways(valid_rows, n=3)
            sections.append({
                "key": key,
                "title": title,
                "points": [{"text": b["text"], "page_number": b["page_number"]} for b in items],
            })
            continue

        q_vec = embed([query_terms])[0]
        scores = cosine_scores(matrix, q_vec)
        top_idx = np.argsort(-scores)[:5]

        points = []
        seen = []
        for idx in top_idx:
            if scores[idx] < 0.14:
                continue
            bullet = tidy_bullet(valid_rows[idx]["text"], limit=260)
            if len(bullet) < 35:
                continue
            norm = re.sub(r"\W+", " ", bullet.lower()).strip()
            if any(norm in s or s in norm for s in seen):
                continue
            seen.append(norm)
            points.append({
                "text": bullet,
                "page_number": valid_rows[idx]["page_number"],
            })
            if len(points) == 2:
                break

        if not points:
            points.append({
                "text": "No explicit section detailing this aspect was detected in the uploaded text.",
                "page_number": None,
            })

        sections.append({
            "key": key,
            "title": title,
            "points": points,
        })

    return sections


# --------------------------------------------------------------------------- #
# Cross-Document Side-by-Side Comparison
# --------------------------------------------------------------------------- #
def compare_documents(doc_a_name: str, rows_a, doc_b_name: str, rows_b) -> str:
    """Compare two uploaded documents across all 6 analytical dimensions."""
    brief_a = {s["key"]: s for s in generate_full_brief(rows_a)}
    brief_b = {s["key"]: s for s in generate_full_brief(rows_b)}

    lines = [f"## Side-by-Side Comparison: {doc_a_name} vs {doc_b_name}", ""]
    for key, title, _ in REPORT_ASPECTS:
        lines.append(f"### {title}")
        pts_a = brief_a.get(key, {}).get("points", [])
        pts_b = brief_b.get(key, {}).get("points", [])

        text_a = " ".join(
            f"{p['text']} (p. {p['page_number']})" if p["page_number"] else p["text"]
            for p in pts_a[:1]
        )
        text_b = " ".join(
            f"{p['text']} (p. {p['page_number']})" if p["page_number"] else p["text"]
            for p in pts_b[:1]
        )
        lines.append(f"• {doc_a_name}: {text_a}")
        lines.append(f"• {doc_b_name}: {text_b}")
        lines.append("")

    return "\n".join(lines).strip()