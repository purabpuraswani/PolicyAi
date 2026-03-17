import type { FormEvent } from "react";
import type { UserProfile } from "../types";


type SearchPanelProps = {
  query: string;
  profile: UserProfile;
  loading: boolean;
  onQueryChange: (value: string) => void;
  onProfileChange: (field: keyof UserProfile, value: string | number | boolean | undefined) => void;
  onSubmit: () => void;
};


export function SearchPanel({
  query,
  profile,
  loading,
  onQueryChange,
  onProfileChange,
  onSubmit,
}: SearchPanelProps) {
  const handleSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    onSubmit();
  };

  return (
    <section className="rounded-[2rem] border border-ink/10 bg-white/80 p-6 shadow-soft backdrop-blur md:p-8">
      <div className="flex flex-col gap-2 md:flex-row md:items-end md:justify-between">
        <div>
          <p className="text-sm font-semibold uppercase tracking-[0.2em] text-moss">Eligibility + search</p>
          <h2 className="mt-2 font-display text-3xl font-semibold text-ink">Ask PolicyAI a real citizen question</h2>
        </div>
        <p className="max-w-xl text-sm leading-6 text-ink/70">
          Example: I am a 22-year-old student in Delhi looking for scholarship support, or I am a woman entrepreneur seeking a small business loan.
        </p>
      </div>

      <form className="mt-6 grid gap-4" onSubmit={handleSubmit}>
        <textarea
          value={query}
          onChange={(event) => onQueryChange(event.target.value)}
          placeholder="Describe the help you need, your age, occupation, location, and what kind of support you want."
          className="min-h-28 rounded-3xl border border-ink/10 bg-mist px-5 py-4 text-base text-ink outline-none transition focus:border-clay focus:ring-2 focus:ring-clay/20"
        />

        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          <input
            type="number"
            placeholder="Age"
            value={profile.age ?? ""}
            onChange={(event) => onProfileChange("age", event.target.value ? Number(event.target.value) : undefined)}
            className="rounded-2xl border border-ink/10 bg-mist px-4 py-3 outline-none focus:border-clay"
          />
          <input
            type="text"
            placeholder="Gender"
            value={profile.gender ?? ""}
            onChange={(event) => onProfileChange("gender", event.target.value || undefined)}
            className="rounded-2xl border border-ink/10 bg-mist px-4 py-3 outline-none focus:border-clay"
          />
          <input
            type="text"
            placeholder="Occupation"
            value={profile.occupation ?? ""}
            onChange={(event) => onProfileChange("occupation", event.target.value || undefined)}
            className="rounded-2xl border border-ink/10 bg-mist px-4 py-3 outline-none focus:border-clay"
          />
          <input
            type="text"
            placeholder="Location"
            value={profile.location ?? ""}
            onChange={(event) => onProfileChange("location", event.target.value || undefined)}
            className="rounded-2xl border border-ink/10 bg-mist px-4 py-3 outline-none focus:border-clay"
          />
        </div>

        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-4">
          {[
            ["is_farmer", "Farmer profile"],
            ["wants_healthcare", "Needs healthcare support"],
            ["wants_housing", "Needs housing support"],
            ["wants_education_support", "Needs education support"],
            ["wants_business_support", "Needs business support"],
          ].map(([key, label]) => (
            <label key={key} className="flex items-center gap-3 rounded-2xl border border-ink/10 bg-mist px-4 py-3 text-sm text-ink/80">
              <input
                type="checkbox"
                checked={Boolean(profile[key as keyof UserProfile])}
                onChange={(event) => onProfileChange(key as keyof UserProfile, event.target.checked)}
                className="h-4 w-4 accent-moss"
              />
              {label}
            </label>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-4">
          <button
            type="submit"
            disabled={loading || query.trim().length < 2}
            className="rounded-full bg-ink px-6 py-3 font-semibold text-mist transition hover:bg-moss disabled:cursor-not-allowed disabled:opacity-60"
          >
            {loading ? "Running agents..." : "Get recommendations"}
          </button>
          <p className="text-sm text-ink/60">Grounded output only. The app explains schemes from the dataset instead of inventing new ones.</p>
        </div>
      </form>
    </section>
  );
}