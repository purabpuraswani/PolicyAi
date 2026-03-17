import type { Scheme } from "../types";


type SchemeLibraryProps = {
  schemes: Scheme[];
};


export function SchemeLibrary({ schemes }: SchemeLibraryProps) {
  return (
    <section className="rounded-[2rem] border border-ink/10 bg-white/80 p-6 shadow-soft backdrop-blur md:p-8">
      <div className="flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-moss">Scheme library</p>
          <h2 className="mt-2 font-display text-3xl font-semibold text-ink">Structured dataset ready for retrieval</h2>
        </div>
        <p className="max-w-2xl text-sm leading-6 text-ink/70">
          Each scheme record is a structured source document with benefits, eligibility fields, steps, and official links. The frontend surfaces these records, and the backend grounds recommendations on them.
        </p>
      </div>

      <div className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {schemes.map((scheme) => (
          <article key={scheme.scheme_id} className="rounded-3xl border border-ink/10 bg-mist p-5">
            <p className="text-xs font-semibold uppercase tracking-[0.18em] text-clay">{scheme.category}</p>
            <h3 className="mt-2 font-display text-xl font-semibold text-ink">{scheme.scheme_name}</h3>
            <p className="mt-2 text-sm leading-6 text-ink/70">{scheme.summary}</p>
            <div className="mt-4 flex flex-wrap gap-2">
              {scheme.benefits.slice(0, 2).map((benefit) => (
                <span key={benefit} className="rounded-full border border-ink/10 bg-white px-3 py-1 text-xs text-ink/70">
                  {benefit}
                </span>
              ))}
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}