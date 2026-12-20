"""Deterministic source-evidence and classification validation.

This module validates:
- exact quotation/span integrity;
- lexical support for AI-generated finding descriptions;
- numeric, negation, and requirement-strength preservation;
- missing-decision grounding and optional-feature relevance;
- vague-expression references and source spans.

The checks are intentionally conservative. They reduce unsupported claims but do
not prove semantic entailment; human review remains required.
"""

from __future__ import annotations

import logging
import re
import unicodedata
from collections import Counter
from typing import Iterable

from app.core.errors import DraftValidationError
from app.schemas.ai import AIAnalysisDraft
from app.schemas.common import FindingStatus

logger = logging.getLogger(__name__)


# Function words that add little evidence value. Do not put meaningful verbs such
# as "provide", "manage", "handle", "support", or "include" here: those should
# be checked against the source like other claim terms.
_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by",
    "for", "from", "had", "has", "have", "he", "her", "hers", "him", "his",
    "i", "if", "in", "into", "is", "it", "its", "me", "my", "of", "on", "or",
    "our", "ours", "she", "that", "the", "their", "theirs", "them", "they",
    "this", "those", "to", "us", "was", "we", "were", "what", "when", "which",
    "who", "will", "with", "would", "you", "your", "yours",
    # These are attribution / reporting words, not project requirements.
    "client", "project", "request", "requested", "requirement", "requirements",
    "says", "saying", "asked", "asks", "wants", "want", "described", "describes",
    "specified", "specification", "specific", "stated", "states",
    # Common reporting / requirement paraphrases, not substantive features.
    "require", "requires", "need", "needs", "want", "wants", "asked", "asks",
}

_SYNONYMS = {
    "responsive": "mobile",
    "phone": "mobile",
    "phones": "mobile",
    "smartphone": "mobile",
    "smartphones": "mobile",
    "site": "website",
    "webpage": "page",
    "webpages": "page",
    "pages": "page",
    "features": "feature",
    "functionalities": "functionality",
    "images": "image",
    "photos": "photo",
    "pictures": "photo",
    "supplies": "provide",
    "supplied": "provide",
    "supplying": "provide",
    "handles": "handle",
    "handled": "handle",
    "handling": "handle",
    "manages": "manage",
    "managed": "manage",
    "managing": "manage",
    "includes": "include",
    "included": "include",
    "including": "include",
}

_OPTIONAL_FEATURE_CONTEXT = {
    "login": (
        "login", "log in", "sign in", "sign-in", "authentication",
        "user account", "portal", "member",
    ),
    "authentication": (
        "login", "log in", "sign in", "sign-in", "authentication",
        "user account", "portal", "member",
    ),
    "payment": (
        "payment", "pay", "checkout", "billing", "purchase", "e-commerce",
        "ecommerce", "store", "ordering", "orders",
    ),
    "checkout": (
        "payment", "pay", "checkout", "billing", "purchase", "e-commerce",
        "ecommerce", "store", "ordering", "orders",
    ),
    "admin panel": ("admin", "administrator", "management", "manage products", "dashboard"),
    "dashboard": ("dashboard", "analytics", "metrics", "reporting", "management", "admin"),
    "analytics": ("analytics", "metrics", "reporting", "data", "dashboard"),
    "integration": ("integration", "integrate", "api", "third-party", "third party", "external service"),
    "subscription": ("subscription", "recurring", "billing", "membership"),
}

_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}
_ORDINAL_WORDS = {
    "first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5,
    "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10,
    "eleventh": 11, "twelfth": 12, "thirteenth": 13, "fourteenth": 14,
    "fifteenth": 15, "sixteenth": 16, "seventeenth": 17, "eighteenth": 18,
    "nineteenth": 19, "twentieth": 20, "thirtieth": 30,
}

_NEGATION_PATTERN = re.compile(
    r"\b(?:no|not|never|without|cannot|can't|don't|doesn't|didn't|isn't|"
    r"aren't|wasn't|weren't|won't|shouldn't|mustn't|n't)\b",
    re.IGNORECASE,
)
_MODAL_PATTERN = re.compile(
    r"\b(?:must(?:-have)?|should|shouldn't|may|might|can|cannot|can't|"
    r"only|both|all|exactly|at\s+least|up\s+to)\b",
    re.IGNORECASE,
)
_DATE_LIKE_PATTERN = re.compile(
    r"\b(?:\d{1,2}[/-]\d{1,2}(?:[/-]\d{2,4})?|"
    r"\d{4}-\d{1,2}-\d{1,2}|"
    r"\d{1,2}(?:st|nd|rd|th)?\s+"
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|"
    r"dec(?:ember)?)\s+\d{2,4}|"
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|"
    r"dec(?:ember)?)\s+\d{1,2}(?:st|nd|rd|th)?[,]?\s+\d{2,4})\b",
    re.IGNORECASE,
)

