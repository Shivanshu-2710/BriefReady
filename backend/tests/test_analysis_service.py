from __future__ import annotations

import pytest

from app.core.errors import InvalidModelOutputError
from app.services.analysis_service import AnalysisService
from tests.factories import sample_draft


class SequenceProvider:
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = 0

    async def extract(self, request_text: str, repair_feedback: str | None = None):
        self.calls += 1
        item = self.outputs.pop(0)
        if isinstance(item, Exception):
            raise item
        return item

    async def aclose(self):
        return None


@pytest.mark.asyncio
async def test_analysis_assembles_grounded_response() -> None:
    request = "Build a five-page website with modern design ASAP."
    provider = SequenceProvider([sample_draft(request)])
    response = await AnalysisService(provider).analyze(request)

    assert response.original_request == request
    assert len(response.findings) == 4
    assert response.evidence_validation.quotations_checked == 3
    assert response.evidence_validation.missing_findings_valid == 1
    assert all(item.evidence_quote is None for item in response.findings if item.status == "MISSING")
    assert len(response.deliverables_checklist) == 1
    assert response.deliverables_checklist[0].source_finding_id == "REQ-001"
    assert {q.related_finding_id for q in response.clarification_questions} == {"REQ-002", "REQ-003", "MISSING-001"}
    assert response.evidence_validation.validation_status == "PASSED"
    assert response.evidence_validation.contextual_missing_findings_added == 1
    assert response.requires_human_review is True


@pytest.mark.asyncio
async def test_invalid_model_output_gets_one_controlled_retry() -> None:
    request = "Build a five-page website with modern design ASAP."
    invalid = sample_draft(request)
    invalid.findings[0].evidence_quote = "not in source"
    provider = SequenceProvider([invalid, sample_draft(request)])
    response = await AnalysisService(provider, validation_retries=1).analyze(request)
    assert provider.calls == 2
    assert response.findings[0].evidence_validated is True
    assert response.evidence_validation.invalid_draft_attempts_rejected == 1


@pytest.mark.asyncio
async def test_second_invalid_response_fails_safely() -> None:
    request = "Build a five-page website with modern design ASAP."
    invalid1 = sample_draft(request)
    invalid1.findings[0].evidence_quote = "not in source"
    invalid2 = sample_draft(request)
    invalid2.findings[0].evidence_quote = "also not in source"
    provider = SequenceProvider([invalid1, invalid2])
    with pytest.raises(InvalidModelOutputError):
        await AnalysisService(provider, validation_retries=1).analyze(request)
    assert provider.calls == 2


@pytest.mark.asyncio
async def test_provider_failure_is_not_retried_by_validation_loop() -> None:
    from app.core.errors import ProviderUnavailableError

    request = "Build a five-page website with modern design ASAP."
    provider = SequenceProvider([ProviderUnavailableError()])
    with pytest.raises(ProviderUnavailableError):
        await AnalysisService(provider, validation_retries=1).analyze(request)
    assert provider.calls == 1


@pytest.mark.asyncio
async def test_questions_are_sorted_by_deterministic_priority() -> None:
    request = "Build a five-page website with modern design ASAP."
    response = await AnalysisService(SequenceProvider([sample_draft(request)])).analyze(request)
    priorities = [question.priority.value for question in response.clarification_questions]
    assert priorities == ["CRITICAL", "HIGH", "HIGH"]
    assert response.clarification_questions[0].related_finding_id == "REQ-003"
    assert all(0 <= question.priority_score <= 12 for question in response.clarification_questions)
    assert all(sum(question.priority_factors.model_dump().values()) == question.priority_score for question in response.clarification_questions)


@pytest.mark.asyncio
async def test_unexpected_provider_object_gets_one_retry() -> None:
    request = "Build a five-page website with modern design ASAP."
    provider = SequenceProvider([{"unexpected": "shape"}, sample_draft(request)])
    response = await AnalysisService(provider, validation_retries=1).analyze(request)
    assert provider.calls == 2
    assert response.original_request == request



def test_deliverables_checklist_excludes_features_and_unresolved_items() -> None:
    from app.schemas.analysis import RequirementFinding
    from app.schemas.common import FindingStatus, RequirementCategory
    from app.services.brief_builder import build_checklist

    findings = [
        RequirementFinding(
            finding_id="REQ-001", requirement_description="A website is requested.",
            category=RequirementCategory.DELIVERABLES, status=FindingStatus.CONFIRMED,
            evidence_quote="website", source_start=7, source_end=14,
            explanation="Explicitly stated.", unanswered_decision=None,
            relevance_reason="The website is the requested output.", evidence_validated=True,
        ),
        RequirementFinding(
            finding_id="REQ-002", requirement_description="Search is requested.",
            category=RequirementCategory.FEATURES, status=FindingStatus.CONFIRMED,
            evidence_quote="search", source_start=24, source_end=30,
            explanation="Explicitly stated.", unanswered_decision=None,
            relevance_reason="Search functionality is explicitly requested.", evidence_validated=True,
        ),
        RequirementFinding(
            finding_id="REQ-003", requirement_description="Page count is unresolved.",
            category=RequirementCategory.DELIVERABLES, status=FindingStatus.UNCLEAR,
            evidence_quote="website", source_start=7, source_end=14,
            explanation="No page count is defined.", unanswered_decision="The page count.",
            relevance_reason="Page count affects website scope.", evidence_validated=True,
        ),
    ]
    checklist = build_checklist(findings)
    assert len(checklist) == 1
    assert checklist[0].source_finding_id == "REQ-001"
