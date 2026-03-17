import { Database, ScanSearch, Sparkles } from "lucide-react";
import type { OverviewStats } from "../types";


type HeroProps = {
  overview: OverviewStats | null;
};


export function Hero({ overview }: HeroProps) {
  const cards = [
    {
      icon: Database,
      title: "Grounded Data Layer",
      description: overview?.data_source ?? "Loading data source...",
    },
    {
      icon: ScanSearch,
      title: "RAG Pipeline",
      description: overview?.vector_layer ?? "Loading retrieval layer...",
    },
    {
      icon: Sparkles,
      title: "Agentic AI",
      description: overview?.ai_mode ?? "Loading AI mode...",
    },
  ];

  return (
    <section className="relative overflow-hidden rounded-[2rem] border border-white/60 bg-[radial-gradient(circle_at_top_left,_rgba(239,224,183,0.95),_rgba(248,246,239,0.92)_40%,_rgba(215,240,222,0.85)_100%)] px-6 py-8 shadow-soft md:px-10 md:py-10">
      <div className="absolute -right-10 -top-14 h-44 w-44 rounded-full bg-clay/20 blur-3xl" />
      <div className="absolute bottom-0 left-0 h-36 w-36 rounded-full bg-leaf/20 blur-3xl" />
      <div className="relative grid gap-8 lg:grid-cols-[1.4fr_1fr]">
        <div>
          <p className="mb-4 inline-flex rounded-full border border-ink/10 bg-white/80 px-3 py-1 text-xs font-semibold uppercase tracking-[0.2em] text-moss">
            PolicyAI Platform
          </p>
          <h1 className="max-w-3xl font-display text-4xl font-bold leading-tight text-ink md:text-6xl">
            Discover the right government schemes without reading ten portals first.
          </h1>
          <p className="mt-4 max-w-2xl text-base leading-7 text-ink/75 md:text-lg">
            PolicyAI combines structured scheme records, a grounded retrieval pipeline, and specialized AI agents to explain eligibility, benefits, and comparison paths in plain language.
          </p>
          <div className="mt-8 flex flex-wrap gap-3 text-sm text-ink/70">
            <span className="rounded-full bg-ink px-4 py-2 text-mist">Single source of truth</span>
            <span className="rounded-full border border-ink/10 bg-white/80 px-4 py-2">Grounded recommendations</span>
            <span className="rounded-full border border-ink/10 bg-white/80 px-4 py-2">Eligibility-first experience</span>
          </div>
        </div>

        <div className="grid gap-4">
          {cards.map(({ icon: Icon, title, description }) => (
            <article key={title} className="rounded-3xl border border-white/70 bg-white/75 p-5 backdrop-blur">
              <Icon className="h-6 w-6 text-clay" />
              <h2 className="mt-3 font-display text-xl font-semibold text-ink">{title}</h2>
              <p className="mt-2 text-sm leading-6 text-ink/70">{description}</p>
            </article>
          ))}
        </div>
      </div>
    </section>
  );
}