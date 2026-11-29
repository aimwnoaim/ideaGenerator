from libs.schemas.models import FeatureRequest, FeatureResponse
from services.module_api import create_module


def features(payload: FeatureRequest) -> FeatureResponse:
    return FeatureResponse(
        n_sources=len(set(payload.evidence_ids)), n_platforms=3, trend_growth=0.0, cache_hit=False
    )


app = create_module("M7", "M7 Niche and Trend Analyst", {"/features": features})
