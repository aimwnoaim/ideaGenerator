import type { DiscoveryIdea } from "./types";
import { VerdictCard } from "./VerdictCard";

type Props = {
  ideas: DiscoveryIdea[];
  status: string;
  onChallenge: (claim: string, evidenceIds: string[], dimension: string) => Promise<string>;
  onWhatIf: (change: string) => Promise<void>;
};

export function DiscoveryResults({ ideas, status, onChallenge, onWhatIf }: Props) {
  if (ideas.length === 0 && status === "insufficient_evidence") {
    return <section className="discovery-results" aria-label="Discovery result" aria-live="polite">
      <h2>Not enough evidence yet</h2>
      <p>Discovery could not find a supported idea from the available sources. Add more source data or try again later.</p>
    </section>;
  }
  if (ideas.length === 0) return null;
  return <section className="discovery-results" aria-label="Ranked ideas"><h2>Ranked ideas</h2>{ideas.map((item, index) =>
    <article className="profile-form" key={`${item.verdict.idea_id}-${index}`}>
      <div className="eyebrow">RANK {index + 1} · {item.short_reason}</div><h3>{item.idea.title}</h3>
      <p>{item.idea.problem}</p><p>{item.idea.solution}</p>
      <VerdictCard verdict={item.verdict} onChallenge={onChallenge} onWhatIf={onWhatIf} />
    </article>)}
  </section>;
}
