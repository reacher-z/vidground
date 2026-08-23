"""Small, framework-independent evaluation helpers."""

from collections.abc import Iterable


def accuracy(predictions: Iterable[str], references: Iterable[str]) -> float:
    """Return exact-match accuracy and fail clearly on mismatched lengths."""
    predictions = list(predictions)
    references = list(references)
    if len(predictions) != len(references):
        raise ValueError("predictions and references must have the same length")
    if not predictions:
        return 0.0
    return sum(str(pred).strip().casefold() == str(ref).strip().casefold() for pred, ref in zip(predictions, references)) / len(predictions)
