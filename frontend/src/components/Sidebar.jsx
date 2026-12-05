import { useRef, useState } from "react";
import { FileSearch, FileText, Loader2, Trash2, UploadCloud, X } from "lucide-react";

export default function Sidebar({
  documents,
  activeId,
  uploading,
  open,
  onClose,
  onUpload,
  onSelect,
  onDelete,
}) {
  const inputRef = useRef(null);
  const [dragging, setDragging] = useState(false);

  const handleFiles = (files) => {
    const file = files && files[0];
    if (file) onUpload(file);
  };

  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-ink/40 md:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}
      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-80 max-w-[85vw] flex-col border-r border-line bg-white transition-transform md:static md:max-w-none md:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center gap-2.5 border-b border-line px-5 py-4">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-brand text-white">
            <FileSearch size={19} />
          </span>
          <span className="flex-1 text-lg font-bold tracking-tight">DocuMind AI</span>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close documents panel"
            className="rounded-md p-1.5 text-muted hover:bg-canvas md:hidden"
          >
            <X size={18} />
          </button>
        </div>

        <div className="p-4">
          <div
            role="button"
            tabIndex={0}
            aria-label="Upload a PDF or TXT file"
            aria-busy={uploading}
            onClick={() => !uploading && inputRef.current?.click()}
            onKeyDown={(e) => {
              if ((e.key === "Enter" || e.key === " ") && !uploading) {
                e.preventDefault();
                inputRef.current?.click();
              }
            }}
            onDragOver={(e) => {
              e.preventDefault();
              setDragging(true);
            }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              if (!uploading) handleFiles(e.dataTransfer.files);
            }}
            className={`flex cursor-pointer flex-col items-center gap-1.5 rounded-xl border-2 border-dashed px-4 py-6 text-center transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand ${
              dragging ? "border-brand bg-brand-soft" : "border-line hover:border-brand/60"
            } ${uploading ? "cursor-wait opacity-80" : ""}`}
          >
            {uploading ? (
              <Loader2 size={24} className="animate-spin text-brand" />
            ) : (
              <UploadCloud size={24} className="text-brand" />
            )}
            <p className="text-sm font-medium">
              {uploading ? "Reading and indexing…" : "Drop a file or click to upload"}
            </p>
            <p className="text-xs text-muted">PDF or TXT, up to 20 MB</p>
            <input
              ref={inputRef}
              type="file"
              accept=".pdf,.txt"
              className="hidden"
              onChange={(e) => {
                handleFiles(e.target.files);
                e.target.value = "";
              }}
            />
          </div>
        </div>

        <nav className="min-h-0 flex-1 overflow-y-auto px-2 pb-4" aria-label="Uploaded documents">
          {documents.length === 0 ? (
            <p className="px-3 py-2 text-sm text-muted">
              No documents yet. Upload a PDF or TXT file to start asking questions.
            </p>
          ) : (
            <ul className="space-y-0.5">
              {documents.map((doc) => {
                const active = doc.id === activeId;
                return (
                  <li
                    key={doc.id}
                    className={`group flex items-center rounded-lg border-l-[3px] ${
                      active ? "border-brand bg-brand-soft" : "border-transparent hover:bg-canvas"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => onSelect(doc.id)}
                      aria-current={active ? "true" : undefined}
                      className="flex min-w-0 flex-1 items-center gap-2.5 rounded-lg px-3 py-2.5 text-left focus-visible:outline-2 focus-visible:outline-brand"
                    >
                      <FileText size={17} className={active ? "text-brand" : "text-muted"} />
                      <span className="min-w-0 flex-1">
                        <span className="block truncate text-sm font-medium" title={doc.filename}>
                          {doc.filename}
                        </span>
                        <span className="text-xs text-muted">
                          {new Date(doc.upload_date).toLocaleDateString()}
                        </span>
                      </span>
                      <span className="shrink-0 rounded-full bg-white px-2 py-0.5 text-xs font-medium text-muted ring-1 ring-line">
                        {doc.page_count} {doc.page_count === 1 ? "page" : "pages"}
                      </span>
                    </button>
                    <button
                      type="button"
                      onClick={() => onDelete(doc)}
                      aria-label={`Delete ${doc.filename}`}
                      className="mr-1.5 rounded-md p-1.5 text-muted hover:bg-white hover:text-danger focus-visible:outline-2 focus-visible:outline-brand"
                    >
                      <Trash2 size={16} />
                    </button>
                  </li>
                );
              })}
            </ul>
          )}
        </nav>
      </aside>
    </>
  );
}
