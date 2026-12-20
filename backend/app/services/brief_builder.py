"""Build briefs and deliverables from validated findings only."""

from __future__ import annotations

from collections.abc import Iterable

from app.schemas.analysis import (
    BriefItem,
    BriefSection,
    ChecklistItem,
    GeneratedBrief,
    RequirementFinding,
)
from app.schemas.common import FindingStatus, RequirementCategory, SectionStatus


def _items(findings: Iterable[RequirementFinding]) -> list[BriefItem]:
    return [
        BriefItem(
            finding_id=item.finding_id,
            text=item.requirement_description,
            status=item.status,
            evidence_quote=item.evidence_quote,
        )
        for item in findings
    ]


def _confirmed_section(title: str, findings: list[RequirementFinding]) -> BriefSection:
    if not findings:
        return BriefSection(
            title=title,
            status=SectionStatus.TO_BE_CONFIRMED,
            items=[],
            note="To be confirmed.",
        )
    return BriefSection(title=title, status=SectionStatus.CONFIRMED, items=_items(findings), note=None)


def build_brief(findings: list[RequirementFinding]) -> GeneratedBrief:
    confirmed = [item for item in findings if item.status == FindingStatus.CONFIRMED]
    unresolved = [item for item in findings if item.status in (FindingStatus.UNCLEAR, FindingStatus.MISSING)]

    def by_category(category: RequirementCategory) -> list[RequirementFinding]:
        return [item for item in confirmed if item.category == category]

    overview_findings = by_category(RequirementCategory.DELIVERABLES)
    if not overview_findings:
        overview_findings = by_category(RequirementCategory.FEATURES)

    unresolved_section = BriefSection(
        title="Unresolved decisions",
        status=SectionStatus.UNRESOLVED if unresolved else SectionStatus.NONE,
        items=_items(unresolved),
        note=None if unresolved else "No unresolved decisions were identified in this analysis.",
    )

    return GeneratedBrief(
        project_overview=_confirmed_section("Project overview", overview_findings),
        confirmed_deliverables=_confirmed_section("Confirmed deliverables", by_category(RequirementCategory.DELIVERABLES)),
        confirmed_features=_confirmed_section("Confirmed features", by_category(RequirementCategory.FEATURES)),
        confirmed_design=_confirmed_section("Confirmed design", by_category(RequirementCategory.DESIGN)),
        confirmed_content=_confirmed_section("Confirmed content", by_category(RequirementCategory.CONTENT)),
        confirmed_dates=_confirmed_section("Confirmed dates and deadlines", by_category(RequirementCategory.DATES_DEADLINES)),
        confirmed_responsibilities=_confirmed_section("Confirmed responsibilities", by_category(RequirementCategory.RESPONSIBILITIES)),
        confirmed_constraints=_confirmed_section("Confirmed constraints", by_category(RequirementCategory.CONSTRAINTS)),
        acceptance_criteria=_confirmed_section("Acceptance criteria", by_category(RequirementCategory.ACCEPTANCE_CRITERIA)),
        unresolved_decisions=unresolved_section,
    )


def build_checklist(findings: list[RequirementFinding]) -> list[ChecklistItem]:
    """Only findings explicitly categorised as confirmed deliverables become checklist items."""
    deliverables = [
        item for item in findings
        if item.status == FindingStatus.CONFIRMED
        and item.category == RequirementCategory.DELIVERABLES
        and item.evidence_quote is not None
    ]
    return [
        ChecklistItem(
            item_id=f"DEL-{index:03d}",
            deliverable_text=item.requirement_description,
            source_finding_id=item.finding_id,
            source_quote=item.evidence_quote or "",
            completed=False,
        )
        for index, item in enumerate(deliverables, start=1)
    ]