# These words are legitimate classification labels when their underlying
# concept is explicit in the source. They are not globally ignored.
_CONDITIONAL_DESCRIPTORS = {
    "date": ("date", "deadline", "launch", "deliver", "complete", "finish"),
    "deadline": ("deadline", "launch", "deliver", "complete", "finish"),
    "timeline": ("timeline", "launch", "deliver", "complete", "finish", "week", "month"),
    "currency": ("currency", "₹", "$", "€", "£", "inr", "usd", "rupees", "dollars"),
    "budget": ("budget", "cost", "price", "spend", "amount"),
    "client": ("i will", "i can", "i am", "we will", "we can", "my"),
}


def _normalise_text(value: str) -> str:
    """Apply Unicode compatibility normalisation without changing source spans."""
    return unicodedata.normalize("NFKC", value).casefold()


def _lemma(token: str) -> str:
    """Small deterministic English normaliser; deliberately not a full stemmer."""
    if token in _SYNONYMS:
        return _SYNONYMS[token]

    if len(token) > 5 and token.endswith("ies"):
        return token[:-3] + "y"
    if len(token) > 5 and token.endswith("ing"):
        base = token[:-3]
        if len(base) > 2 and base[-1] == base[-2]:
            base = base[:-1]
        # "making" -> "make", "handling" -> "handl" (synonym map handles it).
        if base.endswith(("mak", "us", "writ", "giv", "tak")):
            base += "e"
        return _SYNONYMS.get(base, base)
    if len(token) > 4 and token.endswith("ed"):
        base = token[:-2]
        if len(base) > 2 and base[-1] == base[-2]:
            base = base[:-1]
        if base.endswith(("us", "provid", "creat", "updat", "requir")):
            base += "e"
        return _SYNONYMS.get(base, base)
    if len(token) > 4 and token.endswith("es"):
        base = token[:-2]
        if base.endswith(("s", "x", "z", "ch", "sh")):
            return _SYNONYMS.get(base, base)
    if len(token) > 3 and token.endswith("s") and not token.endswith("ss"):
        return _SYNONYMS.get(token[:-1], token[:-1])
    return token


def _tokens(value: str) -> set[str]:
    """Return normalised content tokens, including common inflection handling."""
    raw = re.findall(r"[^\W_]+", _normalise_text(value), flags=re.UNICODE)
    output: set[str] = set()
    for token in raw:
        if token in _STOP_WORDS:
            continue
        if token in _NUMBER_WORDS:
            output.add(str(_NUMBER_WORDS[token]))
            continue
        if token in _ORDINAL_WORDS:
            output.add(str(_ORDINAL_WORDS[token]))
            continue
        output.add(_lemma(token))
    return output


def _number_values(value: str) -> set[str]:
    """Extract numeric values from digits, number words, and simple ordinals."""
    normalised = _normalise_text(value)
    values = {
        re.sub(r"[,_]", "", match)
        for match in re.findall(r"(?<!\w)\d+(?:[,_]\d{3})*(?:\.\d+)?%?(?!\w)", normalised)
    }
    words = re.findall(r"[^\W_]+", normalised, flags=re.UNICODE)
    for word in words:
        if word in _NUMBER_WORDS:
            values.add(str(_NUMBER_WORDS[word]))
        elif word in _ORDINAL_WORDS:
            values.add(str(_ORDINAL_WORDS[word]))
    # Handle simple compound forms such as "twenty five".
    for first, second in zip(words, words[1:]):
        if first in _NUMBER_WORDS and second in _NUMBER_WORDS:
            a, b = _NUMBER_WORDS[first], _NUMBER_WORDS[second]
            if a >= 20 and b < 10:
                values.add(str(a + b))
    return values


def _conditional_support_tokens(description: str, request_text: str) -> set[str]:
    """Allow classification vocabulary only when the source contains its cue."""
    desc = _normalise_text(description)
    source = _normalise_text(request_text)
    allowed: set[str] = set()

    if _DATE_LIKE_PATTERN.search(source):
        if any(word in desc for word in ("date", "deadline", "timeline")):
            allowed.update({"date", "deadline", "timeline"})

    for descriptor, cues in _CONDITIONAL_DESCRIPTORS.items():
        if descriptor in desc and any(cue in source for cue in cues):
            allowed.add(descriptor)

    # A first-person client statement can reasonably be attributed to the client.
    if "client" in desc and re.search(r"\b(?:i|we)\b", source):
        allowed.add("client")

    return allowed


