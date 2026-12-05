import { ChevronDown, Sparkles } from "lucide-react";

export default function SummaryCard({ bullets, open, onToggle }) {
  return (
    <section className="mx-4 mt-4 rounded-xl border border-line bg-white sm:mx-6">
      <button
        type="button"
        onClick={onToggle}
        aria-expanded={open}
        className="flex w-full items-center gap-2 rounded-xl px-4 py-3 text-left focus-visible:outline-2 focus-visible:outline-brand"
      >
        <Sparkles size={16} className="text-brand" />
        <span className="flex-1 text-sm font-semibold">Executive summary</span>
        <ChevronDown
          size={18}
          className={`text-muted transition-transform ${open ? "rotate-180" : ""}`}
        />
      </button>
      {open && (
        <div className="max-h-[38vh] overflow-y-auto border-t border-line px-4 py-3">
          {bullets.length === 0 ? (
            <p className="text-sm text-muted">No key points could be extracted from this document.</p>
          ) : (
            <ul className="space-y-3">
              {bullets.map((b, i) => (
                <li key={i} className="flex gap-3">
                  <span className="mt-2 h-2 w-2 shrink-0 rounded-sm bg-marker ring-1 ring-ink/20" />
                  <p className="font-serif text-[15px] leading-relaxed">
                    {b.text}{" "}
                    <span className="whitespace-nowrap font-sans text-xs text-muted">p. {b.page_number}</span>
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </section>
  );
}
