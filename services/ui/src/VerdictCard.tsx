import type { Verdict } from "./types";

type Props = { verdict: Verdict | null };
export function VerdictCard({ verdict }: Props) {
  return <section className="verdict-card" aria-label="Verdict card">
    <div className="eyebrow">M11 · DETERMINISTIC VERDICT</div>
    <h2>{verdict ? verdict.verdict.replaceAll("_", " ") : "Your verdict will appear here"}</h2>
    {!verdict ? <p className="muted">Evidence, scores, gates and stability checks are being assembled.</p> : <>
      <div className="score-line"><strong>{verdict.score.toFixed(1)}</strong><span>/ 100</span><span className="confidence">{Math.round(verdict.confidence * 100)}% confidence</span></div>
      <p>Stability · {verdict.stability.toLowerCase()}</p>
      {verdict.weakest_dimension && <p>Focus area · {verdict.weakest_dimension.replaceAll("_", " ")}</p>}
      {verdict.verdict === "INSUFFICIENT_EVIDENCE" && <p role="status">{Object.values(verdict.gate_reasons).filter(Boolean).join(" ") || "More independent evidence is needed."}</p>}
      <h3>Decision gates</h3><ul className="gate-list">{Object.entries(verdict.gates).map(([gate, status]) => <li key={gate}><strong>{gate.replaceAll("_", " ")}</strong>: {status}{verdict.gate_reasons[gate] && <span> — {verdict.gate_reasons[gate]}</span>}</li>)}</ul>
      <h3>Dimension scores</h3><div className="dimension-list">{verdict.scores.map(score => <article key={score.dimension}><strong>{score.dimension.replaceAll("_", " ")}</strong><span>{score.score.toFixed(1)}/5 · {Math.round(score.confidence * 100)}%</span><ul>{score.evidence_ids.map(id => { const item=verdict.evidence.find(ev => ev.evidence_id===id); return <li key={id}>{item ? <a href={item.url} target="_blank" rel="noreferrer">{id} · {item.source}</a> : <span>{id}</span>}</li>; })}</ul><p>{score.reason}</p></article>)}</div>
      <h3>Weights</h3><p>{Object.entries(verdict.weights).map(([dimension, weight]) => `${dimension.replaceAll("_", " ")} ${weight}%`).join(" · ")}</p>
      <h3>Sensitivity · {verdict.sensitivity.flipped > 0 ? "BORDERLINE" : "stable"}</h3><p>{verdict.sensitivity.runs} perturbation runs · {verdict.sensitivity.flipped} flips</p>
      {verdict.sensitivity_details.length > 0 && <ul>{verdict.sensitivity_details.map((item, index) => <li key={index}>{item}</li>)}</ul>}
      {verdict.what_would_make_go.length > 0 && <><h3>What would make this a GO</h3><ul>{verdict.what_would_make_go.map((item,index)=><li key={index}>{item.change} gives {item.new_verdict} ({item.new_score.toFixed(1)})</li>)}</ul></>}
      <div className="verdict-note">Scores cite public evidence. Deterministic M11 code applies gates, thresholds and the final verdict.</div>
    </>}
  </section>;
}