def validate_evidence_span(
    request_text: str,
    quote: str | None,
    start: int | None,
    end: int | None,
) -> None:
    """Raise when evidence is absent, out of range, or not an exact source substring."""
    if quote is None or start is None or end is None:
        raise DraftValidationError(
            "A finding requires a source quotation and source positions."
        )
    if not quote:
        raise DraftValidationError("A source quotation cannot be empty.")
    if start < 0 or end <= start or end > len(request_text):
        raise DraftValidationError("A source quotation has invalid character positions.")
    if request_text[start:end] != quote:
        logger.error(
            "Evidence span mismatch | expected quote=%r | actual source=%r | "
            "start=%s | end=%s | request_length=%s",
            quote, request_text[start:end], start, end, len(request_text),
        )
        raise DraftValidationError(
            "A source quotation does not exactly match its stated positions."
        )


def _validate_supported_description(
    description: str,
    quote: str,
    request_text: str | None = None,
) -> None:
    """Reject meaningful description terms not grounded in source wording."""
    if not description or not description.strip():
        raise DraftValidationError("A finding has an empty requirement description.")

    request = request_text or ""
    claim_tokens = _tokens(description)
    source_tokens = _tokens(quote)
    request_tokens = _tokens(request)

    if not claim_tokens:
        raise DraftValidationError("A finding has no verifiable claim terms.")
        # Check negation before lexical support so contradictions get
    # a specific negation error instead of a generic unsupported-term error.
    claim_negation = bool(_NEGATION_PATTERN.search(description))
    source_negation = bool(_NEGATION_PATTERN.search(quote))

    if claim_negation != source_negation:
        raise DraftValidationError(
            "A finding description changes the source statement's negation."
        )
    # Full-request context is needed when a concise evidence quote is only one
    # part of a sentence. It is still a lexical check, not semantic entailment.
    supported_tokens = (
        source_tokens
        | request_tokens
        | _conditional_support_tokens(description, request)
        | {
            "website", "site", "project", "design", "feature",
            "functionality", "requirement",
        }
    )
    unsupported_tokens = claim_tokens - supported_tokens

    if unsupported_tokens:
        logger.warning(
            "Unsupported description terms: %s | Description: %r | Quote: %r",
            sorted(unsupported_tokens), description, quote,
        )
        raise DraftValidationError(
            "A finding description contains meaningful terms not supported by "
            "the original request. "
            f"Unsupported terms: {sorted(unsupported_tokens)}"
        )

    # Do not allow numeric values to be invented or silently changed.
    claim_numbers = _number_values(description)
    supported_numbers = _number_values(quote) | _number_values(request)
    if not claim_numbers.issubset(supported_numbers):
        raise DraftValidationError(
            "A finding description adds a number absent from the original request."
        )

    

    # Prevent stronger modal commitments from being introduced.
    claim_modals = {
        re.sub(r"\s+", " ", match.group(0).casefold())
        for match in _MODAL_PATTERN.finditer(description)
    }
    source_modals = {
        re.sub(r"\s+", " ", match.group(0).casefold())
        for match in _MODAL_PATTERN.finditer(quote)
    }
    if not claim_modals.issubset(source_modals):
        raise DraftValidationError(
            "A finding description adds requirement strength not present in its quotation."
        )


def _validate_missing_finding(request_text: str, finding) -> None:
    if any(
        value is not None
        for value in (finding.evidence_quote, finding.source_start, finding.source_end)
    ):
        raise DraftValidationError(
            "A missing finding must not contain quotation evidence or source positions."
        )
    if not finding.unanswered_decision or not finding.unanswered_decision.strip():
        raise DraftValidationError(
            "A missing finding must identify its unanswered decision."
        )
    if not finding.relevance_reason or not finding.relevance_reason.strip():
        raise DraftValidationError(
            "A missing finding must explain why the decision matters."
        )

    request_lower = _normalise_text(request_text)
    decision_lower = _normalise_text(
        finding.requirement_description + " " + finding.unanswered_decision
    )
    for optional_feature, context_phrases in _OPTIONAL_FEATURE_CONTEXT.items():
        if optional_feature in decision_lower and not any(
            phrase in request_lower for phrase in context_phrases
        ):
            raise DraftValidationError(
                "A missing finding introduces an optional feature not grounded "
                "in the request context."
            )

    request_tokens = _tokens(request_text)
    relevance_tokens = _tokens(finding.relevance_reason)
    if not request_tokens.intersection(relevance_tokens):
        raise DraftValidationError(
            "A missing decision's relevance explanation is not anchored to the request context."
        )


