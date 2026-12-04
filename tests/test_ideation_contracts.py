import json
from pathlib import Path

import jsonschema
from libs.schemas.models import (
    ExistingProduct,
    GapAnalysis,
    GapAnalystResponse,
    GeneratedIdea,
    IdeaDraft,
    IdeaGap,
    IdeaGenerationRequest,
    IdeaGenerationResponse,
    IdeatorResponse,
    SkepticObjection,
    SkepticResponse,
)

from tests.helpers import evidence, profile


def test_ideation_requests_and_agent_outputs_match_exported_schemas():
    records = evidence(3)
    draft = IdeaDraft(
        title="Tutor Feedback Planner",
        problem="Tutors struggle to identify repeated learner issues.",
        customer="Independent tutors",
        solution="A small Python dashboard groups recurring lesson feedback.",
        differentiator="Built for solo tutors with limited project hours.",
        niche_tags=["education"],
        required_skills=["python"],
        estimated_hours=60,
        gap_evidence_ids=[records[0].evidence_id],
        evidence_ids=[records[0].evidence_id, records[1].evidence_id],
    )
    analysis = GapAnalysis(
        idea_title=draft.title,
        missing_capability="A simple recurring feedback view.",
        user_complaint="Tutors cannot find repeated learner problems.",
        evidence_ids=[records[0].evidence_id],
    )
    generated = GeneratedIdea(**draft.model_dump(), gap_analysis=analysis)
    request = IdeaGenerationRequest(
        profile=profile(),
        niche="education",
        gaps=[
            IdeaGap(
                problem="Tutors struggle to identify repeated learner issues.",
                evidence_ids=[records[0].evidence_id],
                competitor_density=1,
            )
        ],
        evidence=records,
        existing_products=[
            ExistingProduct(
                card_id=records[2].card_id,
                name="Old Tutor Tool",
                customer="Tutors",
                core_features=["calendar sync"],
                evidence_ids=[records[2].evidence_id],
            )
        ],
        run_id="run_contracts",
    )
    samples = [
        (IdeaDraft, draft),
        (GeneratedIdea, generated),
        (IdeaGenerationRequest, request),
        (
            IdeaGenerationResponse,
            IdeaGenerationResponse(
                ideas=[generated],
                evidence_ids=generated.evidence_ids,
                rounds=1,
                prompt_version="ideation@v1",
                model="qwen2.5:3b",
            ),
        ),
        (IdeatorResponse, IdeatorResponse(ideas=[draft])),
        (GapAnalystResponse, GapAnalystResponse(analyses=[analysis])),
        (
            SkepticResponse,
            SkepticResponse(
                objections=[
                    SkepticObjection(
                        idea_title=draft.title,
                        objection="The evidence suggests users may not adopt this workflow.",
                        evidence_ids=[records[0].evidence_id],
                        defeats_idea=True,
                    )
                ]
            ),
        ),
    ]
    root = Path(__file__).resolve().parents[1]
    for model, sample in samples:
        schema = json.loads(
            (root / "schemas" / f"{model.__name__}.schema.json").read_text(encoding="utf-8")
        )
        jsonschema.Draft202012Validator(schema).validate(sample.model_dump(mode="json"))
        model.model_validate(sample.model_dump(mode="json"))
