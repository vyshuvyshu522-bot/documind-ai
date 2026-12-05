import { useCallback, useEffect, useRef, useState } from "react";
import { FileSearch, FileText, Loader2, Menu, Sparkles, X } from "lucide-react";
import * as api from "./api";
import Sidebar from "./components/Sidebar";
import SummaryCard from "./components/SummaryCard";
import ChatPanel from "./components/ChatPanel";

export default function App() {
  const [documents, setDocuments] = useState([]);
  const [activeId, setActiveId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [bullets, setBullets] = useState(null);
  const [summaryOpen, setSummaryOpen] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [summarizing, setSummarizing] = useState(false);
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState("");
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const activeIdRef = useRef(null);

  const clearActive = useCallback(() => {
    activeIdRef.current = null;
    setActiveId(null);
    setMessages([]);
    setBullets(null);
  }, []);

  const selectDocument = useCallback(async (id) => {
    activeIdRef.current = id;
    setActiveId(id);
    setMessages([]);
    setBullets(null);
    setError("");
    setSidebarOpen(false);
    try {
      const doc = await api.getDocument(id);
      if (activeIdRef.current !== id) return;
      setMessages(doc.messages);
      setBullets(doc.summary);
      setSummaryOpen(true);
    } catch (e) {
      if (activeIdRef.current === id) setError(e.message);
    }
  }, []);

  useEffect(() => {
    (async () => {
      try {
        const docs = await api.listDocuments();
        setDocuments(docs);
        if (docs.length > 0) await selectDocument(docs[0].id);
      } catch (e) {
        setError(e.message);
      }
    })();
  }, [selectDocument]);

  const handleUpload = async (file) => {
    if (!/\.(pdf|txt)$/i.test(file.name)) {
      setError("Only .pdf and .txt files are supported.");
      return;
    }
    setError("");
    setUploading(true);
    try {
      const doc = await api.uploadDocument(file);
      setDocuments((prev) => [doc, ...prev]);
      await selectDocument(doc.id);
    } catch (e) {
      setError(e.message);
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (doc) => {
    if (!window.confirm(`Delete "${doc.filename}" and its chat history?`)) return;
    try {
      await api.deleteDocument(doc.id);
      const remaining = documents.filter((d) => d.id !== doc.id);
      setDocuments(remaining);
      if (doc.id === activeIdRef.current) {
        if (remaining.length > 0) await selectDocument(remaining[0].id);
        else clearActive();
      }
    } catch (e) {
      setError(e.message);
    }
  };

  const handleAsk = async (question) => {
    const docId = activeIdRef.current;
    if (docId == null) return;
    const tempId = `pending-${Date.now()}`;
    setError("");
    setMessages((prev) => [...prev, { id: tempId, role: "user", content: question, sources: [] }]);
    setAsking(true);
    try {
      const res = await api.askQuestion(docId, question);
      if (activeIdRef.current !== docId) return;
      setMessages((prev) => [
        ...prev.filter((m) => m.id !== tempId),
        res.user_message,
        res.assistant_message,
      ]);
    } catch (e) {
      if (activeIdRef.current === docId) {
        setMessages((prev) => prev.filter((m) => m.id !== tempId));
        setError(e.message);
      }
    } finally {
      setAsking(false);
    }
  };

  const handleSummarize = async () => {
    const docId = activeIdRef.current;
    if (docId == null) return;
    setError("");
    setSummarizing(true);
    try {
      const res = await api.summarizeDocument(docId);
      if (activeIdRef.current !== docId) return;
      setBullets(res.bullets);
      setSummaryOpen(true);
    } catch (e) {
      if (activeIdRef.current === docId) setError(e.message);
    } finally {
      setSummarizing(false);
    }
  };

  const handleBrief = async () => {
    const docId = activeIdRef.current;
    if (docId == null) return;
    setError("");
    setAsking(true);
    try {
      const res = await api.generateBrief(docId);
      if (activeIdRef.current !== docId) return;
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
    } catch (e) {
      if (activeIdRef.current === docId) setError(e.message);
    } finally {
      setAsking(false);
    }
  };

  const activeDoc = documents.find((d) => d.id === activeId) || null;

  return (
    <div className="flex h-dvh overflow-hidden bg-canvas font-sans text-ink">
      <Sidebar
        documents={documents}
        activeId={activeId}
        uploading={uploading}
        open={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        onUpload={handleUpload}
        onSelect={selectDocument}
        onDelete={handleDelete}
      />

      <main className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden">
        {activeDoc ? (
          <>
            <header className="flex flex-wrap items-center gap-2 border-b border-line bg-white px-4 py-3 sm:px-6">
              <button
                type="button"
                onClick={() => setSidebarOpen(true)}
                aria-label="Open documents panel"
                className="rounded-md p-1.5 text-muted hover:bg-canvas md:hidden"
              >
                <Menu size={20} />
              </button>
              <div className="min-w-0 flex-1">
                <h1 className="truncate text-base font-semibold" title={activeDoc.filename}>
                  {activeDoc.filename}
                </h1>
                <p className="text-xs text-muted">
                  {activeDoc.page_count} {activeDoc.page_count === 1 ? "page" : "pages"}
                </p>
              </div>
              <button
                type="button"
                onClick={handleBrief}
                disabled={asking}
                className="inline-flex items-center gap-2 rounded-lg border border-brand bg-white px-3.5 py-2 text-sm font-medium text-brand hover:bg-brand-soft disabled:opacity-60"
              >
                <FileText size={16} />
                <span>Full Analysis Brief</span>
              </button>
              <button
                type="button"
                onClick={handleSummarize}
                disabled={summarizing}
                className="inline-flex items-center gap-2 rounded-lg bg-brand px-3.5 py-2 text-sm font-medium text-white hover:bg-brand/90 disabled:opacity-60 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
              >
                {summarizing ? <Loader2 size={16} className="animate-spin" /> : <Sparkles size={16} />}
                <span className="hidden sm:inline">Generate Key Takeaways</span>
                <span className="sm:hidden">Takeaways</span>
              </button>
            </header>

            {error && (
              <div
                role="alert"
                className="mx-4 mt-4 flex items-start gap-3 rounded-lg border border-danger/30 bg-danger/5 px-4 py-3 text-sm text-danger sm:mx-6"
              >
                <p className="flex-1">{error}</p>
                <button type="button" onClick={() => setError("")} aria-label="Dismiss error">
                  <X size={16} />
                </button>
              </div>
            )}

            {bullets && (
              <SummaryCard
                bullets={bullets}
                open={summaryOpen}
                onToggle={() => setSummaryOpen((v) => !v)}
              />
            )}

            <ChatPanel key={activeDoc.id} messages={messages} asking={asking} onAsk={handleAsk} />
          </>
        ) : (
          <>
            <header className="flex items-center gap-3 border-b border-line bg-white px-4 py-3 md:hidden">
              <button
                type="button"
                onClick={() => setSidebarOpen(true)}
                aria-label="Open documents panel"
                className="rounded-md p-1.5 text-muted hover:bg-canvas"
              >
                <Menu size={20} />
              </button>
              <span className="font-bold">DocuMind AI</span>
            </header>
            <div className="flex flex-1 flex-col items-center justify-center gap-3 px-6 text-center">
              <span className="flex h-14 w-14 items-center justify-center rounded-2xl bg-brand-soft text-brand">
                <FileSearch size={28} />
              </span>
              <h1 className="text-xl font-semibold">Upload a document to begin</h1>
              <p className="max-w-sm text-sm text-muted">
                Add a PDF or TXT file, then ask questions in plain language. Each answer links back
                to the pages it came from.
              </p>
              {error && (
                <p role="alert" className="max-w-sm text-sm text-danger">
                  {error}
                </p>
              )}
            </div>
          </>
        )}
      </main>
    </div>
  );
}