def validate_draft(request_text: str, draft: AIAnalysisDraft) -> None:
    """Validate all extracted findings and vague-expression references."""
    ids = [finding.finding_id for finding in draft.findings]
    duplicates = [
        finding_id
        for finding_id, count in Counter(ids).items()
        if count > 1
    ]
    if duplicates:
        raise DraftValidationError("The extraction contains duplicate finding IDs.")

    findings_by_id = {finding.finding_id: finding for finding in draft.findings}

    for finding in draft.findings:
        if not finding.requirement_description or not finding.requirement_description.strip():
            raise DraftValidationError("A finding has an empty requirement description.")

        if finding.status in (FindingStatus.CONFIRMED, FindingStatus.UNCLEAR):
            validate_evidence_span(
                request_text,
                finding.evidence_quote,
                finding.source_start,
                finding.source_end,
            )
            _validate_supported_description(
                finding.requirement_description,
                finding.evidence_quote or "",
                request_text,
            )

            if finding.status == FindingStatus.CONFIRMED:
                if finding.unanswered_decision is not None:
                    raise DraftValidationError(
                        "A confirmed finding cannot contain an unanswered decision."
                    )
            elif not finding.unanswered_decision or not finding.unanswered_decision.strip():
                raise DraftValidationError(
                    "An unclear finding must identify its unanswered decision."
                )

        elif finding.status == FindingStatus.MISSING:
            _validate_missing_finding(request_text, finding)

    seen_vague_spans: set[tuple[int, int]] = set()
    for vague in draft.vague_expressions:
        finding = findings_by_id.get(vague.related_finding_id)
        if finding is None or finding.status != FindingStatus.UNCLEAR:
            raise DraftValidationError(
                "A vague expression must reference an unclear finding."
            )
        if (
            vague.source_start < 0
            or vague.source_end <= vague.source_start
            or vague.source_end > len(request_text)
        ):
            raise DraftValidationError("A vague expression has invalid source positions.")
        if request_text[vague.source_start:vague.source_end] != vague.phrase:
            raise DraftValidationError(
                "A vague expression does not exactly match the original request."
            )
        if finding.evidence_quote is None or vague.phrase not in finding.evidence_quote:
            raise DraftValidationError(
                "A vague expression is not contained in its related finding evidence."
            )
        span = (vague.source_start, vague.source_end)
        if span in seen_vague_spans:
            raise DraftValidationError(
                "The extraction contains duplicate vague-expression spans."
            )
        seen_vague_spans.add(span)


def _find_exact_quote_position(
    request_text: str,
    quote: str,
    suggested_start: int | None,
) -> int | None:
    """Find an exact quotation and return its closest matching source position."""
    if not quote:
        return None

    positions: list[int] = []
    search_from = 0
    while True:
        position = request_text.find(quote, search_from)
        if position == -1:
            break
        positions.append(position)
        search_from = position + 1

    if not positions:
        return None
    if suggested_start is None:
        return positions[0]
    return min(positions, key=lambda pos: abs(pos - suggested_start))


def repair_evidence_positions(
    request_text: str,
    draft: AIAnalysisDraft,
) -> AIAnalysisDraft:
    """Repair positions only; never invent, trim, or rewrite source quotations."""
    updated_findings = []

    for finding in draft.findings:
        quote = finding.evidence_quote
        if (
            finding.status in (FindingStatus.CONFIRMED, FindingStatus.UNCLEAR)
            and quote is not None
        ):
            start = _find_exact_quote_position(
                request_text, quote, finding.source_start
            )
            if start is not None:
                finding = finding.model_copy(
                    update={
                        "source_start": start,
                        "source_end": start + len(quote),
                    }
                )
        updated_findings.append(finding)

    updated_vague_expressions = []
    for vague in draft.vague_expressions:
        start = _find_exact_quote_position(
            request_text, vague.phrase, vague.source_start
        )
        if start is not None:
            vague = vague.model_copy(
                update={
                    "source_start": start,
                    "source_end": start + len(vague.phrase),
                }
            )
        updated_vague_expressions.append(vague)

    return draft.model_copy(
        update={
            "findings": updated_findings,
            "vague_expressions": updated_vague_expressions,
        }
    )
