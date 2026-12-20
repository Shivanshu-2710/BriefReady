"""Pydantic schema supplied to the structured-output model API."""

from pydantic import Field

from app.schemas.common import (
    FindingStatus,
    QuestionPriority,
    RequirementCategory,
    StrictModel,
)


class AIRequirementFinding(StrictModel):
    finding_id: str = Field(min_length=1, max_length=32)
    requirement_description: str = Field(min_length=1, max_length=500)
    category: RequirementCategory
    status: FindingStatus
    evidence_quote: str | None
    source_start: int | None
    source_end: int | None
    explanation: str = Field(min_length=1, max_length=1000)
    unanswered_decision: str | None
    relevance_reason: str = Field(min_length=1, max_length=500)


class AIVagueExpression(StrictModel):
    phrase: str = Field(min_length=1, max_length=160)
    related_finding_id: str = Field(min_length=1, max_length=32)
    source_start: int
    source_end: int
    reason: str = Field(min_length=1, max_length=500)


class AIClarificationQuestion(StrictModel):
    related_finding_id: str = Field(min_length=1, max_length=32)
    question_text: str = Field(min_length=5, max_length=500)
    suggested_priority: QuestionPriority
    reason_for_asking: str = Field(min_length=1, max_length=500)


class AIAnalysisDraft(StrictModel):
    findings: list[AIRequirementFinding] = Field(max_length=60)
    vague_expressions: list[AIVagueExpression] = Field(max_length=40)
    clarification_questions: list[AIClarificationQuestion] = Field(max_length=60)
