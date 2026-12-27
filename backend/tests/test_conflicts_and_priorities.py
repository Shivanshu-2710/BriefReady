
from __future__ import annotations

import pytest

from app.core.errors import DraftValidationError
from app.schemas.ai import AIAnalysisDraft, AIRequirementFinding
from app.schemas.analysis import RequirementFinding
from app.schemas.common import FindingStatus, RequirementCategory
from app.services.analysis_service import AnalysisService
from app.services.brief_builder import build_brief, build_checklist
from app.services.contextual_analysis import detect_page_count_conflicts
from app.services.output_validator import validate_generated_outputs
from app.services.question_builder import build_questions


class StaticProvider:
    def __init__(self, draft):
        self.draft = draft

    async def extract(self, request_text: str, repair_feedback: str | None = None):
        return self.draft

    async def aclose(self):
        return None


def _finding(
    finding_id: str,
    status: FindingStatus,
    category: RequirementCategory,
    description: str,
    quote: str | None,
    start: int | None,
    end: int | None,
    decision: str | None = None,
) -> RequirementFinding:
    return RequirementFinding(
        finding_id=finding_id,
        requirement_description=description,
        category=category,
        status=status,
        evidence_quote=quote,
        source_start=start,
        source_end=end,
        explanation="Test finding.",
        unanswered_decision=decision,
        relevance_reason="The request context makes this relevant.",
        evidence_validated=True,
    )


@pytest.mark.asyncio
async def test_conflicting_page_counts_become_one_unclear_finding_with_two_quotes() -> None:
    request = "The website should have three pages. The final website must have five pages."
    conflicts = detect_page_count_conflicts(request)
    assert len(conflicts) == 1
    assert [item.quote for item in conflicts[0].evidence] == ["three pages", "five pages"]

    draft = AIAnalysisDraft(findings=[], vague_expressions=[], clarification_questions=[])
    response = await AnalysisService(StaticProvider(draft)).analyze(request)

    conflict = next(item for item in response.findings if item.finding_id == "CONFLICT-001")
    assert conflict.status == FindingStatus.UNCLEAR
    assert conflict.evidence_quote == "three pages"
    assert [item.quote for item in conflict.additional_evidence] == ["five pages"]
    assert request[conflict.source_start:conflict.source_end] == conflict.evidence_quote
    assert request[
        conflict.additional_evidence[0].source_start:
        conflict.additional_evidence[0].source_end
    ] == "five pages"
    assert response.evidence_validation.conflicts_detected == 1


@pytest.mark.asyncio
async def test_page_count_conflict_absorbs_duplicate_constraint_findings() -> None:
    request = (
        "The website must have exactly 4 pages. "
        "The website must have exactly 6 pages."
    )

    conflicts = detect_page_count_conflicts(request)
    assert len(conflicts) == 1

    first_evidence, second_evidence = conflicts[0].evidence

    draft = AIAnalysisDraft(
        findings=[
            AIRequirementFinding(
                finding_id="REQ-002",
                status=FindingStatus.UNCLEAR,
                category=RequirementCategory.CONSTRAINTS,
                requirement_description=first_evidence.quote,
                evidence_quote=first_evidence.quote,
                source_start=first_evidence.start,
                source_end=first_evidence.end,
                explanation="The page count needs clarification.",
                unanswered_decision="Should the website have four pages?",
                relevance_reason="Page count affects website scope.",
            ),
            AIRequirementFinding(
                finding_id="REQ-003",
                status=FindingStatus.UNCLEAR,
                category=RequirementCategory.CONSTRAINTS,
                requirement_description=second_evidence.quote,
                evidence_quote=second_evidence.quote,
                source_start=second_evidence.start,
                source_end=second_evidence.end,
                explanation="The page count needs clarification.",
                unanswered_decision="Should the website have six pages?",
                relevance_reason="Page count affects website scope.",
            ),
        ],
        vague_expressions=[],
        clarification_questions=[],
    )
    response = await AnalysisService(StaticProvider(draft)).analyze(request)

    page_count_findings = [
        finding
        for finding in response.findings
        if "page" in finding.requirement_description.lower()
    ]

    assert len(page_count_findings) == 1
    assert page_count_findings[0].finding_id == "CONFLICT-001"
    assert page_count_findings[0].status == FindingStatus.UNCLEAR

    conflict = page_count_findings[0]
    assert conflict.evidence_quote == first_evidence.quote
    assert [item.quote for item in conflict.additional_evidence] == [
        second_evidence.quote
    ]

    page_count_questions = [
        question
        for question in response.clarification_questions
        if "page" in question.question_text.lower()
    ]

    assert len(page_count_questions) == 1
    assert page_count_questions[0].related_finding_id == "CONFLICT-001"


