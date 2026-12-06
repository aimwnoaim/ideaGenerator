"""Canonical Pydantic contracts shared by every module."""

from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, model_validator


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid")


RunId = Annotated[str, Field(pattern=r"^run_[A-Za-z0-9_-]{1,64}$")]


class Goal(StrEnum):
    STARTUP = "startup"
    PORTFOLIO = "portfolio"
    COURSE_PROJECT = "course_project"


class Compute(StrEnum):
    LAPTOP = "laptop"
    FREE_GPU = "free_gpu"
    PAID = "paid"


class VerdictName(StrEnum):
    GO = "GO"
    PIVOT = "PIVOT"
    NO_GO = "NO-GO"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class LabeledVerdictCase(Contract):
    case_id: str = Field(min_length=1, max_length=128)
    expected_verdict: VerdictName
    request: "VerdictRequest"


class EvaluationBaseline(Contract):
    dataset_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    sample_count: int = Field(gt=0)
    accuracy: float = Field(ge=0, le=1)
    confusion_matrix: dict[str, dict[str, int]]

    @model_validator(mode="after")
    def validate_baseline_matrix(self):
        total = sum(sum(row.values()) for row in self.confusion_matrix.values())
        if total != self.sample_count:
            raise ValueError("baseline confusion matrix count must equal sample_count")
        diagonal = sum(row.get(label, 0) for label, row in self.confusion_matrix.items())
        if abs(diagonal / total - self.accuracy) > 1e-6:
            raise ValueError("baseline accuracy must match the confusion matrix diagonal")
        return self


class EvaluationReport(Contract):
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    dataset_sha256: str
    sample_count: int = Field(ge=0)
    accuracy: float = Field(ge=0, le=1)
    confusion_matrix: dict[str, dict[str, int]]
    baseline_accuracy: float | None = Field(default=None, ge=0, le=1)
    regressed: bool
    regression_reasons: list[str] = Field(default_factory=list)


class Stability(StrEnum):
    STABLE = "STABLE"
    BORDERLINE = "BORDERLINE"


class Dimension(StrEnum):
    DEMAND_PAIN = "demand_pain"
    COMPETITION = "competition"
    DIFFERENTIATION = "differentiation"
    FEASIBILITY = "feasibility"
    RISK = "risk"
    LEARNING = "learning"


class RubricExampleExpected(Contract):
    score: int = Field(ge=0, le=5)
    confidence: float = Field(ge=0, le=1)
    evidence_ids: list[str] = Field(min_length=1)
    reason: str = Field(min_length=1)


class RubricExample(Contract):
    input: str = Field(min_length=1)
    expected: RubricExampleExpected


class RubricDefinition(Contract):
    dimension: Dimension
    version: int = Field(ge=1)
    scale: str = "0-5"
    anchors: dict[int, str]
    features: list[str] = Field(min_length=1)
    output_schema: list[str] = Field(min_length=1)
    examples: list[RubricExample] = Field(min_length=6)

    @model_validator(mode="after")
    def validate_complete_anchors(self):
        expected_levels = set(range(6))
        required_fields = {
            "dimension",
            "score",
            "confidence",
            "evidence_ids",
            "features",
            "reason",
            "rubric_version",
            "model",
            "prompt_version",
        }
        if set(self.output_schema) != required_fields:
            raise ValueError("rubric output_schema must declare every score and version field")
        if set(self.anchors) != expected_levels:
            raise ValueError("rubric must define exactly six anchors, from 0 through 5")
        example_levels = [example.expected.score for example in self.examples]
        if set(example_levels) != expected_levels or len(example_levels) != len(
            set(example_levels)
        ):
            raise ValueError("rubric must include exactly one worked example for each score level")
        return self


class IdeaCard(Contract):
    id: str
    name: str
    summary: str
    problem: str
    customer: str
    niche_tags: list[str] = Field(default_factory=list)
    stage: str = "unknown"
    funding_usd: int | None = Field(default=None, ge=0)
    source: str
    url: HttpUrl
    published_at: date | None = None
    fetched_at: date
    text: str


