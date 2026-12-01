from libs.schemas.models import IdeaGenerationRequest, IdeaGenerationResponse
from services.module_api import create_module


def generate(payload: IdeaGenerationRequest) -> IdeaGenerationResponse:
    return IdeaGenerationResponse(ideas=[], evidence_ids=payload.evidence_ids, rounds=1)


app = create_module("M8", "M8 Idea Generator", {"/generate": generate})
