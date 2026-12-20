from __future__ import annotations

import pytest

from app.core.errors import InvalidModelOutputError
from app.schemas.ai import AIAnalysisDraft
from app.schemas.common import FindingStatus
from app.services.analysis_service import AnalysisService


class StaticProvider:
    def __init__(self, outputs):
        self.outputs = list(outputs)
        self.calls = 0

    async def extract(self, request_text: str, repair_feedback: str | None = None):
        self.calls += 1
        output = self.outputs.pop(0)
        if isinstance(output, Exception):
            raise output
        return output

    async def aclose(self):
        return None


def empty_draft() -> AIAnalysisDraft:
    return AIAnalysisDraft(findings=[], vague_expressions=[], clarification_questions=[])


def evidence_draft(request: str) -> AIAnalysisDraft:
    deliverable = "three-page website"
    modern = "modern design"
    modern_phrase = "modern"
    asap = "ASAP"
    deliverable_start = request.index(deliverable)
    modern_start = request.index(modern)
    modern_phrase_start = request.index(modern_phrase)
    asap_start = request.index(asap)
    return AIAnalysisDraft(
        findings=[
            {
                "finding_id": "REQ-001",
                "requirement_description": "A three-page website is requested.",
                "category": "deliverables",
                "status": "CONFIRMED",
                "evidence_quote": deliverable,
                "source_start": deliverable_start,
                "source_end": deliverable_start + len(deliverable),
                "explanation": "The requested website and page count are explicit.",
                "unanswered_decision": None,
                "relevance_reason": "The website page count defines the deliverable scope.",
            },
            {
                "finding_id": "REQ-002",
                "requirement_description": "A modern design is requested.",
                "category": "design",
                "status": "UNCLEAR",
                "evidence_quote": modern,
                "source_start": modern_start,
                "source_end": modern_start + len(modern),
                "explanation": "Modern is subjective and does not establish a specific visual direction.",
                "unanswered_decision": "The intended visual direction.",
                "relevance_reason": "Visual direction affects design choices for the website.",
            },
            {
                "finding_id": "REQ-003",
                "requirement_description": "ASAP",
                "category": "dates_deadlines",
                "status": "UNCLEAR",
                "evidence_quote": asap,
                "source_start": asap_start,
                "source_end": asap_start + len(asap),
                "explanation": "ASAP does not identify a calendar date.",
                "unanswered_decision": "The exact delivery date.",
                "relevance_reason": "A delivery date is needed to plan the website work.",
            },
        ],
        vague_expressions=[
            {
                "phrase": modern_phrase,
                "related_finding_id": "REQ-002",
                "source_start": modern_phrase_start,
                "source_end": modern_phrase_start + len(modern_phrase),
                "reason": "Modern is a subjective design term.",
            }
        ],
        clarification_questions=[],
    )


@pytest.mark.asyncio
async def test_all_three_improvements_work_in_one_analysis() -> None:
    request = "Build a three-page website with a modern design. Deliver ASAP."
    provider = StaticProvider([evidence_draft(request)])
    response = await AnalysisService(provider).analyze(request)

    by_id = {item.finding_id: item for item in response.findings}
    assert by_id["REQ-001"].status == FindingStatus.CONFIRMED
    assert request[by_id["REQ-001"].source_start:by_id["REQ-001"].source_end] == "three-page website"
    assert by_id["REQ-002"].status == FindingStatus.UNCLEAR
    assert any(item.phrase == "ASAP" for item in response.vague_expressions)

    missing = [item for item in response.findings if item.status == FindingStatus.MISSING]
    assert len(missing) == 1
    assert missing[0].evidence_quote is None
    assert missing[0].source_start is None and missing[0].source_end is None
    assert missing[0].unanswered_decision

    # Only the explicit deliverable enters the checklist.
    assert len(response.deliverables_checklist) == 1
    checklist_item = response.deliverables_checklist[0]
    assert checklist_item.source_finding_id == "REQ-001"
    assert by_id[checklist_item.source_finding_id].status == FindingStatus.CONFIRMED

    # Every question is traceable to an unresolved finding and exposes its priority factors.
    assert response.clarification_questions
    for question in response.clarification_questions:
        source = by_id[question.related_finding_id]
        assert source.status in {FindingStatus.UNCLEAR, FindingStatus.MISSING}
        assert question.priority_score == sum(question.priority_factors.model_dump().values())
        assert question.reason_for_asking

    assert response.evidence_validation.validation_status == "PASSED"
    assert response.evidence_validation.quotations_checked == response.evidence_validation.quotations_passed