class StudentProfile(Contract):
    user_id: str
    skills: list[str] = Field(default_factory=list, max_length=50)
    hours_per_week: int = Field(ge=1, le=168)
    weeks_available: int = Field(ge=1, le=104)
    team_size: int = Field(ge=1, le=100)
    compute: Compute
    goal: Goal
    interests: list[str] = Field(default_factory=list, max_length=50)
    profile_version: int = Field(default=1, ge=1)


class EvidenceItem(Contract):
    evidence_id: str = Field(min_length=1, max_length=128)
    card_id: str = Field(min_length=1, max_length=128)
    quote: str = Field(max_length=8000)
    source: str = Field(min_length=1, max_length=160)
    url: HttpUrl
    retrieved_at: datetime


class DimensionScore(Contract):
    dimension: Dimension
    score: float = Field(ge=0, le=5)
    confidence: float = Field(ge=0, le=1)
    evidence_ids: list[str] = Field(min_length=1)
    features: dict[str, float | int | str | bool] = Field(default_factory=dict)
    reason: str
    rubric_version: str
    prompt_version: str = "scoring@v1"
    model: str
    tokens_in: int = Field(default=0, ge=0)
    tokens_out: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0, ge=0)


class GateStatus(StrEnum):
    PASS = "pass"
    FAIL = "fail"


class GateResults(Contract):
    evidence: GateStatus
    feasibility: GateStatus
    risk: GateStatus
    duplicate: GateStatus


class Thresholds(Contract):
    T_go: float = Field(default=70, ge=0, le=100)
    T_no: float = Field(default=50, ge=0, le=100)
    floor: float = Field(default=1.5, ge=0, le=5)


class Sensitivity(Contract):
    runs: int = Field(ge=0)
    flipped: int = Field(ge=0)


class ChallengeObjection(Contract):
    dimension: Dimension
    evidence_ids: list[str] = Field(min_length=1)
    supported: bool


class WhatWouldMakeGo(Contract):
    change: str
    new_score: float = Field(ge=0, le=100)
    new_verdict: VerdictName
    dimension: Dimension | None = None
    score_delta: float | None = Field(default=None, ge=0, le=5)
    extra_hours: float = Field(default=0, ge=0)
    clear_risk_blocker: bool = False
    remove_duplicate: bool = False


class Verdict(Contract):
    idea_id: str
    version: int = Field(ge=1)
    run_id: RunId
    verdict: VerdictName
    stability: Stability
    score: float = Field(ge=0, le=100)
    confidence: float = Field(ge=0, le=1)
    gates: GateResults
    gate_reasons: dict[str, str] = Field(default_factory=dict)
    weights: dict[Dimension, float]
    thresholds: Thresholds
    scores: list[DimensionScore] = Field(min_length=6, max_length=6)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    estimated_hours: float = Field(default=0, ge=0)
    risk_blocker: str | None = None
    duplicate_product: str | None = None
    weakest_dimension: Dimension | None = None
    what_would_make_go: list[WhatWouldMakeGo] = Field(default_factory=list)
    sensitivity: Sensitivity
    sensitivity_details: list[str] = Field(default_factory=list)
    what_if_change: str | None = None
    versions: dict[str, str]


class TraceKind(StrEnum):
    TOOL_CALL = "tool_call"
    LLM_CALL = "llm_call"
    DECISION = "decision"


class TraceRecord(Contract):
    run_id: RunId
    step_id: int = Field(ge=0)
    parent_step: int | None = Field(default=None, ge=0)
    agent: str
    kind: TraceKind
    tool: str | None = None
    input: str = ""
    output: str = ""
    tokens_in: int = Field(default=0, ge=0)
    tokens_out: int = Field(default=0, ge=0)
    cost_usd: float = Field(default=0, ge=0)
    latency_ms: int = Field(default=0, ge=0)
    retries: int = Field(default=0, ge=0)
    model: str | None = None
    cache_hit: bool = False
    error: str | None = None
    ts: datetime = Field(default_factory=lambda: datetime.now(UTC))


