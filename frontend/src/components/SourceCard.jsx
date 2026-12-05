import { useState } from "react";
import { ChevronDown } from "lucide-react";

const STOP_WORDS = new Set([
  "what", "when", "where", "which", "who", "whom", "whose", "why", "how", "does", "did",
  "this", "that", "these", "those", "there", "their", "about", "with", "from", "into",
  "have", "has", "had", "are", "was", "were", "the", "and", "for", "can", "could", "would",
  "should", "will", "any", "tell", "give", "show", "main", "document",
]);

const escapeRegExp = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

function highlight(text, question) {
  const words = [...new Set(question.toLowerCase().match(/[a-z0-9]{4,}/g) || [])].filter(
    (w) => !STOP_WORDS.has(w)
  );
  if (words.length === 0) return text;
  const pattern = new RegExp(`(${words.map(escapeRegExp).join("|")})`, "gi");
  return text.split(pattern).map((part, i) =>
    i % 2 === 1 ? (
      <mark key={i} className="rounded-sm bg-marker px-0.5 text-ink">
        {part}
      </mark>
    ) : (
      part
    )
  );
}

export default function SourceCard({ source, question }) {
  const [expanded, setExpanded] = useState(false);
  const match = Math.max(0, Math.min(100, Math.round(source.similarity_score * 100)));

  return (
    <div className="overflow-hidden rounded-lg border border-line border-l-4 border-l-marker bg-canvas/60">
      <button
        type="button"
        onClick={() => setExpanded((v) => !v)}
        aria-expanded={expanded}
        className="flex w-full items-center gap-2 px-3 py-2 text-left focus-visible:outline-2 focus-visible:outline-brand"
      >
        <span className="flex-1 text-xs font-semibold">
          Page {source.page_number} • Match {match}%
        </span>
        <ChevronDown
          size={16}
          className={`text-muted transition-transform ${expanded ? "rotate-180" : ""}`}
        />
      </button>
      <blockquote
        className={`px-3 pb-3 font-serif text-sm leading-relaxed text-ink/90 ${
          expanded ? "" : "line-clamp-2"
        }`}
      >
        “{highlight(source.snippet, question)}”
      </blockquote>
    </div>
  );
}
