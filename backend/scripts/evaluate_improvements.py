"""Evaluate BriefReady's deterministic quality contracts on synthetic fixtures.

This script uses a fake AI provider, not a live model API. Its results measure the
current deterministic rules against the included manually annotated synthetic set;
they do not estimate general semantic accuracy or user outcomes.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.errors import DraftValidationError
from app.schemas.ai import AIAnalysisDraft
from app.schemas.common import FindingStatus
from app.services.analysis_service import AnalysisService
from app.services.contextual_analysis import detect_contextual_missing_decisions
from app.services.evidence_validator import validate_evidence_span
from app.services.question_builder import _CATEGORY_QUESTIONS

FIXTURE = BACKEND_ROOT / "tests" / "fixtures" / "contextual_missing_eval.json"


class StaticProvider:
    def __init__(self, draft: AIAnalysisDraft) -> None:
        self.draft = draft

    async def extract(self, request_text: str, repair_feedback: str | None = None) -> AIAnalysisDraft:
        return self.draft

    async def aclose(self) -> None:
        return None


def empty_draft() -> AIAnalysisDraft:
    return AIAnalysisDraft(findings=[], vague_expressions=[], clarification_questions=[])


def example_draft(request: str) -> AIAnalysisDraft:
    deliverable = "three-page website"
    modern_context = "modern design"
    modern = "modern"
    asap = "ASAP"
    start_deliverable = request.index(deliverable)
    start_modern_context = request.index(modern_context)
    start_modern = request.index(modern)
    start_asap = request.index(asap)
    return AIAnalysisDraft(
        findings=[
            {
                "finding_id": "REQ-001",
                "requirement_description": "A three-page website is requested.",
                "category": "deliverables",
                "status": "CONFIRMED",
                "evidence_quote": deliverable,
                "source_start": start_deliverable,
                "source_end": start_deliverable + len(deliverable),
                "explanation": "The requested website and page count are explicit.",
                "unanswered_decision": None,
                "relevance_reason": "The website page count defines the deliverable scope.",
            },
            {
                "finding_id": "REQ-002",
                "requirement_description": "A modern design is requested.",
                "category": "design",
                "status": "UNCLEAR",
                "evidence_quote": modern_context,
                "source_start": start_modern_context,
                "source_end": start_modern_context + len(modern_context),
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
                "source_start": start_asap,
                "source_end": start_asap + len(asap),
                "explanation": "ASAP does not identify a calendar date.",
                "unanswered_decision": "The exact delivery date.",
                "relevance_reason": "A delivery date is needed to plan the website work.",
            },
        ],
        vague_expressions=[
            {
                "phrase": modern,
                "related_finding_id": "REQ-002",
                "source_start": start_modern,
                "source_end": start_modern + len(modern),
                "reason": "Modern is a subjective design term.",
            }
        ],
        clarification_questions=[],
    )


def main() -> None:
    cases = json.loads(FIXTURE.read_text(encoding="utf-8"))
    tp = fp = fn = 0
    predicted_missing = 0
    evaluated_missing = 0
    accepted_quotes = 0
    quote_failures = 0
    missing_null_passed = 0
    missing_null_failed = 0
    valid_question_refs = 0
    invalid_question_refs = 0
    supported_questions = 0
    unsupported_questions = 0
    valid_checklist_refs = 0
    invalid_checklist_refs = 0
    priority_consistent = 0
    priority_inconsistent = 0

    async def run() -> None:
        nonlocal tp, fp, fn, predicted_missing, evaluated_missing
        nonlocal accepted_quotes, quote_failures, missing_null_passed, missing_null_failed
        nonlocal valid_question_refs, invalid_question_refs, supported_questions, unsupported_questions
        nonlocal valid_checklist_refs, invalid_checklist_refs, priority_consistent, priority_inconsistent

        for case in cases:
            request = case["request"]
            expected = set(case["expected_missing"])
            predictions = detect_contextual_missing_decisions(request)
            predicted = {item.key for item in predictions}
            tp += len(predicted & expected)
            fp += len(predicted - expected)
            fn += len(expected - predicted)
            predicted_missing += len(predicted)

            response = await AnalysisService(StaticProvider(empty_draft())).analyze(request)
            finding_by_id = {item.finding_id: item for item in response.findings}
            for finding in response.findings:
                if finding.status == FindingStatus.MISSING:
                    evaluated_missing += 1
                    if finding.evidence_quote is None and finding.source_start is None and finding.source_end is None and finding.unanswered_decision:
                        missing_null_passed += 1
                    else:
                        missing_null_failed += 1
                else:
                    citations = [(finding.evidence_quote, finding.source_start, finding.source_end)]
                    citations.extend((item.quote, item.source_start, item.source_end) for item in finding.additional_evidence)
                    for quote, start, end in citations:
                        try:
                            validate_evidence_span(request, quote, start, end)
                            accepted_quotes += 1
                        except DraftValidationError:
                            quote_failures += 1

            allowed_questions = set(_CATEGORY_QUESTIONS.values()) | {
                item.client_question for item in predictions
            }
            for question in response.clarification_questions:
                source = finding_by_id.get(question.related_finding_id)
                if source and source.status in (FindingStatus.UNCLEAR, FindingStatus.MISSING):
                    valid_question_refs += 1
                else:
                    invalid_question_refs += 1
                if question.question_text in allowed_questions:
                    supported_questions += 1
                else:
                    unsupported_questions += 1
                if question.priority_score == sum(question.priority_factors.model_dump().values()):
                    priority_consistent += 1
                else:
                    priority_inconsistent += 1

        sample = "Build a three-page website with a modern design. Deliver ASAP."
        response = await AnalysisService(StaticProvider(example_draft(sample))).analyze(sample)
        finding_by_id = {item.finding_id: item for item in response.findings}
        for finding in response.findings:
            if finding.status == FindingStatus.MISSING:
                evaluated_missing += 1
                if finding.evidence_quote is None and finding.source_start is None and finding.source_end is None and finding.unanswered_decision:
                    missing_null_passed += 1
                else:
                    missing_null_failed += 1
            else:
                citations = [(finding.evidence_quote, finding.source_start, finding.source_end)]
                citations.extend((item.quote, item.source_start, item.source_end) for item in finding.additional_evidence)
                for quote, start, end in citations:
                    try:
                        validate_evidence_span(sample, quote, start, end)
                        accepted_quotes += 1
                    except DraftValidationError:
                        quote_failures += 1

        allowed_questions = set(_CATEGORY_QUESTIONS.values()) | {
            item.client_question for item in detect_contextual_missing_decisions(sample)
        }
        for question in response.clarification_questions:
            source = finding_by_id.get(question.related_finding_id)
            if source and source.status in (FindingStatus.UNCLEAR, FindingStatus.MISSING):
                valid_question_refs += 1
            else:
                invalid_question_refs += 1
            if question.question_text in allowed_questions:
                supported_questions += 1
            else:
                unsupported_questions += 1
            if question.priority_score == sum(question.priority_factors.model_dump().values()):
                priority_consistent += 1
            else:
                priority_inconsistent += 1

        for item in response.deliverables_checklist:
            source = finding_by_id.get(item.source_finding_id)
            if (
                source
                and source.status == FindingStatus.CONFIRMED
                and source.category.value == "deliverables"
                and source.evidence_quote == item.source_quote
                and source.requirement_description == item.deliverable_text
            ):
                valid_checklist_refs += 1
            else:
                invalid_checklist_refs += 1

        # A second integrated case exercises more than one confirmed deliverable.
        multi_request = (
            "Build a website, admin dashboard, and reporting module. "
            "Pages are Home, About, and Contact. We will provide the copy and images. "
            "Use a modern design."
        )
        multi_evidence = ["website", "admin dashboard", "reporting module", "modern design"]
        multi_descriptions = [
            "A website is requested.",
            "An admin dashboard is requested.",
            "A reporting module is requested.",
            "A modern design is requested.",
        ]
        multi_categories = ["deliverables", "deliverables", "deliverables", "design"]
        multi_statuses = ["CONFIRMED", "CONFIRMED", "CONFIRMED", "UNCLEAR"]
        multi_findings = []
        for index, (quote, description, category, status) in enumerate(
            zip(multi_evidence, multi_descriptions, multi_categories, multi_statuses, strict=True), start=1
        ):
            start = multi_request.index(quote)
            multi_findings.append({
                "finding_id": f"MULTI-{index:03d}",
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
        modern_start = multi_request.index("modern")
        multi_draft = AIAnalysisDraft(
            findings=multi_findings,
            vague_expressions=[{
                "phrase": "modern",
                "related_finding_id": "MULTI-004",
                "source_start": modern_start,
                "source_end": modern_start + len("modern"),
                "reason": "Modern is a subjective visual description.",
            }],
            clarification_questions=[],
        )
        multi_response = await AnalysisService(StaticProvider(multi_draft)).analyze(multi_request)
        multi_by_id = {item.finding_id: item for item in multi_response.findings}
        for finding in multi_response.findings:
            if finding.status == FindingStatus.MISSING:
                evaluated_missing += 1
                if finding.evidence_quote is None and finding.source_start is None and finding.source_end is None and finding.unanswered_decision:
                    missing_null_passed += 1
                else:
                    missing_null_failed += 1
            else:
                citations = [(finding.evidence_quote, finding.source_start, finding.source_end)]
                citations.extend((item.quote, item.source_start, item.source_end) for item in finding.additional_evidence)
                for quote, start, end in citations:
                    try:
                        validate_evidence_span(multi_request, quote, start, end)
                        accepted_quotes += 1
                    except DraftValidationError:
                        quote_failures += 1
        for question in multi_response.clarification_questions:
            source = multi_by_id.get(question.related_finding_id)
            if source and source.status in (FindingStatus.UNCLEAR, FindingStatus.MISSING):
                valid_question_refs += 1
            else:
                invalid_question_refs += 1
            if question.question_text in _CATEGORY_QUESTIONS.values():
                supported_questions += 1
            else:
                unsupported_questions += 1
            if question.priority_score == sum(question.priority_factors.model_dump().values()):
                priority_consistent += 1
            else:
                priority_inconsistent += 1
        for item in multi_response.deliverables_checklist:
            source = multi_by_id.get(item.source_finding_id)
            if (
                source
                and source.status == FindingStatus.CONFIRMED
                and source.category.value == "deliverables"
                and source.evidence_quote == item.source_quote
                and source.requirement_description == item.deliverable_text
            ):
                valid_checklist_refs += 1
            else:
                invalid_checklist_refs += 1

    asyncio.run(run())
    precision = tp / predicted_missing if predicted_missing else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0

    # Verify the negative evidence path explicitly.
    invented_quote_rejected = False
    invalid_span_rejected = False
    try:
        validate_evidence_span("Build a website.", "Build an app", 0, 14)
    except DraftValidationError:
        invented_quote_rejected = True
    try:
        validate_evidence_span("Build a website.", "website", 10, 17)
    except DraftValidationError:
        invalid_span_rejected = True

    report = {
        "evaluation_scope": "20 manually annotated synthetic requests plus two integrated source-grounded examples; fake AI provider only",
        "missing_detection": {
            "request_cases": len(cases),
            "predicted_missing": predicted_missing,
            "true_positive": tp,
            "false_positive": fp,
            "false_negative": fn,
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "precision_target": 0.90,
            "target_met_on_this_curated_set": precision >= 0.90,
        },
        "evidence_integrity": {
            "accepted_quotation_spans_checked": accepted_quotes,
            "accepted_quotation_spans_matching_source": accepted_quotes - quote_failures,
            "source_span_match_rate": round((accepted_quotes - quote_failures) / accepted_quotes, 4) if accepted_quotes else 1.0,
            "invalid_quotation_or_span_cases": 2,
            "invented_quotation_rejected": invented_quote_rejected,
            "invalid_source_position_rejected": invalid_span_rejected,
            "missing_findings_checked": evaluated_missing,
            "missing_findings_with_null_evidence_and_decision": missing_null_passed,
            "missing_evidence_failures": missing_null_failed,
        },
        "question_system": {
            "question_references_checked": valid_question_refs + invalid_question_refs,
            "valid_unresolved_finding_references": valid_question_refs,
            "invalid_references": invalid_question_refs,
            "questions_matching_approved_templates": supported_questions,
            "unsupported_question_phrasings": unsupported_questions,
            "priority_scores_consistent": priority_consistent,
            "priority_score_inconsistencies": priority_inconsistent,
        },
        "checklist": {
            "checklist_references_checked": valid_checklist_refs + invalid_checklist_refs,
            "valid_confirmed_deliverable_references": valid_checklist_refs,
            "invalid_references": invalid_checklist_refs,
        },
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