class RegisterRequest(Contract):
    email: str = Field(pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$", max_length=320)
    password: str = Field(min_length=12, max_length=256)


class AuthResponse(Contract):
    access_token: str
    token_type: str = "bearer"


class LoginRequest(RegisterRequest):
    pass


class ProfileUpdate(Contract):
    skills: list[str] = Field(default_factory=list, max_length=50)
    hours_per_week: int = Field(ge=1, le=168)
    weeks_available: int = Field(ge=1, le=104)
    team_size: int = Field(ge=1, le=100)
    compute: Compute
    goal: Goal
    interests: list[str] = Field(default_factory=list, max_length=50)


class DiscoverRequest(Contract):
    niche: str | None = None
    limit: int = Field(default=10, ge=1, le=50)


class DiscoveryOrchestrationRequest(Contract):
    run_id: RunId
    user_id: str
    request: DiscoverRequest


class ValidateRequest(Contract):
    idea: str = Field(min_length=5, max_length=10000)


class RunResponse(Contract):
    run_id: RunId
    status: str


class RunOrchestrationRequest(Contract):
    run_id: RunId
    idea_id: str
    idea: str
    profile: StudentProfile
    event_callback: HttpUrl


class ProgressEvent(Contract):
    run_id: RunId
    agent: str
    kind: str
    message: str
    tool: str | None = None
    spend_usd: float = Field(default=0, ge=0)
    estimated_cost_usd: float | None = Field(default=None, ge=0)
    ts: datetime = Field(default_factory=datetime.utcnow)


class AnswerRequest(Contract):
    answer: str


class ApprovalRequest(Contract):
    decision: str = Field(pattern="^(approve|decline)$")


class ChallengeRequest(Contract):
    claim: str
    evidence_ids: list[str] = Field(min_length=1)
    dimension: Dimension


class ChallengeResponse(Contract):
    supported: bool
    reason: str
    verdict: Verdict | None = None


class WhatIfRequest(Contract):
    change: str


class CompareRequest(Contract):
    idea_ids: list[str] = Field(min_length=2, max_length=2)


class FetchRequest(Contract):
    url: HttpUrl
    method: str = Field(default="GET", pattern="^(GET|POST)$")
    body: dict[str, Any] | None = None


class SearchRequest(Contract):
    query: str
    niche: str | None = None
    source: str | None = None
    published_after: date | None = None
    limit: int = Field(default=10, ge=1, le=100)
    profile_version: int = Field(default=1, ge=1)
    rubric_version: str = "r1"
    engine_version: str = "m6@v1"


class SearchResponse(Contract):
    evidence: list[EvidenceItem]
    cache_hit: bool = False


class RawIdea(Contract):
    name: str = Field(min_length=1, max_length=300)
    summary: str = Field(min_length=1, max_length=4000)
    url: HttpUrl
    source: str = Field(min_length=2, max_length=64)
    external_id: str | None = None
    published_at: datetime | None = None


class IngestRequest(Contract):
    source: str = Field(min_length=2, max_length=64)
    items: list[RawIdea] = Field(max_length=500)


class IngestResponse(Contract):
    run_id: str
    source: str
    added: int = Field(ge=0)
    dropped: int = Field(ge=0)
    reasons: dict[str, int]
    stale_cards: int = Field(ge=0)


class KnowledgeStatsResponse(Contract):
    cards: int = Field(ge=0)
    stale_cards: int = Field(ge=0)
    sources: int = Field(ge=0)
    platforms: int = Field(ge=0)
    niches: int = Field(ge=0)
    freshness_utc: datetime | None = None


class CardLookupRequest(Contract):
    card_id: str = Field(min_length=1, max_length=64)


class CompetitorLookupRequest(Contract):
    idea: str = Field(min_length=1, max_length=10000)
    limit: int = Field(default=10, ge=1, le=20)


class CompetitorCandidate(Contract):
    card_id: str
    name: str
    customer: str
    evidence: EvidenceItem


class CompetitorLookupResponse(Contract):
    candidates: list[CompetitorCandidate]


class SourceCountsRequest(Contract):
    query: str = Field(min_length=1, max_length=1000)


class SourceCountsResponse(Contract):
    query: str
    platform_counts: dict[str, int]
    n_sources: int = Field(ge=0)
    n_platforms: int = Field(ge=0)


class CoverageRequest(Contract):
    niche: str | None = None


class CoverageRow(Contract):
    id: int
    name: str
    cards: int = Field(ge=0)
    freshest: datetime | None = None
    stale: int = Field(ge=0)


class CoverageResponse(Contract):
    niches: list[CoverageRow]


class DriftReport(Contract):
    created_at: datetime
    before: KnowledgeStatsResponse
    after: KnowledgeStatsResponse
    card_count_change: int
    clustering: dict[str, int]
    niche_coverage: list[dict[str, Any]]
    source_failures: dict[str, str]
    before_verdict_distribution: dict[str, int] = Field(default_factory=dict)
    after_verdict_distribution: dict[str, int] = Field(default_factory=dict)
    verdict_distribution_shift_pct_points: dict[str, float] = Field(default_factory=dict)


class ScoreRequest(Contract):
    dimension: Dimension
    rubric: str
    idea: str
    evidence: list[EvidenceItem] = Field(min_length=1)
    run_id: RunId | None = None
    computed_features: dict[str, float | int | str | bool] = Field(default_factory=dict)


class ScoreResponse(DimensionScore):
    pass


class VerdictRequest(Contract):
    idea_id: str
    version: int = 1
    run_id: RunId
    profile: StudentProfile
    scores: list[DimensionScore] = Field(min_length=6, max_length=6)
    evidence: list[EvidenceItem] = Field(default_factory=list)
    estimated_hours: float = Field(ge=0)
    risk_blocker: str | None = None
    duplicate_product: str | None = None
    rubric_version: str = "r1"
    accepted_objections: list[ChallengeObjection] = Field(default_factory=list)


class WhatIfVerdictRequest(Contract):
    change: str
    candidate: VerdictRequest
    dimension: Dimension | None = None
    score_delta: float | None = Field(default=None, ge=0, le=5)
    extra_hours: float = Field(default=0, ge=0)
    clear_risk_blocker: bool = False
    remove_duplicate: bool = False


class ClaimCheck(Contract):
    claim: str
    evidence_ids: list[str] = Field(min_length=1)


class ClaimCheckRequest(Contract):
    claims: list[ClaimCheck] = Field(min_length=1)
    available_evidence_ids: list[str] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)