@pytest.mark.asyncio
async def test_ecommerce_context_adds_only_relevant_missing_decisions() -> None:
    response = await AnalysisService(StaticProvider([empty_draft()])).analyze("Build an e-commerce website.")
    missing = [item for item in response.findings if item.status == FindingStatus.MISSING]
    assert len(missing) == 4
    decisions = {item.unanswered_decision for item in missing}
    assert any("products" in decision.casefold() for decision in decisions)
    assert any("payment" in decision.casefold() for decision in decisions)
    assert any("orders" in decision.casefold() for decision in decisions)
    assert all(item.evidence_quote is None for item in missing)
    assert all(item.source_start is None and item.source_end is None for item in missing)
    assert all(item.unanswered_decision and item.relevance_reason for item in missing)
    assert response.deliverables_checklist == []
    assert {question.related_finding_id for question in response.clarification_questions} == {item.finding_id for item in missing}


@pytest.mark.asyncio
async def test_portfolio_context_does_not_suggest_login_or_payment() -> None:
    response = await AnalysisService(StaticProvider([empty_draft()])).analyze("Create a personal portfolio website.")
    missing_descriptions = " ".join(
        item.requirement_description.casefold()
        for item in response.findings if item.status == FindingStatus.MISSING
    )
    assert "work samples" in missing_descriptions
    assert "login" not in missing_descriptions
    assert "payment" not in missing_descriptions
    assert "shopping cart" not in missing_descriptions


@pytest.mark.asyncio
async def test_invalid_quote_is_rejected_after_controlled_retry_limit() -> None:
    request = "Build a website."
    invalid = AIAnalysisDraft(
        findings=[{
            "finding_id": "REQ-001",
            "requirement_description": "A website is requested.",
            "category": "deliverables",
            "status": "CONFIRMED",
            "evidence_quote": "Build an application",
            "source_start": 0,
            "source_end": 20,
            "explanation": "Unsupported quotation.",
            "unanswered_decision": None,
            "relevance_reason": "The website is the requested deliverable.",
        }],
        vague_expressions=[],
        clarification_questions=[],
    )
    provider = StaticProvider([invalid, invalid])
    with pytest.raises(InvalidModelOutputError):
        await AnalysisService(provider, validation_retries=1).analyze(request)
    assert provider.calls == 2


@pytest.mark.asyncio
async def test_multiple_confirmed_deliverables_produce_only_grounded_checklist_items() -> None:
    request = (
        "Build a website, admin dashboard, and reporting module. "
        "Pages are Home, About, and Contact. We will provide the copy and images. "
        "Use a modern design."
    )
    evidence = ["website", "admin dashboard", "reporting module", "modern design"]
    descriptions = [
        "A website is requested.",
        "An admin dashboard is requested.",
        "A reporting module is requested.",
        "A modern design is requested.",
    ]
    categories = ["deliverables", "deliverables", "deliverables", "design"]
    statuses = ["CONFIRMED", "CONFIRMED", "CONFIRMED", "UNCLEAR"]
    findings = []
    for index, (quote, description, category, status) in enumerate(
        zip(evidence, descriptions, categories, statuses, strict=True), start=1
    ):
        start = request.index(quote)
        findings.append({
            "finding_id": f"REQ-{index:03d}",
            "requirement_description": description,
            "category": category,
            "status": status,
            "evidence_quote": quote,
            "source_start": start,
            "source_end": start + len(quote),
            "explanation": "The source phrase supports this finding.",
            "unanswered_decision": None if status == "CONFIRMED" else "The intended visual direction.",
            "relevance_reason": "This detail affects the requested project scope.",
        })

    modern_start = request.index("modern")
    draft = AIAnalysisDraft(
        findings=findings,
        vague_expressions=[{
            "phrase": "modern",
            "related_finding_id": "REQ-004",
            "source_start": modern_start,
            "source_end": modern_start + len("modern"),
            "reason": "Modern is a subjective visual description.",
        }],
        clarification_questions=[],
    )
    response = await AnalysisService(StaticProvider([draft])).analyze(request)

    assert len(response.deliverables_checklist) == 3
    findings_by_id = {item.finding_id: item for item in response.findings}
    for item in response.deliverables_checklist:
        source = findings_by_id[item.source_finding_id]
        assert source.status == FindingStatus.CONFIRMED
        assert source.category.value == "deliverables"
        assert item.source_quote == source.evidence_quote
        assert item.deliverable_text == source.requirement_description


