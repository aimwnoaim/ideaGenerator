import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { VerdictCard } from "./VerdictCard";
import type { Verdict } from "./types";

const verdict: Verdict = { verdict:"INSUFFICIENT_EVIDENCE", stability:"BORDERLINE", score:49, confidence:.4, gates:{evidence:"fail",feasibility:"pass",risk:"pass",duplicate:"pass"}, gate_reasons:{evidence:"Need independent sources on two platforms."}, scores:[{dimension:"demand_pain",score:2,confidence:.6,evidence_ids:["card_1#c0"],reason:"Two reports show a recurring issue."}], evidence:[{evidence_id:"card_1#c0",source:"HN",url:"https://example.com/idea"}], weights:{demand_pain:25}, sensitivity:{flipped:2,runs:14},sensitivity_details:["Raising demand pain by 1 changes the result."],what_would_make_go:[{dimension:"demand_pain",change:"raise demand_pain score",new_score:71,new_verdict:"GO"}] };

describe("VerdictCard",()=>{it("shows missing evidence, gates, cited score links and stability details",()=>{render(<VerdictCard verdict={verdict}/>);expect(screen.getByRole("status")).toHaveTextContent(/Need independent sources/);expect(screen.getByRole("link",{name:/card_1#c0/})).toHaveAttribute("href","https://example.com/idea");expect(screen.getByText(/BORDERLINE/)).toBeInTheDocument();expect(screen.getByText(/Raising demand pain/)).toBeInTheDocument();});});
