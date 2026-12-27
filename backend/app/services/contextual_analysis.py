
"""Conservative, context-aware missing-decision and contradiction detection.

This module deliberately uses small, explainable rules for common project profiles.
It does not infer optional functionality such as login or payments for unrelated projects.
The rules are a first-pass scope aid, not a complete requirements ontology.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.schemas.common import RequirementCategory


@dataclass(frozen=True, slots=True)
class MissingDecisionCandidate:
    key: str
    category: RequirementCategory
    requirement_description: str
    unanswered_decision: str
    explanation: str
    relevance_reason: str
    client_question: str


@dataclass(frozen=True, slots=True)
class SourceEvidence:
    quote: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class RequirementConflict:
    key: str
    category: RequirementCategory
    description: str
    evidence: tuple[SourceEvidence, ...]
    explanation: str
    unanswered_decision: str
    relevance_reason: str


@dataclass(frozen=True, slots=True)
class RequirementDependency:
    key: str
    dependent: str
    prerequisite: str
    evidence: SourceEvidence
    explanation: str


_NUMBER_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20,
}
_NUMBER_PATTERN = "|".join([r"\d+", *_NUMBER_WORDS.keys()])
_PAGE_COUNT_RE = re.compile(
    rf"\b(?P<number>{_NUMBER_PATTERN})\s*(?:-\s*)?pages?\b",
    re.IGNORECASE,
)
_PAGE_TARGET_RE = re.compile(
    r"\b(?P<target>landing\s+page|web\s+application|web\s+site|website|webpage|microsite|brochure|catalog(?:ue)?|blog|portal|site)\b",
    re.IGNORECASE,
)
_RELATIVE_DEADLINE_RE = re.compile(
    r"\b(?:ASAP|as soon as possible|quickly|soon|immediately|right away|at the earliest|shortly|urgently)\b",
    re.IGNORECASE,
)

# These patterns intentionally require explicit dependency language.
# They do not infer dependencies from two features merely appearing together.
_DEPENDENCY_PATTERNS = (
    # "X depends on Y" / "X relies on Y".
    re.compile(
        r"(?P<dependent>[^,;.!?\n]{2,100}?)\s+"
        r"(?:depends on|is dependent on|relies on)\s+"
        r"(?P<prerequisite>[^,;.!?\n]{2,120})",
        re.IGNORECASE,
    ),
    # "X can only be completed after Y".
    re.compile(
        r"(?P<dependent>[^,;.!?\n]{2,100}?)\s+"
        r"(?:can only be completed|can only work|can only launch|"
        r"can only go live|must be completed|should be completed)\s+"
        r"after\s+(?P<prerequisite>[^,;.!?\n]{2,120})",
        re.IGNORECASE,
    ),
    # "Y must be ready before X".
    re.compile(
        r"(?P<prerequisite>[^,;.!?\n]{2,120}?)\s+"
        r"must be\s+(?:ready|completed|available|finished|approved|delivered)\s+"
        r"before\s+(?P<dependent>[^,;.!?\n]{2,100})",
        re.IGNORECASE,
    ),
    # "X will start only after Y".
    re.compile(
        r"(?P<dependent>[^,;.!?\n]{2,100}?)\s+"
        r"(?:will|should|must)\s+"
        r"(?:start|begin|launch|go live|be delivered|be completed)\s+"
        r"only after\s+(?P<prerequisite>[^,;.!?\n]{2,120})",
        re.IGNORECASE,
    ),
    # "X must be tested before Y is launched".
    # Capture the prerequisite subject and action separately.
    re.compile(
        r"(?P<prerequisite>[^,;.!?\n]{2,100}?)\s+"
        r"(?:must|should|needs to|has to)\s+be\s+"
        r"(?P<prerequisite_action>tested|verified|validated|approved|reviewed|signed\s+off)\s+"
        r"before\s+"
        r"(?:the\s+)?(?P<dependent>[^,;.!?\n]{2,80}?)\s+"
        r"(?:is|will be|should be|must be)\s+"
        r"(?P<milestone>launched|started|completed|delivered|released|"
        r"deployed|published|approved|finished)",
        re.IGNORECASE,
    ),
)

_MILESTONE_LABELS = {
    "launched": "launch",
    "started": "start",
    "completed": "completion",
    "delivered": "delivery",
    "released": "release",
    "deployed": "deployment",
    "published": "publication",
    "approved": "approval",
    "finished": "completion",
}

_PREREQUISITE_ACTION_LABELS = {
    "tested": "testing",
    "verified": "verification",
    "validated": "validation",
    "approved": "approval",
    "reviewed": "review",
    "signed off": "sign-off",
}


def _has(text: str, patterns: tuple[str, ...] | str) -> bool:
    if isinstance(patterns, str):
        patterns = (patterns,)
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in patterns)


def _candidate(
    key: str,
    category: RequirementCategory,
    description: str,
    decision: str,
    explanation: str,
    relevance: str,
    question: str,
) -> MissingDecisionCandidate:
    return MissingDecisionCandidate(
        key=key,
        category=category,
        requirement_description=description,
        unanswered_decision=decision,
        explanation=explanation,
        relevance_reason=relevance,
        client_question=question,
    )


def detect_contextual_missing_decisions(request_text: str) -> list[MissingDecisionCandidate]:
    """Return only omissions triggered by a relevant project context and absent from input."""
    text = request_text.casefold()
    results: list[MissingDecisionCandidate] = []

    ecommerce = _has(text, (
        r"\be[\s-]?commerce\b", r"\becommerce\b", r"\bonline\s+(?:store|shop)\b",
        r"\b(?:sell|selling)\s+(?:products|goods|items)\b", r"\bproduct\s+(?:store|shop)\b",
    ))
    portfolio = _has(text, (r"\bportfolio\b", r"\bpersonal\s+showcase\b"))
    landing_page = _has(text, (r"\blanding\s+page\b"))
    mobile_app = _has(text, (
        r"\bmobile\s+app(?:lication)?\b", r"\bandroid\s+app\b", r"\bios\s+app\b",
        r"\bapp\s+for\s+(?:tracking|managing|booking|recording)\b",
    ))
    website = _has(text, (r"\bwebsite\b", r"\bweb\s+site\b", r"\bwebpage\b", r"\bweb\s+application\b"))

    if ecommerce:
        ecommerce_rules = [
            (
                "product_catalogue",
                not _has(text, (r"\bproducts?\b", r"\bcatalog(?:ue)?\b", r"\bsku\b", r"\binventory\b", r"\bcollections?\b")),
                RequirementCategory.DELIVERABLES,
                "The product catalogue scope is not specified.",
                "Which products, product groups and catalogue details should be included?",
                "The store needs a defined product range to establish catalogue scope and estimate content work.",
                "Which products or product groups should the online store include?",
            ),
            (
                "payment_arrangements",
                not _has(text, (r"\bpayments?\b", r"\bpay(?:ment)?\b", r"\bcheckout\b", r"\bbilling\b", r"\bcash\s+on\s+delivery\b", r"\bcod\b", r"\bno\s+online\s+payment\b")),
                RequirementCategory.FEATURES,
                "Payment arrangements are not specified.",
                "Which payment methods, if any, should the store support?",
                "An e-commerce purchase flow needs an agreed payment approach or an explicit decision that payment is handled elsewhere.",
                "Which payment methods should customers be able to use, or will payment happen outside the website?",
            ),
            (
                "delivery_arrangements",
                not _has(text, (r"\bdeliver(?:y|ies)\b", r"\bshipping\b", r"\bship(?:ped|ping)?\b", r"\bpick[\s-]?up\b", r"\bcollection\b", r"\bfulfil(?:ment|ment)\b")),
                RequirementCategory.CONSTRAINTS,
                "Delivery or collection arrangements are not specified.",
                "How should customers receive their orders?",
                "Order fulfilment affects the customer journey, operational responsibilities and delivery scope.",
                "Will orders be shipped, delivered locally, collected, or handled another way?",
            ),
            (
                "order_management",
                not _has(text, (r"\border(?:s|\s+management)?\b", r"\bfulfil(?:ment|ment)\b", r"\border\s+status\b", r"\bdispatch\b")),
                RequirementCategory.FEATURES,
                "The order-management workflow is not specified.",
                "How should submitted orders be reviewed and tracked?",
                "An online store needs an agreed way to handle submitted orders after checkout.",
                "How should you review, update and track customer orders after they are placed?",
            ),
        ]
        for key, trigger, category, description, decision, explanation, question in ecommerce_rules:
            if trigger:
                results.append(_candidate(
                    key, category, description, decision, explanation,
                    "The e-commerce website context makes this decision relevant to the requested store.", question,
                ))

    elif portfolio:
        if not _has(text, (r"\bprojects?\b", r"\bwork\s+samples?\b", r"\bcase\s+stud(?:y|ies)\b", r"\bportfolio\s+items?\b", r"\bshowcase\b", r"\bgallery\b")):
            results.append(_candidate(
                "featured_work", RequirementCategory.CONTENT,
                "The work samples to feature are not specified.",
                "Which projects or work samples should be featured?",
                "The portfolio's featured work has not been identified.",
                "The selected work samples determine the portfolio content and structure.",
                "Which projects or work samples would you like visitors to see?",
            ))

    elif landing_page:
        if not _has(text, (r"\bcall\s+to\s+action\b", r"\bCTA\b", r"\bsign\s*up\b", r"\bregister\b", r"\bdownload\b", r"\benrol(?:l)?\b", r"\bsubscribe\b", r"\bbook\b", r"\bbuy\b", r"\bpurchase\b", r"\brequest\s+(?:a\s+)?demo\b", r"\bcontact\b")):
            results.append(_candidate(
                "conversion_goal", RequirementCategory.FEATURES,
                "The landing page's primary action is not specified.",
                "What should visitors do after viewing the landing page?",
                "The primary action or conversion goal has not been identified.",
                "The landing page's main action determines its content hierarchy and interaction design.",
                "What is the main action you want visitors to take on this page?",
            ))
            if not _has(text, (
                r"\btarget\s+audience\b",
                r"\bintended\s+audience\b",
                r"\bfor\s+(?:teachers|students|parents|developers|businesses|freelancers|customers|users|founders|designers|people|beginners|athletes)\b",
                r"\baimed\s+at\b",
                r"\bfor\s+people\s+who\b",
                r"\bpeople\s+who\s+(?:want|need|are|wish)\b",
                r"\btarget(?:ing|s)?\s+\w+",
            )):
                results.append(_candidate(
                    "landing_audience", RequirementCategory.CONTENT,
                    "The intended landing-page audience is not specified.",
                    "Who is the landing page intended to reach?",
                    "The audience for the landing page has not been identified.",
                    "Audience affects the message, examples and information hierarchy on the landing page.",
                    "Who is the main audience this landing page should speak to?",
                ))

    if mobile_app and not _has(text, (r"\bandroid\b", r"\bios\b", r"\biphone\b", r"\bipad\b", r"\bcross[ -]?platform\b", r"\bboth\s+platforms\b", r"\bweb\s+and\s+mobile\b")):
        results.append(_candidate(
            "mobile_platforms", RequirementCategory.CONSTRAINTS,
            "The supported mobile platforms are not specified.",
            "Should the application support iOS, Android, or both?",
            "The target mobile operating systems have not been identified.",
            "Platform choice affects development, testing and release scope for the mobile application.",
            "Should we plan for iOS, Android, or both platforms?",
        ))

    if website and not ecommerce and not portfolio and not landing_page:
        if not _has(text, (r"\bpages?\b", r"\bhome\s?page\b", r"\bsections?\b", r"\bhomepage\b")):
            results.append(_candidate(
                "website_page_structure", RequirementCategory.DELIVERABLES,
                "The website page structure is not specified.",
                "Which pages or sections should the website contain?",
                "The request does not identify the website's page structure.",
                "Page structure affects the deliverable list, content scope and estimate.",
                "Which pages or sections should the website contain?",
            ))
        if not _has(text, (r"\bcontent\b", r"\bcopy\b", r"\btext\b", r"\bimages?\b", r"\bphotos?\b", r"\bassets?\b", r"\bmedia\b", r"\bbrand\s+guidelines?\b", r"\blogo\b")):
            results.append(_candidate(
                "website_content_owner", RequirementCategory.RESPONSIBILITIES,
                "Content and asset responsibilities are not specified.",
                "Who will provide the website text, images and other required assets?",
                "The request does not say who will prepare or supply website content and assets.",
                "Content ownership affects dependencies and the timing of website production.",
                "Who will provide the website text, images and other required assets?",
            ))

    if _has(text, (r"\bnotifications?\b", r"\bnotification\s+feature\b")) and not _has(text, (
        r"\bwhen\b", r"\bafter\b", r"\bbefore\b", r"\bon\s+(?:booking|cancellation|payment|completion|submission|approval)\b",
        r"\breminder\b", r"\btrigger(?:s|ed)?\b", r"\bevent\b",
    )):
        results.append(_candidate(
            "notification_triggers", RequirementCategory.FEATURES,
            "The events that should trigger notifications are not specified.",
            "Which events should trigger an email notification?",
            "The notification feature is mentioned, but its trigger events are not defined.",
            "The trigger events determine when the notification feature runs and what needs to be tested.",
            "When should the system send an email notification?",
        ))

    if _has(text, (r"\bdesign\s+(?:a\s+)?logo\b", r"\blogo\s+design\b", r"\bdesign\s+(?:a\s+)?poster\b", r"\bposter\s+design\b", r"\bdesign\s+(?:a\s+)?flyer\b")) and not _has(text, (
        r"\b(?:svg|png|jpe?g|pdf|eps|ai\s+file|vector)\b", r"\b(?:file\s+)?formats?\b", r"\b\d+\s*(?:px|mm|cm|inches?)\b", r"\bdimensions?\b", r"\bprint\s+size\b",
    )):
        results.append(_candidate(
            "design_output_specification", RequirementCategory.CONSTRAINTS,
            "The required output format and dimensions are not specified.",
            "Which file formats and final dimensions are required?",
            "The design deliverable is named, but its required output specifications are absent.",
            "Output format and dimensions affect how the design asset is prepared and delivered.",
            "Which file formats and final dimensions would you like for the design?",
        ))

    ui_redesign = _has(text, (
        r"\b(?:redesign|design|refresh)\b.{0,80}\b(?:ui|ux|interface|dashboard|user experience)\b",
        r"\b(?:ui|ux|interface|dashboard)\b.{0,80}\b(?:redesign|design|refresh)\b",
    ))
    if ui_redesign and not _has(text, (
        r"\bdesign\s+system\b", r"\bbrand\s+guidelines?\b", r"\bvisual\s+references?\b",
        r"\binspiration\b", r"\bstyle\s+guide\b", r"\bwireframes?\b", r"\bfigma\b",
    )):
        results.append(_candidate(
            "interface_design_direction", RequirementCategory.DESIGN,
            "The interface design direction or reference is not specified.",
            "What visual direction, design system or reference should guide the interface redesign?",
            "The interface is to be redesigned, but no design direction or reference is identified.",
            "A shared visual direction helps define the expected interface changes and review scope.",
            "Is there a design system, visual reference or example you would like us to follow?",
        ))

    booking_project = _has(text, (
        r"\b(?:build|create|develop|implement)\s+(?:a|an|the)?\s*(?:online\s+)?(?:booking|appointment|reservation)\s+(?:website|site|system|app|application)\b",
        r"\b(?:website|site|system|app|application|portal)\s+for\s+(?:online\s+)?(?:booking|appointments|reservations)\b",
        r"\b(?:appointment|reservation)\s+booking\s+(?:website|system|app|application)\b",
    ))
    if booking_project and not _has(text, (
        r"\bavailability\b", r"\btime\s+slots?\b", r"\bcalendar\b", r"\bavailable\s+times?\b", r"\bschedule\b",
    )):
        results.append(_candidate(
            "booking_availability", RequirementCategory.FEATURES,
            "Booking availability rules are not specified.",
            "How should available booking times be determined and displayed?",
            "The booking request does not define how availability is represented.",
            "Availability rules determine which bookings users can make and affect the booking workflow.",
            "How should available dates and times be shown to someone making a booking?",
        ))

    # Keep stable ordering and prevent duplicate decisions if multiple profiles match.
    deduplicated: dict[str, MissingDecisionCandidate] = {}
    for item in results:
        deduplicated.setdefault(item.key, item)
    return list(deduplicated.values())


def detect_relative_deadlines(request_text: str) -> list[SourceEvidence]:
    """Return exact spans for relative urgency phrases that do not specify a date."""
    return [
        SourceEvidence(match.group(0), match.start(), match.end())
        for match in _RELATIVE_DEADLINE_RE.finditer(request_text)
    ]


def _number_value(raw: str) -> int:
    value = raw.casefold()
    return _NUMBER_WORDS.get(value, int(value) if value.isdigit() else -1)


def detect_page_count_conflicts(request_text: str) -> list[RequirementConflict]:
    """Detect explicit, contradictory page counts and retain every source span.

    This intentionally handles one narrow, high-confidence conflict class. It does not
    attempt general semantic contradiction detection.
    """
    matches = list(_PAGE_COUNT_RE.finditer(request_text))
    if len(matches) < 2:
        return []

    by_value: dict[int, list[SourceEvidence]] = {}
    explicit_targets: set[str] = set()
    for match in matches:
        value = _number_value(match.group("number"))
        if value < 0:
            continue
        evidence = SourceEvidence(match.group(0), match.start(), match.end())
        by_value.setdefault(value, []).append(evidence)

        clause_start = max(
            request_text.rfind(".", 0, match.start()),
            request_text.rfind("!", 0, match.start()),
            request_text.rfind("?", 0, match.start()),
            request_text.rfind(";", 0, match.start()),
            request_text.rfind("\n", 0, match.start()),
        ) + 1
        target_window = request_text[max(clause_start, match.start() - 100):match.start()]
        target_matches = list(_PAGE_TARGET_RE.finditer(target_window))
        if target_matches:
            target = " ".join(target_matches[-1].group("target").casefold().split())
            if target in {"site", "web site", "website", "webpage", "web application"}:
                target = "website"
            explicit_targets.add(target)

    if len(by_value) < 2:
        return []
    if len(explicit_targets) > 1:
        return []

    all_evidence = sorted(
        (evidence for evidence_list in by_value.values() for evidence in evidence_list),
        key=lambda evidence: evidence.start,
    )
    if len(all_evidence) == 2:
        between = request_text[all_evidence[0].end:all_evidence[1].start].casefold()
        if re.search(r"\bor\b|\beither\b|\balternatively\b", between):
            return []

    evidence_text = " and ".join(f'“{item.quote}”' for item in all_evidence)
    return [
        RequirementConflict(
            key="conflicting_page_counts",
            category=RequirementCategory.DELIVERABLES,
            description="The requested website page count is inconsistent.",
            evidence=tuple(all_evidence),
            explanation=f"The request contains different page counts: {evidence_text}. The intended count needs confirmation.",
            unanswered_decision="Which page count is the agreed scope?",
            relevance_reason="The conflicting page counts change the website deliverables and project estimate.",
        )
    ]


def _strip_leading_article(value: str) -> str:
    """Remove a leading article from a generated relationship label."""
    return re.sub(r"^(?:the|a|an)\s+", "", value.strip(), flags=re.IGNORECASE)


def detect_requirement_dependencies(request_text: str) -> list[RequirementDependency]:
    """Detect explicitly stated dependencies and preserve their exact source spans.

    A dependency is reported only when the client uses clear ordering or dependency
    language. The detector does not infer a relationship from feature co-occurrence.
    """
    results: list[RequirementDependency] = []
    seen: set[tuple[str, str, int, int]] = set()

    for pattern_index, pattern in enumerate(_DEPENDENCY_PATTERNS):
        for match in pattern.finditer(request_text):
            dependent = " ".join(match.group("dependent").strip(" ,:").split())
            prerequisite = " ".join(match.group("prerequisite").strip(" ,:").split())

            prerequisite_action = match.groupdict().get("prerequisite_action")
            if prerequisite_action:
                action_label = _PREREQUISITE_ACTION_LABELS.get(
                    prerequisite_action.casefold(),
                    prerequisite_action.casefold(),
                )
                prerequisite = f"{_strip_leading_article(prerequisite)} {action_label}"

            milestone = match.groupdict().get("milestone")
            if milestone:
                milestone_label = _MILESTONE_LABELS.get(milestone.casefold(), milestone.casefold())
                dependent = f"{_strip_leading_article(dependent)} {milestone_label}"

            # Simplify "the checkout flow being completed first" to
            # "checkout flow completion".
            if pattern_index == 0:
                prerequisite = re.sub(
                    r"\s+being\s+completed\s+first$",
                    " completion",
                    prerequisite,
                    flags=re.IGNORECASE,
                )
                prerequisite = _strip_leading_article(prerequisite)

            if not dependent or not prerequisite:
                continue
            if dependent.casefold() == prerequisite.casefold():
                continue

            raw_quote = match.group(0)
            leading_trim = len(raw_quote) - len(raw_quote.lstrip())
            quote = raw_quote.strip()
            evidence_start = match.start() + leading_trim
            evidence_end = evidence_start + len(quote)

            evidence = SourceEvidence(
                quote=quote,
                start=evidence_start,
                end=evidence_end,
            )
            identity = (
                dependent.casefold(),
                prerequisite.casefold(),
                evidence.start,
                evidence.end,
            )
            if identity in seen:
                continue
            seen.add(identity)

            dependent_label = dependent[0].upper() + dependent[1:]
            prerequisite_label = prerequisite[0].lower() + prerequisite[1:]

            if pattern_index == 0:
                explanation = (
                    f"Complete the {prerequisite_label} before proceeding with "
                    f"{dependent_label[0].lower() + dependent_label[1:]}."
                )
            elif prerequisite_action:
                explanation = (
                    f"Complete {prerequisite_label} before "
                    f"{dependent_label[0].lower() + dependent_label[1:]}."
                )
            else:
                explanation = (
                    f"{dependent_label} depends on {prerequisite_label}. "
                    "Complete the prerequisite before the dependent work or milestone proceeds."
                )

            results.append(
                RequirementDependency(
                    key=f"dependency_{len(results) + 1:03d}",
                    dependent=dependent,
                    prerequisite=prerequisite,
                    evidence=evidence,
                    explanation=explanation,
                )
            )

    return sorted(results, key=lambda item: item.evidence.start)
