from __future__ import annotations

import pytest

from app.core.errors import DraftValidationError
from app.schemas.ai import AIAnalysisDraft
from app.services.evidence_validator import validate_draft
from tests.factories import sample_draft


def test_valid_evidence_and_missing_null_evidence_pass() -> None:
    request = "Build a five-page website with modern design ASAP."
    draft = sample_draft(request)
    validate_draft(request, draft)


def test_mismatched_quote_is_rejected() -> None:
    request = "Build a five-page website with modern design ASAP."
    draft = sample_draft(request)
    draft.findings[0].evidence_quote = "five pages"
    with pytest.raises(DraftValidationError, match="does not exactly match"):
        validate_draft(request, draft)


def test_out_of_range_span_is_rejected() -> None:
    request = "Build a five-page website with modern design ASAP."
    draft = sample_draft(request)
    draft.findings[0].source_end = len(request) + 5
    with pytest.raises(DraftValidationError, match="invalid character positions"):
        validate_draft(request, draft)


def test_confirmed_claim_with_unsupported_feature_is_rejected() -> None:
    request = "Build a five-page website."
    draft = sample_draft(request.replace(".", " with modern design ASAP."))
    draft.findings[0].requirement_description = "A five-page website with payment processing is required."
    with pytest.raises(DraftValidationError, match="meaningful terms not supported"):
        validate_draft(request.replace(".", " with modern design ASAP."), draft)


def test_missing_finding_cannot_contain_a_quote() -> None:
    request = "Build a five-page website with modern design ASAP."
    draft = sample_draft(request)
    draft.findings[3].evidence_quote = "website"
    with pytest.raises(DraftValidationError, match="missing finding must not contain"):
        validate_draft(request, draft)


def test_unclear_finding_requires_a_decision() -> None:
    request = "Build a five-page website with modern design ASAP."
    draft = sample_draft(request)
    draft.findings[1].unanswered_decision = None
    with pytest.raises(DraftValidationError, match="unclear finding must identify"):
        validate_draft(request, draft)


def test_vague_expression_must_match_original_text() -> None:
    request = "Build a five-page website with modern design ASAP."
    draft = sample_draft(request)
    draft.vague_expressions[0].phrase = "premium"
    with pytest.raises(DraftValidationError, match="vague expression does not exactly match"):
        validate_draft(request, draft)



def test_unrequested_login_feature_is_not_added_as_missing() -> None:
    request = "Build a five-page website with modern design ASAP."
    draft = sample_draft(request)
    draft.findings[3].requirement_description = "Login functionality has not been specified."
    draft.findings[3].unanswered_decision = "Whether login functionality is needed."
    with pytest.raises(DraftValidationError, match="optional feature not grounded"):
        validate_draft(request, draft)


def test_missing_decision_must_be_anchored_to_request_context() -> None:
    request = "Build a five-page website with modern design ASAP."
    draft = sample_draft(request)
    draft.findings[3].relevance_reason = "This helps define the project properly."
    with pytest.raises(DraftValidationError, match="not anchored to the request context"):
        validate_draft(request, draft)


def test_unicode_offsets_are_python_character_offsets() -> None:
    request = "Build a café website."
    phrase = "café website"
    start = request.index(phrase)
    draft = AIAnalysisDraft(
        findings=[
            {
                "finding_id": "REQ-001",
                "requirement_description": "A café website is requested.",
                "category": "deliverables",
                "status": "CONFIRMED",
                "evidence_quote": phrase,
                "source_start": start,
                "source_end": start + len(phrase),
                "explanation": "The client explicitly requested a café website.",
                "unanswered_decision": None,
                "relevance_reason": "The website is the requested deliverable.",
            }
        ],
        vague_expressions=[],
        clarification_questions=[],
    )
    validate_draft(request, draft)



def test_unclear_description_cannot_add_a_feature_not_in_its_quote() -> None:
    request = "Build a five-page website with modern design ASAP."
    draft = sample_draft(request)
    draft.findings[1].requirement_description = "Modern design with animated transitions"
    with pytest.raises(DraftValidationError, match="meaningful terms not supported"):
        validate_draft(request, draft)



def test_vague_expression_must_be_part_of_related_finding_quote() -> None:
    request = "Build a five-page website with modern design ASAP."
    draft = sample_draft(request)
    draft.vague_expressions[0].phrase = "ASAP"
    deadline_start = request.index("ASAP")
    draft.vague_expressions[0].source_start = deadline_start
    draft.vague_expressions[0].source_end = deadline_start + len("ASAP")
    with pytest.raises(DraftValidationError, match="not contained in its related finding evidence"):
        validate_draft(request, draft)


def test_ai_structured_output_schema_is_closed_and_all_fields_are_required() -> None:
    schema = AIAnalysisDraft.model_json_schema()
    assert schema["type"] == "object"
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])
    for definition in schema.get("$defs", {}).values():
        if definition.get("type") == "object":
            assert definition.get("additionalProperties") is False
            assert set(definition.get("required", [])) == set(definition.get("properties", {}))


def test_negated_source_cannot_be_rewritten_as_a_positive_confirmed_claim() -> None:
    request = "The website does not require login."
    start = request.index("login")
    draft = AIAnalysisDraft(
        findings=[{
            "finding_id": "REQ-001",
            "requirement_description": "Login is required.",
            "category": "features",
            "status": "CONFIRMED",
            "evidence_quote": "does not require login",
            "source_start": request.index("does not require login"),
            "source_end": len(request) - 1,
            "explanation": "The quote mentions login.",
            "unanswered_decision": None,
            "relevance_reason": "The login decision affects the website scope.",
        }],
        vague_expressions=[],
        clarification_questions=[],
    )
    with pytest.raises(DraftValidationError, match="negation"):
        validate_draft(request, draft)


def test_quote_at_valid_span_is_accepted_and_invalid_span_is_rejected() -> None:
    from app.services.evidence_validator import validate_evidence_span

    source = "Build a café website."
    phrase = "café website"
    start = source.index(phrase)
    validate_evidence_span(source, phrase, start, start + len(phrase))
    with pytest.raises(DraftValidationError, match="does not exactly match"):
        validate_evidence_span(source, phrase, start + 1, start + 1 + len(phrase))
