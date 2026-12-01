export type Profile = {
  skills: string[]; hours_per_week: number; weeks_available: number; team_size: number;
  compute: "laptop" | "free_gpu" | "paid";
  goal: "startup" | "portfolio" | "course_project"; interests: string[];
};

export type ProgressEvent = {
  run_id: string; agent: string; kind: string; message: string; tool?: string | null;
  spend_usd: number; ts: string;
};

export type Verdict = {
  verdict: string; stability: string; score: number; confidence: number;
  weakest_dimension?: string | null;
  gates: Record<string, string>; gate_reasons: Record<string, string>;
  scores: { dimension: string; score: number; confidence: number; evidence_ids: string[]; reason: string }[];
  evidence: { evidence_id: string; source: string; url: string }[];
  weights: Record<string, number>;
  sensitivity: { flipped: number; runs: number };
  sensitivity_details: string[];
  what_would_make_go: { dimension?: string | null; change: string; new_score: number; new_verdict: string }[];
};
