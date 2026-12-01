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
};