def test_question_priority_has_explainable_factor_scores_and_stable_order() -> None:
    findings = [
        _finding("D1", FindingStatus.MISSING, RequirementCategory.DATES_DEADLINES, "Date missing", None, None, None, "What date?"),
        _finding("F1", FindingStatus.UNCLEAR, RequirementCategory.FEATURES, "Feature unclear", "booking", 0, 7, "What should happen?"),
        _finding("S1", FindingStatus.UNCLEAR, RequirementCategory.DESIGN, "Design unclear", "modern", 8, 14, "What style?"),
    ]
    questions = build_questions(findings)
    assert questions[0].related_finding_id == "F1"
    assert questions[0].priority.value == "CRITICAL"
    assert questions[0].priority_score == 9
    assert questions[0].priority_factors.scope_impact == 3
    assert questions[1].related_finding_id == "D1"
    assert questions[1].priority.value == "CRITICAL"
    assert "delivery impact 3/3" in questions[1].reason_for_asking
    assert questions[2].priority.value == "HIGH"


def test_generated_output_validator_rejects_broken_question_reference() -> None:
    finding = _finding(
        "REQ-001", FindingStatus.CONFIRMED, RequirementCategory.DELIVERABLES,
        "A one-page website is requested.", "one-page website", 8, 25,
    )
    unclear = _finding(
        "REQ-002", FindingStatus.UNCLEAR, RequirementCategory.DESIGN,
        "Modern design is requested.", "modern", 30, 36, "The visual style."
    )
    brief = build_brief([finding, unclear])
    checklist = build_checklist([finding, unclear])
    questions = build_questions([finding, unclear])
    questions[0] = questions[0].model_copy(update={"related_finding_id": "NOT-A-FINDING"})
    with pytest.raises(DraftValidationError, match="nonexistent finding"):
        validate_generated_outputs([finding, unclear], brief, checklist, questions)


def test_generated_output_validator_rejects_non_deliverable_checklist_reference() -> None:
    from app.schemas.analysis import ChecklistItem

    deliverable = _finding(
        "REQ-001", FindingStatus.CONFIRMED, RequirementCategory.FEATURES,
        "Search is requested.", "search", 0, 6,
    )
    checklist = [ChecklistItem(
        item_id="DEL-001", deliverable_text="Search", source_finding_id="REQ-001",
        source_quote="search", completed=False,
    )]
    with pytest.raises(DraftValidationError, match="confirmed deliverable"):
        validate_generated_outputs([deliverable], build_brief([deliverable]), checklist, [])


def test_generated_output_validator_rejects_forged_priority_factors() -> None:
    finding = _finding(
        "REQ-UNCLEAR", FindingStatus.UNCLEAR, RequirementCategory.DESIGN,
        "The design direction is unclear.", "modern", 0, 6, "The visual direction."
    )
    brief = build_brief([finding])
    checklist = build_checklist([finding])
    questions = build_questions([finding])
    forged_factors = questions[0].priority_factors.model_copy(update={"scope_impact": 0})
    questions[0] = questions[0].model_copy(update={"priority_factors": forged_factors})

    with pytest.raises(DraftValidationError, match="deterministic priority rules"):
        validate_generated_outputs([finding], brief, checklist, questions)


def test_generated_output_validator_requires_one_question_for_each_unresolved_finding() -> None:
    finding = _finding(
        "REQ-MISSING", FindingStatus.MISSING, RequirementCategory.DELIVERABLES,
        "The page structure is not specified.", None, None, None, "Which pages?"
    )
    with pytest.raises(DraftValidationError, match="exactly one traceable clarification question"):
        validate_generated_outputs([finding], build_brief([finding]), build_checklist([finding]), [])


def test_page_count_options_are_not_reported_as_conflicts() -> None:
    assert detect_page_count_conflicts("The website can have three or five pages.") == []


def test_page_count_conflict_keeps_all_source_phrases() -> None:
    conflicts = detect_page_count_conflicts(
        "The site needs three pages initially. The final site must have five pages."
    )
    assert len(conflicts) == 1
    assert [item.quote for item in conflicts[0].evidence] == ["three pages", "five pages"]


def test_distinct_page_count_targets_are_not_reported_as_a_conflict() -> None:
    request = "The website should have three pages. The brochure should have five pages."
    assert detect_page_count_conflicts(request) == []