class ClaimCheckResult(Contract):
    claim: str
    supported: bool
    evidence_ids: list[str]
    reason: str


class ClaimCheckResponse(Contract):
    results: list[ClaimCheckResult]


class TraceWriteResponse(Contract):
    accepted: bool


class GenericResponse(Contract):
    status: str
    data: dict[str, Any] = Field(default_factory=dict)


class RuntimeConfig(Contract):
    apiBaseUrl: str


class HealthResponse(Contract):
    status: str
    module: str


class ScoutRequest(Contract):
    source: str | None = None
    idea: str | None = None
    niche: str | None = None


class ScoutResponse(Contract):
    status: str
    sources: list[str]
    scheduled: bool
    fetched: int = 0
    failures: dict[str, str] = Field(default_factory=dict)
    checkpoint: str | None = None
    items: list[dict[str, Any]] = Field(default_factory=list)


class FeatureRequest(Contract):
    idea: str
    evidence_ids: list[str]


class FeatureResponse(Contract):
    n_sources: int = Field(ge=0)
    n_platforms: int = Field(ge=0)
    trend_growth: float
    cache_hit: bool
    complaint_count: int = Field(default=0, ge=0)
    competitor_count: int = Field(default=0, ge=0)
    evidence_ids: list[str] = Field(default_factory=list)


class NicheRecord(Contract):
    id: str
    name: str
    size: int = Field(ge=0)
    trend_slope: float
    trend: str
    mentions: int = Field(ge=0)


class NicheName(Contract):
    name: str = Field(min_length=3, max_length=64, pattern=r"^[^\r\n<>]+$")


class NicheListResponse(Contract):
    niches: list[NicheRecord]


class NicheDetailResponse(Contract):
    niche: NicheRecord
    stats: list[dict[str, int | str]]
    gaps: list[dict[str, Any]]


class GapResponse(Contract):
    gaps: list[dict[str, Any]]


class IdeaGap(Contract):
    problem: str = Field(min_length=12, max_length=500)
    evidence_ids: list[str] = Field(min_length=1)
    competitor_density: int = Field(ge=0)


class ExistingProduct(Contract):
    card_id: str
    name: str = Field(min_length=1, max_length=160)
    customer: str = Field(default="", max_length=500)
    core_features: list[str] = Field(default_factory=list, max_length=30)
    evidence_ids: list[str] = Field(min_length=1)


