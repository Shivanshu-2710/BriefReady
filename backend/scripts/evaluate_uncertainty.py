"""Run the 20-case manually annotated synthetic Missing-detection evaluation."""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.services.contextual_analysis import detect_contextual_missing_decisions

FIXTURE = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "contextual_missing_eval.json"


def main() -> None:
    cases = json.loads(FIXTURE.read_text(encoding="utf-8"))
    true_positive = false_positive = false_negative = 0
    predictions = 0
    details = []

    for case in cases:
        expected = set(case["expected_missing"])
        predicted = {item.key for item in detect_contextual_missing_decisions(case["request"])}
        tp = len(predicted & expected)
        fp = len(predicted - expected)
        fn = len(expected - predicted)
        true_positive += tp
        false_positive += fp
        false_negative += fn
        predictions += len(predicted)
        details.append({"id": case["id"], "predicted": sorted(predicted), "expected": sorted(expected), "tp": tp, "fp": fp, "fn": fn})

    precision = true_positive / predictions if predictions else 1.0
    recall = true_positive / (true_positive + false_negative) if true_positive + false_negative else 1.0
    print(json.dumps({
        "cases": len(cases),
        "predicted_missing": predictions,
        "true_positive": true_positive,
        "false_positive": false_positive,
        "false_negative": false_negative,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "details": details,
    }, indent=2))


if __name__ == "__main__":
    main()
