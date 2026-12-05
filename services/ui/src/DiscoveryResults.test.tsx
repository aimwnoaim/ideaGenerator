import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DiscoveryResults } from "./DiscoveryResults";

describe("DiscoveryResults", () => {
  it("explains an insufficient-evidence result instead of leaving Discover blank", () => {
    render(<DiscoveryResults ideas={[]} status="insufficient_evidence" onChallenge={vi.fn()} onWhatIf={vi.fn()} />);
    expect(screen.getByRole("region", { name: "Discovery result" })).toHaveTextContent("Not enough evidence yet");
    expect(screen.getByText(/available sources/)).toBeInTheDocument();
  });
});
