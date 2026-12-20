from __future__ import annotations

from app.schemas.ai import (
    AIAnalysisDraft,
    AIClarificationQuestion,
    AIRequirementFinding,
    AIVagueExpression,
)
from app.schemas.common import FindingStatus, QuestionPriority, RequirementCategory


def sample_draft(request_text: str) -> AIAnalysisDraft:
    deliverable_quote = "five-page website"
    design_quote = "modern design"
    deadline_quote = "ASAP"
    deliverable_start = request_text.index(deliverable_quote)
    design_start = request_text.index(design_quote)
    deadline_start = request_text.index(deadline_quote)

    return AIAnalysisDraft(
        findings=[
            AIRequirementFinding(
                finding_id="REQ-001",
                requirement_description="A five-page website is requested.",
                category=RequirementCategory.DELIVERABLES,
                status=FindingStatus.CONFIRMED,
                evidence_quote=deliverable_quote,
                source_start=deliverable_start,
                source_end=deliverable_start + len(deliverable_quote),
                explanation="The client explicitly states the website and page count.",
                unanswered_decision=None,
                relevance_reason="The main requested deliverable and page count define scope.",
            ),
            AIRequirementFinding(
                finding_id="REQ-002",
                requirement_description="A modern design is requested.",
                category=RequirementCategory.DESIGN,
                status=FindingStatus.UNCLEAR,
                evidence_quote=design_quote,
                source_start=design_start,
                source_end=design_start + len(design_quote),
                explanation="Modern is subjective and does not specify a visual direction.",
                unanswered_decision="The intended visual style.",
                relevance_reason="Design direction affects the visual work and review process.",
            ),
            AIRequirementFinding(
                finding_id="REQ-003",
                requirement_description="ASAP",
                category=RequirementCategory.DATES_DEADLINES,
                status=FindingStatus.UNCLEAR,
                evidence_quote=deadline_quote,
                source_start=deadline_start,
                source_end=deadline_start + len(deadline_quote),
                explanation="ASAP expresses urgency but does not provide a calendar deadline.",
                unanswered_decision="The exact delivery date.",
                relevance_reason="A delivery date is required for scheduling and estimation.",
            ),
            AIRequirementFinding(
                finding_id="REQ-004",
                requirement_description="The required content provider is not specified.",
                category=RequirementCategory.RESPONSIBILITIES,
                status=FindingStatus.MISSING,
                evidence_quote=None,
                source_start=None,
                source_end=None,
                explanation="The request does not state who will supply the website content.",
                unanswered_decision="Who will provide the website text and images?",
                relevance_reason="Website content ownership affects dependencies and delivery planning.",
            ),
        ],
        vague_expressions=[
            AIVagueExpression(
                phrase=design_quote,
                related_finding_id="REQ-002",
                source_start=design_start,
                source_end=design_start + len(design_quote),
                reason="Modern is subjective without a concrete design reference.",
            ),
            AIVagueExpression(
                phrase=deadline_quote,
                related_finding_id="REQ-003",
                source_start=deadline_start,
                source_end=deadline_start + len(deadline_quote),
                reason="ASAP does not establish a calendar date.",
            ),
        ],
        clarification_questions=[
            AIClarificationQuestion(
                related_finding_id="REQ-002",
                question_text="What visual style should guide the modern design?",
                suggested_priority=QuestionPriority.HIGH,
                reason_for_asking="The visual direction needs agreement.",
            ),
            AIClarificationQuestion(
                related_finding_id="REQ-003",
                question_text="What is the exact delivery date?",
                suggested_priority=QuestionPriority.CRITICAL,
                reason_for_asking="A date is needed to plan the work.",
            ),
            AIClarificationQuestion(
                related_finding_id="REQ-004",
                question_text="Who will provide the website text and images?",
                suggested_priority=QuestionPriority.HIGH,
                reason_for_asking="Content ownership affects delivery dependencies.",
            ),
        ],
    )
