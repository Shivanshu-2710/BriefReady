"""Validate references and deterministic rules in generated BriefReady output."""

from __future__ import annotations

from app.core.errors import DraftValidationError
from app.schemas.analysis import (
    BriefSection,
    ClarificationQuestion,
    ChecklistItem,
    GeneratedBrief,
    RequirementFinding,
)
from app.schemas.common import FindingStatus, QuestionPriority, RequirementCategory, SectionStatus
from app.services.question_builder import priority_for


def validate_generated_outputs(
    findings: list[RequirementFinding],
    brief: GeneratedBrief,
    checklist: list[ChecklistItem],
    questions: list[ClarificationQuestion],
) -> None:
    """Reject broken provenance, checklist, or question-priority relationships."""
    by_id = {finding.finding_id: finding for finding in findings}
    if len(by_id) != len(findings):
        raise DraftValidationError("Generated findings contain duplicate IDs.")

    for section_name in GeneratedBrief.model_fields:
        section: BriefSection = getattr(brief, section_name)
        if section_name == "unresolved_decisions":
            expected_section_status = SectionStatus.UNRESOLVED if section.items else SectionStatus.NONE
        else:
            expected_section_status = SectionStatus.CONFIRMED if section.items else SectionStatus.TO_BE_CONFIRMED
        if section.status != expected_section_status:
            raise DraftValidationError("A brief section has a status inconsistent with its contents.")

        for item in section.items:
            source = by_id.get(item.finding_id)
            if source is None:
                raise DraftValidationError("A brief item references a nonexistent finding.")
            if (
                item.status != source.status
                or item.evidence_quote != source.evidence_quote
                or item.text != source.requirement_description
            ):
                raise DraftValidationError("A brief item does not preserve its source finding text, status, and evidence.")
            if section_name != "unresolved_decisions" and source.status != FindingStatus.CONFIRMED:
                raise DraftValidationError("A confirmed brief section contains an unresolved finding.")
            if section_name == "unresolved_decisions" and source.status == FindingStatus.CONFIRMED:
                raise DraftValidationError("The unresolved brief section contains a confirmed finding.")

    checklist_ids: set[str] = set()
    checklist_sources: set[str] = set()
    for item in checklist:
        if item.item_id in checklist_ids:
            raise DraftValidationError("Generated checklist contains duplicate item IDs.")
        if item.source_finding_id in checklist_sources:
            raise DraftValidationError("A confirmed deliverable appears more than once in the checklist.")
        checklist_ids.add(item.item_id)
        checklist_sources.add(item.source_finding_id)

        source = by_id.get(item.source_finding_id)
        if source is None:
            raise DraftValidationError("A deliverables checklist item references a nonexistent finding.")
        if source.status != FindingStatus.CONFIRMED or source.category != RequirementCategory.DELIVERABLES:
            raise DraftValidationError("A checklist item must reference a confirmed deliverable finding.")
        if source.evidence_quote != item.source_quote or source.requirement_description != item.deliverable_text:
            raise DraftValidationError("A checklist item does not preserve its source deliverable text and quotation.")

    question_ids: set[str] = set()
    question_sources: set[str] = set()
    for question in questions:
        if question.question_id in question_ids:
            raise DraftValidationError("Generated questions contain duplicate IDs.")
        if question.related_finding_id in question_sources:
            raise DraftValidationError("An unresolved finding has duplicate clarification questions.")
        if not question.question_text.strip() or not question.reason_for_asking.strip():
            raise DraftValidationError("A clarification question and its reason must not be empty.")
        question_ids.add(question.question_id)
        question_sources.add(question.related_finding_id)

        source = by_id.get(question.related_finding_id)
        if source is None:
            raise DraftValidationError("A clarification question references a nonexistent finding.")
        if source.status not in (FindingStatus.UNCLEAR, FindingStatus.MISSING):
            raise DraftValidationError("A clarification question must reference an unresolved finding.")

        expected_priority, expected_score, expected_factors, _ = priority_for(source)
        if (
            question.priority != expected_priority
            or question.priority_score != expected_score
            or question.priority_factors != expected_factors
        ):
            raise DraftValidationError("A clarification question does not match the deterministic priority rules.")

    unresolved_ids = {
        finding.finding_id
        for finding in findings
        if finding.status in (FindingStatus.UNCLEAR, FindingStatus.MISSING)
    }
    if question_sources != unresolved_ids:
        raise DraftValidationError("Every unresolved finding must have exactly one traceable clarification question.")
