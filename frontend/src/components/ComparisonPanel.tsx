import type { ComparisonScheme } from "../types";


type ComparisonPanelProps = {
  comparison: ComparisonScheme[];
  loading: boolean;
  onCompare: () => void;
  selectedCount: number;
};


export function ComparisonPanel({ comparison, loading, onCompare, selectedCount }: ComparisonPanelProps) {
  return (
    <section className="rounded-[2rem] border border-ink/10 bg-white/80 p-6 shadow-soft backdrop-blur md:p-8">
      <div className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-moss">Comparison tool</p>
          <h2 className="mt-2 font-display text-3xl font-semibold text-ink">Side-by-side scheme evaluation</h2>
        </div>
        <button
          type="button"
          onClick={onCompare}
          disabled={loading || selectedCount < 2}
          className="rounded-full bg-clay px-6 py-3 font-semibold text-white transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {loading ? "Comparing..." : `Compare ${selectedCount} selected scheme${selectedCount === 1 ? "" : "s"}`}
        </button>
      </div>

      {comparison.length > 0 ? (
        <div className="mt-6 overflow-x-auto">
          <table className="min-w-full border-separate border-spacing-0 overflow-hidden rounded-3xl text-left">
            <thead>
              <tr>
                <th className="bg-ink px-4 py-3 text-sm font-semibold text-mist">Field</th>
                {comparison.map((scheme) => (
                  <th key={scheme.scheme_id} className="bg-ink px-4 py-3 text-sm font-semibold text-mist">
                    {scheme.scheme_name}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {[
                ["Category", (scheme: ComparisonScheme) => scheme.category],
                ["Summary", (scheme: ComparisonScheme) => scheme.summary],
                ["Benefits", (scheme: ComparisonScheme) => scheme.benefits.join("; ")],
                ["Eligibility", (scheme: ComparisonScheme) => (scheme.eligibility.other_conditions || []).join("; ") || scheme.eligibility.location || "Not specified"],
                ["Documents", (scheme: ComparisonScheme) => scheme.documents_required.join("; ")],
                ["Application mode", (scheme: ComparisonScheme) => scheme.application_mode.join(" / ")],
              ].map(([label, resolver]) => (
                <tr key={label as string}>
                  <td className="border-b border-ink/10 bg-sand/50 px-4 py-4 align-top text-sm font-semibold text-ink">{label as string}</td>
                  {comparison.map((scheme) => (
                    <td key={`${scheme.scheme_id}-${label as string}`} className="border-b border-ink/10 bg-white px-4 py-4 text-sm leading-6 text-ink/75">
                      {(resolver as (scheme: ComparisonScheme) => string)(scheme)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="mt-6 rounded-3xl bg-mist px-5 py-4 text-sm leading-6 text-ink/65">
          Select at least two recommended schemes, then run comparison to see benefits, eligibility notes, required documents, and application channels side by side.
        </p>
      )}
    </section>
  );
}