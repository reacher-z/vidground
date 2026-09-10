"""Small, framework-independent evaluation helpers."""

from __future__ import annotations

from collections.abc import Iterable
from unicodedata import normalize as unicode_normalize


def normalize_prediction(value: object) -> str:
    """Normalize whitespace, Unicode compatibility forms, and case."""

    return " ".join(unicode_normalize("NFKC", str(value)).split()).casefold()


def exact_match(prediction: object, reference: object) -> bool:
    """Return a case-insensitive, whitespace-normalized exact-match result."""

    return normalize_prediction(prediction) == normalize_prediction(reference)


def accuracy(predictions: Iterable[str], references: Iterable[str]) -> float:
    """Return exact-match accuracy and fail clearly on mismatched lengths."""

    prediction_items = list(predictions)
    reference_items = list(references)
    if len(prediction_items) != len(reference_items):
        raise ValueError("predictions and references must have the same length")
    if not prediction_items:
        return 0.0
    correct = sum(
        exact_match(prediction, reference)
        for prediction, reference in zip(prediction_items, reference_items)
    )
    return correct / len(prediction_items)
