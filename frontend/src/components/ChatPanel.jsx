import { useEffect, useRef, useState } from "react";
import { Loader2, SendHorizonal } from "lucide-react";
import SourceCard from "./SourceCard";

const STARTERS = [
  "What is this document about?",
  "What are the main conclusions?",
  "Which people or organizations are mentioned?",
  "Are any dates or deadlines mentioned?",
];

export default function ChatPanel({ messages, asking, onAsk }) {
  const [draft, setDraft] = useState("");
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, asking]);

  const submit = (text) => {
    const question = text.trim();
    if (!question || asking) return;
    setDraft("");
    onAsk(question);
  };

  return (
    <div className="flex min-h-0 flex-1 flex-col">
      <div className="min-h-0 flex-1 overflow-y-auto px-4 py-5 sm:px-6">
        <div className="mx-auto flex max-w-3xl flex-col gap-5">
          {messages.length === 0 && !asking && (
            <div className="rounded-xl border border-dashed border-line bg-white/60 p-5">
              <p className="text-sm font-medium">Ask anything about this document</p>
              <p className="mt-1 text-sm text-muted">
                Answers come with the exact passages they were drawn from.
              </p>
              <div className="mt-4 flex flex-wrap gap-2">
                {STARTERS.map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => submit(q)}
                    className="rounded-full border border-line bg-white px-3.5 py-1.5 text-sm hover:border-brand hover:text-brand focus-visible:outline-2 focus-visible:outline-brand"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          )}

          {messages.map((m, i) => {
            if (m.role === "user") {
              return (
                <div key={m.id} className="flex justify-end">
                  <p className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-brand px-4 py-2.5 text-sm text-white">
                    {m.content}
                  </p>
                </div>
              );
            }
            const question = messages[i - 1]?.role === "user" ? messages[i - 1].content : "";
            return (
              <div key={m.id} className="flex max-w-[92%] flex-col gap-3">
                <p className="whitespace-pre-wrap rounded-2xl rounded-bl-md border border-line bg-white px-4 py-3 font-serif text-base leading-relaxed">
                  {m.content}
                </p>
                {m.sources.length > 0 && (
                  <div className="flex flex-col gap-2">
                    <p className="text-xs font-medium text-muted">Sources</p>
                    {m.sources.map((s) => (
                      <SourceCard key={s.chunk_index} source={s} question={question} />
                    ))}
                  </div>
                )}
              </div>
            );
          })}

          {asking && (
            <div className="flex items-center gap-2 text-sm text-muted" role="status">
              <Loader2 size={16} className="animate-spin" />
              Searching the document…
            </div>
          )}
          <div ref={endRef} />
        </div>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          submit(draft);
        }}
        className="border-t border-line bg-white px-4 py-3 sm:px-6"
      >
        <div className="mx-auto flex max-w-3xl items-end gap-2">
          <textarea
            rows={1}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                submit(draft);
              }
            }}
            placeholder="Ask a question about this document"
            aria-label="Your question"
            className="field-sizing-content max-h-40 min-h-11 flex-1 resize-none rounded-xl border border-line bg-white px-3.5 py-2.5 text-sm outline-none focus:border-brand focus:ring-2 focus:ring-brand/20"
          />
          <button
            type="submit"
            disabled={asking || !draft.trim()}
            aria-label="Send question"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-brand text-white hover:bg-brand/90 disabled:opacity-40 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-brand"
          >
            <SendHorizonal size={18} />
          </button>
        </div>
      </form>
    </div>
  );
}