class IdeaDraft(Contract):
    title: str = Field(min_length=5, max_length=120)
    problem: str = Field(min_length=12, max_length=1000)
    customer: str = Field(min_length=3, max_length=300)
    solution: str = Field(min_length=12, max_length=1200)
    differentiator: str = Field(min_length=8, max_length=800)
    niche_tags: list[str] = Field(min_length=1, max_length=8)
    required_skills: list[str] = Field(default_factory=list, max_length=20)
    estimated_hours: float = Field(gt=0)
    gap_evidence_ids: list[str] = Field(min_length=1)
    evidence_ids: list[str] = Field(min_length=1)


class IdeatorResponse(Contract):
    ideas: list[IdeaDraft] = Field(min_length=1, max_length=5)


class GapAnalysis(Contract):
    idea_title: str = Field(min_length=5, max_length=120)
    missing_capability: str = Field(min_length=8, max_length=800)
    user_complaint: str = Field(min_length=8, max_length=800)
    evidence_ids: list[str] = Field(min_length=1)


class GapAnalystResponse(Contract):
    analyses: list[GapAnalysis] = Field(min_length=1, max_length=5)


class SkepticObjection(Contract):
    idea_title: str = Field(min_length=5, max_length=120)
    objection: str = Field(min_length=8, max_length=800)
    evidence_ids: list[str] = Field(min_length=1)
    defeats_idea: bool = False
    duplicate_product: bool = False


class SkepticResponse(Contract):
    objections: list[SkepticObjection] = Field(default_factory=list, max_length=10)


class GeneratedIdea(IdeaDraft):
    gap_analysis: GapAnalysis


class DiscoveredIdea(Contract):
    idea: GeneratedIdea
    verdict: Verdict
    short_reason: str = Field(min_length=1, max_length=500)


class DiscoveryOrchestrationResponse(Contract):
    status: str
    run_id: RunId
    ideas: list[DiscoveredIdea] = Field(default_factory=list)
    error: str | None = None


class RunStatus(Contract):
    run_id: RunId
    status: str
    result: Verdict | None = None
    discovery: DiscoveryOrchestrationResponse | None = None
    error: str | None = None


class IdeaVersionRecord(Contract):
    version: int = Field(ge=1)
    text: str
    run_id: RunId
    verdict: Verdict


class IdeaSummary(Contract):
    idea_id: str
    title: str
    current_version: int = Field(ge=1)
    verdict: Verdict


class IdeaHistoryResponse(Contract):
    ideas: list[IdeaSummary]


class IdeaVersionsResponse(Contract):
    idea_id: str
    versions: list[IdeaVersionRecord]


class IdeaComparisonResponse(Contract):
    ideas: list[IdeaSummary] = Field(min_length=2, max_length=2)


class IdeaGenerationRequest(Contract):
    profile: StudentProfile
    niche: str | None = None
    gaps: list[IdeaGap] = Field(min_length=1, max_length=20)
    evidence: list[EvidenceItem] = Field(min_length=1, max_length=100)
    existing_products: list[ExistingProduct] = Field(default_factory=list, max_length=100)
    max_rounds: int = Field(default=3, ge=1, le=3)
    run_id: RunId | None = None


class IdeaGenerationResponse(Contract):
    ideas: list[GeneratedIdea]
    evidence_ids: list[str]
    rounds: int = Field(ge=0, le=3)
    defeated_ideas: list[str] = Field(default_factory=list)
    prompt_version: str
    model: str


class ValidationPlanRequest(Contract):
    idea: str
    profile: StudentProfile
    run_id: RunId | None = None
    evidence: list[EvidenceItem] = Field(min_length=1)
    computed_features: dict[str, float | int | str | bool] = Field(default_factory=dict)


class ValidationPlanResponse(Contract):
    scorers: list[str]
    parallel: bool
    scores: list[DimensionScore] = Field(min_length=6, max_length=6)
    estimated_hours: float = Field(ge=0)
    risk_blocker: str | None = None
    duplicate_product: str | None = None


class TraceRecordsResponse(Contract):
    records: list[TraceRecord]

class TraceReplayResponse(Contract):
    run_id: RunId
    tool_results_replayed: int = Field(ge=0)
    verdict: Verdict
    recorded_verdict_sha256: str
    replayed_verdict_sha256: str
    matches_recorded: bool
    versions: dict[str, str]
