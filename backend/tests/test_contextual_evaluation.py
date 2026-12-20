from __future__ import annotations

import json
from pathlib import Path

from app.services.contextual_analysis import detect_contextual_missing_decisions

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "contextual_missing_eval.json"


def load_evaluation_cases() -> list[dict]:
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))


def test_manually_annotated_20_request_missing_precision() -> None:
    cases = load_evaluation_cases()
    assert len(cases) == 20

    true_positives = 0
    false_positives = 0
    false_negatives = 0
    per_case: list[tuple[str, set[str], set[str]]] = []

    for case in cases:
        expected = set(case["expected_missing"])
        predicted = {item.key for item in detect_contextual_missing_decisions(case["request"])}
        true_positives += len(predicted & expected)
        false_positives += len(predicted - expected)
        false_negatives += len(expected - predicted)
        per_case.append((case["id"], predicted, expected))

    predicted_total = true_positives + false_positives
    precision = true_positives / predicted_total if predicted_total else 1.0
    recall = true_positives / (true_positives + false_negatives) if (true_positives + false_negatives) else 1.0

    assert precision >= 0.90, per_case
    assert false_positives == 0, per_case

    # The test report is also available in the standalone evaluator script.
    assert predicted_total > 0
    assert 0.0 <= recall <= 1.0


def test_personal_portfolio_does_not_suggest_store_features() -> None:
    findings = detect_contextual_missing_decisions("Create a personal portfolio website.")
    keys = {item.key for item in findings}
    assert keys == {"featured_work"}
    assert not any("payment" in key or "login" in key or "cart" in key for key in keys)


def test_ecommerce_gets_relevant_commerce_decisions() -> None:
    findings = detect_contextual_missing_decisions("Build an e-commerce website.")
    keys = {item.key for item in findings}
    assert keys == {
        "product_catalogue", "payment_arrangements", "delivery_arrangements", "order_management"
    }


def test_relative_deadline_is_not_misclassified_as_missing() -> None:
    from app.services.contextual_analysis import detect_relative_deadlines

    request = "Build a website ASAP."
    assert [item.quote for item in detect_relative_deadlines(request)] == ["ASAP"]
    missing_keys = {item.key for item in detect_contextual_missing_decisions(request)}
    assert "delivery_date" not in missing_keys


def test_booking_notifications_do_not_create_booking_availability_scope() -> None:
    findings = detect_contextual_missing_decisions("Add email notifications to our booking system.")
    keys = {item.key for item in findings}
    assert keys == {"notification_triggers"}
