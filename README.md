# DocuMind AI

A full-stack document intelligence and cross-document comparison platform built with **FastAPI**, **SQLite**, **`sentence-transformers` (`all-MiniLM-L6-v2`)**, and **React**.

DocuMind AI ingests PDF and TXT documents, filters structural boilerplate, stores dense semantic embeddings locally in SQLite, and enables grounded Q&A, 6-dimension analytical briefs, and side-by-side document comparison with inline page citations.

---

## Key Features

- **PDF & TXT Ingestion:** Extracts page-indexed text, splits content into overlapping semantic chunks, and persists vector embeddings locally in SQLite.
- **Heuristic Noise Filtering (`is_noise_text`):** Automatically detects and excludes Table of Contents dot-leaders, figure/table listings, and boilerplate headings prior to embedding and retrieval.
- **Grounded Q&A & Key Takeaways:** Performs cosine-similarity semantic retrieval with inline page citations (`(p. X)`) and centroid-ranked executive takeaways.
- **6-Dimension Full Analysis Brief (`/api/brief/{doc_id}`):** Generates structured analytical insights across six dimensions:
  1. Executive Summary
  2. Advantages & Strengths
  3. Limitations & Challenges
  4. Usefulness & Why Use This
  5. Key Outcomes & Results
  6. How to Improve & Future Scope
- **Cross-Document Comparison (`/api/compare`):** Compares any two uploaded documents side by side across all six analytical dimensions.

---

## Tech Stack

- **Backend:** Python, FastAPI, Uvicorn, SQLite, NumPy, PyPDF, Sentence-Transformers (`all-MiniLM-L6-v2`)
- **Frontend:** React, Vite, Tailwind CSS, Lucide Icons

---

## Project Structure

```text
documind-ai/
├── backend/
│   ├── main.py            # FastAPI endpoints (/api/upload, /api/chat, /api/brief, /api/compare)
│   ├── services.py        # Text chunking, noise filtering, embeddings, brief & comparison logic
│   ├── database.py        # SQLite schema & persistence helpers
│   └── requirements.txt   # Python dependencies
├── frontend/
│   ├── src/               # React components (App.jsx, api.js, ChatPanel, Sidebar, etc.)
│   ├── index.html
│   └── package.json
└── .gitignore
```

---

## Local Setup & Running

### 1. Clone the Repository
```bash
git clone [https://github.com/vyshuvyshu522-bot/documind-ai.git](https://github.com/vyshuvyshu522-bot/documind-ai.git)
cd documind-ai
```

### 2. Start the Backend (FastAPI)
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --port 8000
```

### 3. Start the Frontend (React + Vite)
Open a second terminal:
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.
