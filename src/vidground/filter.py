"""Deterministic curation from audited text-only probe outputs.

VidGround removes examples that a text-only probe answers correctly. The
repository intentionally does not call a model provider: callers must record
the text-only predictions they generated and supply one probe row per example.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Iterable
from unicodedata import normalize


class CurationError(ValueError):
    """Raised when input examples and text-only probes cannot be audited."""


def _require_text(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CurationError(f"{field} must be a non-empty string.")
    return value


def normalize_answer(value: str) -> str:
    """Canonicalize answer strings without inferring or extracting an answer."""

    return " ".join(normalize("NFKC", value).split()).casefold()


@dataclass(frozen=True)
class Example:
    """One question-answer record whose raw JSON should be retained by callers."""

    id: str
    question: str
    options: tuple[str, ...]
    answer: str

    def __post_init__(self) -> None:
        _require_text(self.id, "example id")
        _require_text(self.question, f"question for {self.id}")
        _require_text(self.answer, f"answer for {self.id}")
        if not all(isinstance(option, str) and option.strip() for option in self.options):
            raise CurationError(f"options for {self.id} must contain only non-empty strings.")


@dataclass(frozen=True)
class TextOnlyProbe:
    """Answer strings produced without visual input for one example."""

    id: str
    predictions: tuple[str, ...]

    def __post_init__(self) -> None:
        _require_text(self.id, "probe id")
        if not self.predictions:
            raise CurationError(f"probe {self.id} must contain at least one prediction.")
        if not all(isinstance(prediction, str) and prediction.strip() for prediction in self.predictions):
            raise CurationError(f"predictions for {self.id} must contain only non-empty strings.")


@dataclass(frozen=True)
class CurationSummary:
    """Counts needed to audit a curation run without storing raw model outputs."""

    total_examples: int
    retained_visually_grounded: int
    removed_text_only_answerable: int
    total_probe_predictions: int

    def as_dict(self) -> dict[str, int]:
        return {"schema_version": 1, **asdict(self)}


def is_text_only_answerable(example: Example, probe: TextOnlyProbe) -> bool:
    """Return whether any text-only prediction matches the recorded answer.

    One prediction implements the paper's primary single-pass selection. More
    than one supports an explicitly supplied Pass@N-style probe log. This
    helper deliberately does not parse free-form model responses.
    """

    if example.id != probe.id:
        raise CurationError(f"example id {example.id} does not match probe id {probe.id}.")
    answer = normalize_answer(example.answer)
    return any(normalize_answer(prediction) == answer for prediction in probe.predictions)


def is_visually_grounded(example: Example, probe: TextOnlyProbe) -> bool:
    """Return True only when the audited text-only probe never answers correctly."""

    return not is_text_only_answerable(example, probe)


def curate_dataset(
    examples: Iterable[Example], probes: Iterable[TextOnlyProbe]
) -> tuple[list[Example], CurationSummary]:
    """Keep visually grounded examples after requiring exact probe coverage."""

    example_items = list(examples)
    probe_items = list(probes)
    example_by_id: dict[str, Example] = {}
    probe_by_id: dict[str, TextOnlyProbe] = {}
    for example in example_items:
        if example.id in example_by_id:
            raise CurationError(f"duplicate example id: {example.id}")
        example_by_id[example.id] = example
    for probe in probe_items:
        if probe.id in probe_by_id:
            raise CurationError(f"duplicate probe id: {probe.id}")
        probe_by_id[probe.id] = probe

    missing = sorted(set(example_by_id) - set(probe_by_id))
    unexpected = sorted(set(probe_by_id) - set(example_by_id))
    if missing:
        raise CurationError("missing text-only probes for: " + ", ".join(missing))
    if unexpected:
        raise CurationError("text-only probes have no input example: " + ", ".join(unexpected))

    retained = [
        example
        for example in example_items
        if is_visually_grounded(example, probe_by_id[example.id])
    ]
    total_predictions = sum(len(probe.predictions) for probe in probe_items)
    summary = CurationSummary(
        total_examples=len(example_items),
        retained_visually_grounded=len(retained),
        removed_text_only_answerable=len(example_items) - len(retained),
        total_probe_predictions=total_predictions,
    )
    return retained, summary


def filter_dataset(examples: Iterable[Example], probes: Iterable[TextOnlyProbe]) -> list[Example]:
    """Compatibility wrapper returning only the retained examples."""

    return curate_dataset(examples, probes)[0]