@pytest.mark.asyncio
async def test_judge_demo_ecommerce_request_runs_all_three_improvements_together() -> None:
    request = (
        "Build a modern e-commerce website quickly. Include product listings and a shopping cart. "
        "I will provide the logo but need help with the remaining content."
    )
    def finding(finding_id: str, description: str, category: str, status: str, quote: str, decision: str | None):
        start = request.index(quote)
        return {
            "finding_id": finding_id,
            "requirement_description": description,
            "category": category,
            "status": status,
            "evidence_quote": quote,
            "source_start": start,
            "source_end": start + len(quote),
            "explanation": "This statement is taken from the client request.",
            "unanswered_decision": decision,
            "relevance_reason": "This detail affects the requested e-commerce website scope and delivery.",
        }

    draft = AIAnalysisDraft(
        findings=[
            finding("REQ-001", "e-commerce website", "deliverables", "CONFIRMED", "e-commerce website", None),
            finding("REQ-002", "product listings", "features", "CONFIRMED", "product listings", None),
            finding("REQ-003", "shopping cart", "features", "CONFIRMED", "shopping cart", None),
            finding("REQ-004", "I will provide the logo", "responsibilities", "CONFIRMED", "I will provide the logo", None),
            finding("REQ-005", "modern", "design", "UNCLEAR", "modern", "The intended visual direction."),
            finding("REQ-006", "quickly", "dates_deadlines", "UNCLEAR", "quickly", "The agreed delivery date."),
            finding("REQ-007", "need help with the remaining content", "content", "UNCLEAR", "need help with the remaining content", "Which content needs help and who will prepare it?"),
        ],
        vague_expressions=[
            {
                "phrase": "modern",
                "related_finding_id": "REQ-005",
                "source_start": request.index("modern"),
                "source_end": request.index("modern") + len("modern"),
                "reason": "Modern is subjective and needs a visual reference.",
            }
        ],
        clarification_questions=[],
    )
    response = await AnalysisService(StaticProvider([draft])).analyze(request)
    by_id = {item.finding_id: item for item in response.findings}

    # Evidence Integrity: all accepted quotations still point to exact original spans.
    for item in response.findings:
        if item.status in {FindingStatus.CONFIRMED, FindingStatus.UNCLEAR}:
            assert request[item.source_start:item.source_end] == item.evidence_quote
            assert item.evidence_validated is True

    # Context-aware uncertainty: existing product-listing detail suppresses the catalogue omission.
    missing = [item for item in response.findings if item.status == FindingStatus.MISSING]
    missing_text = " ".join(item.requirement_description.casefold() for item in missing)
    assert "catalogue" not in missing_text and "product catalogue" not in missing_text
    assert any("payment" in item.requirement_description.casefold() for item in missing)
    assert any("delivery" in item.requirement_description.casefold() for item in missing)
    assert any("order" in item.requirement_description.casefold() for item in missing)
    assert all(item.evidence_quote is None for item in missing)

    # The checklist includes only explicit deliverables, and every question resolves an open item.
    for item in response.deliverables_checklist:
        assert by_id[item.source_finding_id].status == FindingStatus.CONFIRMED
        assert by_id[item.source_finding_id].category.value == "deliverables"
    for question in response.clarification_questions:
        assert by_id[question.related_finding_id].status in {FindingStatus.UNCLEAR, FindingStatus.MISSING}
        assert question.priority_score == sum(question.priority_factors.model_dump().values())
        assert question.reason_for_asking

    assert response.evidence_validation.validation_status == "PASSED"
    assert response.evidence_validation.quotations_checked == response.evidence_validation.quotations_passed
