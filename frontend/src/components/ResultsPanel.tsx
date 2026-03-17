import type { RecommendationItem } from "../types";


type ResultsPanelProps = {
  results: RecommendationItem[];
  selectedSchemeIds: string[];
  onToggleCompare: (schemeId: string) => void;
};


export function ResultsPanel({ results, selectedSchemeIds, onToggleCompare }: ResultsPanelProps) {
  return (
    <section className="rounded-[2rem] border border-ink/10 bg-white/80 p-6 shadow-soft backdrop-blur md:p-8">
      <div className="flex items-end justify-between gap-4">
        <div>
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-moss">Recommendations</p>
          <h2 className="mt-2 font-display text-3xl font-semibold text-ink">Grounded scheme matches</h2>
        </div>
        <p className="text-sm text-ink/60">Select 2 to 4 schemes for comparison.</p>
      </div>

      <div className="mt-6 grid gap-4 xl:grid-cols-2">
        {results.map((result) => {
          const selected = selectedSchemeIds.includes(result.scheme_id);
          return (
            <article key={result.scheme_id} className="rounded-3xl border border-ink/10 bg-mist p-5">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-[0.18em] text-clay">{result.category}</p>
                  <h3 className="mt-2 font-display text-2xl font-semibold text-ink">{result.scheme_name}</h3>
                </div>
                <div className="rounded-full border border-ink/10 bg-white px-3 py-1 text-sm font-semibold text-moss">
                  Match {(result.score * 100).toFixed(0)}%
                </div>
              </div>

              <p className="mt-4 text-sm leading-6 text-ink/75">{result.simplified_explanation}</p>

              <div className="mt-4 grid gap-4 md:grid-cols-2">
                <div>
                  <h4 className="text-sm font-semibold text-ink">Why it matched</h4>
                  <ul className="mt-2 space-y-2 text-sm text-ink/70">
                    {result.match_reasons.map((reason) => (
                      <li key={reason} className="rounded-2xl bg-white px-3 py-2">{reason}</li>
                    ))}
                  </ul>
                </div>

                <div>
                  <h4 className="text-sm font-semibold text-ink">Top benefits</h4>
                  <ul className="mt-2 space-y-2 text-sm text-ink/70">
                    {result.benefits.map((benefit) => (
                      <li key={benefit} className="rounded-2xl bg-white px-3 py-2">{benefit}</li>
                    ))}
                  </ul>
                </div>
              </div>

              <div className="mt-5 flex flex-wrap items-center gap-3">
                <a
                  href={result.official_portal}
                  target="_blank"
                  rel="noreferrer"
                  className="rounded-full border border-ink/15 px-4 py-2 text-sm font-semibold text-ink transition hover:border-moss hover:text-moss"
                >
                  Official portal
                </a>
                <button
                  type="button"
                  onClick={() => onToggleCompare(result.scheme_id)}
                  className={`rounded-full px-4 py-2 text-sm font-semibold transition ${selected ? "bg-moss text-white" : "bg-ink text-mist"}`}
                >
                  {selected ? "Added to compare" : "Compare scheme"}
                </button>
              </div>
            </article>
          );
        })}
      </div>
    </section>
  );
}