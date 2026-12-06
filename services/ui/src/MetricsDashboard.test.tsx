import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { MetricsDashboard } from "./MetricsDashboard";

describe("MetricsDashboard", () => {
  it("reads the gateway metrics endpoint and displays agent operations values", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
      ok: true,
      text: async () => [
        "idea_cost_per_verdict_usd 0.12",
        "idea_cache_hit_ratio 0.75",
        "idea_model_fallbacks_total 2",
        "idea_approvals_total 3",
        "critic_blocked_injections_total 1",
        'idea_agent_latency_ms{agent="ideator",quantile="0.95"} 321.5',
      ].join("\n"),
    }));
    render(<MetricsDashboard apiBase="/api" token="token" />);
    expect(await screen.findByText("Live service metrics")).toBeInTheDocument();
    expect(screen.getByText("0.12 USD")).toBeInTheDocument();
    expect(screen.getByText("1.00", { exact: false })).toBeInTheDocument();
    expect(screen.getByText("ideator")).toBeInTheDocument();
    expect(screen.getByRole("listitem")).toHaveTextContent("ideator: 321.50 ms");
    vi.unstubAllGlobals();
  });
});
