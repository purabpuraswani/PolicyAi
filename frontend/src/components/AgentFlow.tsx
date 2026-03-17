import type { PipelineAgentResult } from "../types";


type AgentFlowProps = {
  agents: PipelineAgentResult[];
};


export function AgentFlow({ agents }: AgentFlowProps) {
  if (!agents.length) {
    return null;
  }

  return (
    <section className="rounded-[2rem] border border-ink/10 bg-white/80 p-6 shadow-soft backdrop-blur">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-moss">Agent flow</p>
          <h2 className="mt-2 font-display text-2xl font-semibold text-ink">How the system answered</h2>
        </div>
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-3">
        {agents.map((agent) => (
          <article key={agent.agent} className="rounded-3xl border border-ink/10 bg-mist p-4">
            <h3 className="font-display text-lg font-semibold text-ink">{agent.agent}</h3>
            <p className="mt-2 text-sm leading-6 text-ink/70">{agent.output}</p>
          </article>
        ))}
      </div>
    </section>
  );
}