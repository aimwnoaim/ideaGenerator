import { useEffect, useState } from "react";
import type { IdeaSummary } from "./types";

type Props = { apiBase: string; token: string; ideaIds: string[] };

export function ComparePanel({ apiBase, token, ideaIds }: Props) {
  const [ideas, setIdeas] = useState<IdeaSummary[]>([]);
  const [message, setMessage] = useState("Loading comparison…");
  useEffect(() => {
    let active = true;
    const query = new URLSearchParams(); ideaIds.forEach(id => query.append("idea_ids", id));
    fetch(`${apiBase}/compare?${query}`, { headers: { Authorization: `Bearer ${token}` } }).then(async response => {
      if (!response.ok) throw new Error("Comparison could not be loaded");
      const value = await response.json(); if (active) { setIdeas(value.ideas); setMessage(""); }
    }).catch(reason => { if (active) setMessage(reason instanceof Error ? reason.message : "Comparison unavailable"); });
    return () => { active = false; };
  }, [apiBase, token, ideaIds.join("|")]);
  return <section className="profile-form" aria-label="Idea comparison">
    <div className="eyebrow">SIDE-BY-SIDE</div><h2>Compare ideas</h2>
    {ideas.length !== 2 ? <p role="status" className="muted">{message}</p> : <div className="comparison-grid">
      {ideas.map(item => <article key={item.idea_id}><h3>{item.title}</h3><p>{item.verdict.verdict} · {item.verdict.score.toFixed(1)}/100 · {Math.round(item.verdict.confidence * 100)}% confidence</p>
        <dl>{item.verdict.scores.map(score => <div key={score.dimension}><dt>{score.dimension.replaceAll("_", " ")}</dt><dd>{score.score.toFixed(1)}/5</dd></div>)}</dl>
      </article>)}
    </div>}
  </section>;
}
