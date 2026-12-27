
"""Public API request and response contracts."""

from typing import Literal

from pydantic import Field, field_validator

from app.schemas.common import (
    FindingStatus,
    QuestionPriority,
    RequirementCategory,
    SectionStatus,
    StrictModel,
)

MAX_REQUEST_LENGTH = 12_000


class AnalysisRequest(StrictModel):
    request_text: str = Field(min_length=1, max_length=MAX_REQUEST_LENGTH)

    @field_validator("request_text")
    @classmethod
    def request_must_contain_non_whitespace(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("request_text must not be empty or whitespace-only")
        return value


class SourceEvidence(StrictModel):
    quote: str
    source_start: int
    source_end: int


class RequirementRelationship(StrictModel):
    relationship_id: str
    relationship_type: Literal["CONFLICT", "DEPENDENCY"]
    description: str
    explanation: str
    evidence: list[SourceEvidence] = Field(default_factory=list)
    prerequisite: str | None = None
    dependent: str | None = None
    related_finding_ids: list[str] = Field(default_factory=list)
    clarification_question: str | None = None


class RequirementFinding(StrictModel):
    finding_id: str
    requirement_description: str
    category: RequirementCategory
    status: FindingStatus
    evidence_quote: str | None
    source_start: int | None
    source_end: int | None
    additional_evidence: list[SourceEvidence] = Field(default_factory=list)
    explanation: str
    unanswered_decision: str | None
    relevance_reason: str
    evidence_validated: bool
    requires_human_review: bool = True


class VagueExpression(StrictModel):
    phrase: str
    related_finding_id: str
    source_start: int
    source_end: int
    reason: str


class BriefItem(StrictModel):
    finding_id: str
    text: str
    status: FindingStatus
    evidence_quote: str | None


class BriefSection(StrictModel):
    title: str
    status: SectionStatus
    items: list[BriefItem]
    note: str | None


class GeneratedBrief(StrictModel):
    project_overview: BriefSection
    confirmed_deliverables: BriefSection
    confirmed_features: BriefSection
    confirmed_design: BriefSection
    confirmed_content: BriefSection
    confirmed_dates: BriefSection
    confirmed_responsibilities: BriefSection
    confirmed_constraints: BriefSection
    acceptance_criteria: BriefSection
    unresolved_decisions: BriefSection


class ChecklistItem(StrictModel):
    item_id: str
    deliverable_text: str
    source_finding_id: str
    source_quote: str
    completed: bool = False


class PriorityFactors(StrictModel):
    scope_impact: int = Field(ge=0, le=3)
    estimation_impact: int = Field(ge=0, le=3)
    delivery_impact: int = Field(ge=0, le=3)
    dependency_impact: int = Field(ge=0, le=3)


class ClarificationQuestion(StrictModel):
    question_id: str
    related_finding_id: str
    question_text: str
    priority: QuestionPriority
    priority_score: int = Field(ge=0, le=12)
    priority_factors: PriorityFactors
    reason_for_asking: str


class EvidenceValidationSummary(StrictModel):
    validation_status: str
    quotations_checked: int
    quotations_passed: int
    missing_findings_checked: int
    missing_findings_valid: int
    invalid_draft_attempts_rejected: int = 0
    contextual_missing_findings_added: int = 0
    conflicts_detected: int = 0
    semantic_correctness_note: str


class AnalysisResponse(StrictModel):
    analysis_id: str
    original_request: str
    findings: list[RequirementFinding]
    relationships: list[RequirementRelationship] = Field(default_factory=list)
    vague_expressions: list[VagueExpression]
    brief: GeneratedBrief
    deliverables_checklist: list[ChecklistItem]
    clarification_questions: list[ClarificationQuestion]
    evidence_validation: EvidenceValidationSummary
    requires_human_review: bool = True
    disclaimer: str
