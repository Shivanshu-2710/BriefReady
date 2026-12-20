
"""Build traceable questions with transparent, deterministic impact priorities."""

from __future__ import annotations

from app.schemas.analysis import (
    ClarificationQuestion,
    PriorityFactors,
    RequirementFinding,
)
from app.schemas.common import FindingStatus, QuestionPriority, RequirementCategory


# Scores are deliberately small and explainable: 0 = no identified impact, 3 = high.
# They are product rules, not AI confidence estimates.
_CATEGORY_IMPACTS: dict[RequirementCategory, tuple[int, int, int, int]] = {
    RequirementCategory.DELIVERABLES: (3, 3, 2, 1),
    RequirementCategory.FEATURES: (3, 3, 2, 1),
    RequirementCategory.DESIGN: (2, 2, 2, 1),
    RequirementCategory.CONTENT: (2, 2, 2, 2),
    RequirementCategory.DATES_DEADLINES: (1, 2, 3, 2),
    RequirementCategory.RESPONSIBILITIES: (1, 2, 2, 3),
    RequirementCategory.CONSTRAINTS: (3, 3, 3, 2),
    RequirementCategory.ACCEPTANCE_CRITERIA: (2, 2, 2, 1),
}

_CATEGORY_QUESTIONS: dict[RequirementCategory, str] = {
    RequirementCategory.DELIVERABLES: "Which specific deliverables should be included?",
    RequirementCategory.FEATURES: "What should this feature do, and when should it happen?",
    RequirementCategory.DESIGN: "What specific design requirements should this follow?",
    RequirementCategory.CONTENT: "What content should be included, and who will provide it?",
    RequirementCategory.DATES_DEADLINES: "What exact date should we plan around?",
    RequirementCategory.RESPONSIBILITIES: "Who will provide or approve the information needed for this work?",
    RequirementCategory.CONSTRAINTS: "Are there any limits or requirements we should account for?",
    RequirementCategory.ACCEPTANCE_CRITERIA: "What must be true for you to consider this work complete?",
}


def priority_for(
    finding: RequirementFinding,
) -> tuple[QuestionPriority, int, PriorityFactors, str]:
    scope, estimation, delivery, dependencies = _CATEGORY_IMPACTS[finding.category]
    factors = PriorityFactors(
        scope_impact=scope,
        estimation_impact=estimation,
        delivery_impact=delivery,
        dependency_impact=dependencies,
    )
    score = scope + estimation + delivery + dependencies

    # Explicit rule: core scope + estimate impact is critical; severe delivery or
    # constraint blockers are also critical. Other decisions are ordered by total impact.
    if (scope == 3 and estimation == 3) or (
        finding.category == RequirementCategory.DATES_DEADLINES
        and delivery == 3 and dependencies >= 2
    ) or (
        finding.category == RequirementCategory.CONSTRAINTS and score >= 10
    ):
        priority = QuestionPriority.CRITICAL
    elif score >= 7:
        priority = QuestionPriority.HIGH
    else:
        priority = QuestionPriority.NORMAL

    reason = (
        f"Priority is {priority.value.lower()} because the decision has "
        f"scope impact {scope}/3, estimation impact {estimation}/3, "
        f"delivery impact {delivery}/3 and dependency impact {dependencies}/3 "
        f"(total {score}/12). {finding.relevance_reason}"
    )
    return priority, score, factors, reason


def _question_for(finding: RequirementFinding, overrides: dict[str, str]) -> str:
    override = overrides.get(finding.finding_id)
    if override:
        return override

    source_text = " ".join([
        finding.requirement_description,
        finding.evidence_quote or "",
        finding.explanation,
        finding.unanswered_decision or "",
    ]).casefold()

    # Ask only for missing budget details.
    if (
        finding.category == RequirementCategory.CONSTRAINTS
        and any(word in source_text for word in ("budget", "cost", "price"))
    ):
        return (
            "Which currency is the approximate amount in, "
            "and how much flexibility do you have around this budget?"
        )

    # Match design questions to the actual unresolved design decision.
    if finding.category == RequirementCategory.DESIGN:
        if any(term in source_text for term in (
            "mobile", "desktop", "responsive", "work well",
            "performance", "browser", "breakpoint", "device compatibility",
        )):
            return (
                "Do you have any preferred visual references, colour palettes, "
                "typography, or example websites that communicate the clean and modern style you want?"
            )

        if any(term in source_text for term in (
            "modern", "style", "visual", "reference",
            "appearance", "look and feel", "minimalist",
        )):
            return (
                "Could you share a visual reference or describe the "
                "style you have in mind?"
            )

    # Prefer a specific unresolved decision supplied by the finding.
    decision = (finding.unanswered_decision or "").strip()
    if len(decision) >= 12:
        if decision.endswith("?"):
            return decision
        return decision.rstrip(".! ") + "?"
    return _CATEGORY_QUESTIONS[finding.category]


def build_questions(
    findings: list[RequirementFinding],
    question_overrides: dict[str, str] | None = None,
) -> list[ClarificationQuestion]:
    """Create one client-facing question for every unresolved finding.

    AI-drafted questions are not copied through: deterministic wording avoids
    introducing technologies, features or assumptions absent from the source.
    Contextual Missing rules may supply a specific, pre-reviewed question override.
    """
    overrides = question_overrides or {}
    unresolved = [
        finding for finding in findings
        if finding.status in (FindingStatus.UNCLEAR, FindingStatus.MISSING)
    ]

    ranked: list[
        tuple[int, int, str, RequirementFinding, str, QuestionPriority,
              int, PriorityFactors, str]
    ] = []

    for finding in unresolved:
        priority, score, factors, reason = priority_for(finding)
        ranked.append((
            {
                QuestionPriority.CRITICAL: 0,
                QuestionPriority.HIGH: 1,
                QuestionPriority.NORMAL: 2,
            }[priority],
            -score,
            finding.finding_id,
            finding,
            _question_for(finding, overrides),
            priority,
            score,
            factors,
            reason,
        ))

    ranked.sort(key=lambda item: (item[0], item[1], item[2]))

    return [
        ClarificationQuestion(
            question_id=f"Q-{index:03d}",
            related_finding_id=finding.finding_id,
            question_text=question_text,
            priority=priority,
            priority_score=score,
            priority_factors=factors,
            reason_for_asking=reason,
        )
        for index, (
            _, _, _, finding, question_text, priority, score, factors, reason
        ) in enumerate(ranked, start=1)
    ]
