"""Deterministic curation from audited text-only probe outputs.

VidGround removes examples that a text-only probe answers correctly. The
package intentionally does not call a model provider: callers must record the
text-only predictions they generated and supply one probe row per example.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol
from unicodedata import normalize as unicode_normalize


class CurationError(ValueError):
    """Raised when input examples and text-only probes cannot be audited."""


def _require_text(value: object, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CurationError(f"{field_name} must be a non-empty string.")
    return value.strip()


def normalize_answer(value: str) -> str:
    """Canonicalize answer strings without inferring or extracting an answer."""

    return " ".join(unicode_normalize("NFKC", value).split()).casefold()


@dataclass(frozen=True)
class Example:
    """One question-answer record with unknown source fields retained."""

    id: str
    question: str
    options: tuple[str, ...]
    answer: str
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        identifier = _require_text(self.id, "example id")
        question = _require_text(self.question, f"question for {identifier}")
        answer = _require_text(self.answer, f"answer for {identifier}")
        if isinstance(self.options, str) or not isinstance(self.options, Sequence):
            raise CurationError(f"options for {identifier} must be an array of strings.")
        options = tuple(
            _require_text(option, f"option {index} for {identifier}")
            for index, option in enumerate(self.options)
        )
        if not isinstance(self.metadata, Mapping):
            raise CurationError(f"metadata for {identifier} must be an object.")

        object.__setattr__(self, "id", identifier)
        object.__setattr__(self, "question", question)
        object.__setattr__(self, "answer", answer)
        object.__setattr__(self, "options", options)
        object.__setattr__(self, "metadata", dict(self.metadata))

    @classmethod
    def from_mapping(cls, row: Mapping[str, Any]) -> Example:
        """Validate a JSON-compatible row and retain all unknown fields."""

        if not isinstance(row, Mapping):
            raise CurationError("input record must be a JSON object.")
        for field_name in ("id", "question", "answer"):
            if field_name not in row:
                raise CurationError(f"missing required field: {field_name}")
        return cls(
            id=row["id"],
            question=row["question"],
            options=row.get("options", ()),
            answer=row["answer"],
            metadata=row,
        )

    def to_mapping(self) -> Mapping[str, Any]:
        """Return the canonical fields together with retained source fields."""

        payload = dict(self.metadata)
        payload.update(
            {
                "id": self.id,
                "question": self.question,
                "options": list(self.options),
                "answer": self.answer,
            }
        )
        return payload


class TextOnlyAnswerProbe(Protocol):
    """Compatibility protocol for callers that provide a live probe object."""

    def knows_answer(self, question: str, options: Sequence[str], answer: str) -> bool:
        ...


class ConservativeProbe:
    """Dependency-free compatibility probe that never removes an example."""

    def knows_answer(self, question: str, options: Sequence[str], answer: str) -> bool:
        return False


class AnswerMentionProbe:
    """Legacy deterministic smoke-test probe.

    This is retained for compatibility and should not be treated as a
    paper-quality text-only model probe.
    """

    def knows_answer(self, question: str, options: Sequence[str], answer: str) -> bool:
        needle = normalize_answer(answer)
        haystack = " ".join((question, *options))
        return bool(needle) and needle in normalize_answer(haystack)


@dataclass(frozen=True)
class TextOnlyProbe:
    """Answer strings produced without visual input for one example."""

    id: str
    predictions: tuple[str, ...]

    def __post_init__(self) -> None:
        identifier = _require_text(self.id, "probe id")
        if isinstance(self.predictions, str) or not isinstance(self.predictions, Sequence):
            raise CurationError(f"predictions for {identifier} must be an array of strings.")
        predictions = tuple(
            _require_text(prediction, f"prediction {index} for {identifier}")
            for index, prediction in enumerate(self.predictions)
        )
        if not predictions:
            raise CurationError(f"probe {identifier} must contain at least one prediction.")

        object.__setattr__(self, "id", identifier)
        object.__setattr__(self, "predictions", predictions)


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


def is_visually_grounded(
    example: Example, probe: TextOnlyProbe | TextOnlyAnswerProbe | None = None
) -> bool:
    """Return whether an example survives a supplied probe.

    Passing a :class:`TextOnlyProbe` uses the audited exact-match contract.
    The older ``knows_answer`` protocol and a missing probe remain supported
    for 0.1.0 compatibility.
    """

    if probe is None:
        return True
    if isinstance(probe, TextOnlyProbe):
        return not is_text_only_answerable(example, probe)
    knows_answer = getattr(probe, "knows_answer", None)
    if callable(knows_answer):
        return not bool(knows_answer(example.question, example.options, example.answer))
    raise TypeError("probe must be a TextOnlyProbe or implement knows_answer().")


def curate_dataset(
    examples: Iterable[Example], probes: Iterable[TextOnlyProbe]
) -> tuple[list[Example], CurationSummary]:
    """Keep visually grounded examples after requiring exact probe coverage."""

    example_items = list(examples)
    probe_items = list(probes)
    example_by_id: dict[str, Example] = {}
    probe_by_id: dict[str, TextOnlyProbe] = {}

    for example in example_items:
        if not isinstance(example, Example):
            raise TypeError("examples must contain Example instances.")
        if example.id in example_by_id:
            raise CurationError(f"duplicate example id: {example.id}")
        example_by_id[example.id] = example

    for probe in probe_items:
        if not isinstance(probe, TextOnlyProbe):
            raise TypeError("probes must contain TextOnlyProbe instances.")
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
    summary = CurationSummary(
        total_examples=len(example_items),
        retained_visually_grounded=len(retained),
        removed_text_only_answerable=len(example_items) - len(retained),
        total_probe_predictions=sum(len(probe.predictions) for probe in probe_items),
    )
    return retained, summary


def filter_dataset(
    examples: Iterable[Example],
    probe: object | None = None,
    *,
    probes: Iterable[TextOnlyProbe] | None = None,
) -> list[Example]:
    """Filter examples using either the legacy probe or audited probe records.

    ``filter_dataset(examples)`` and ``filter_dataset(examples, probe)`` keep
    the 0.1.0 API. New code should pass the complete probe log as the second
    argument or with the ``probes=`` keyword.
    """

    if probes is not None:
        if probe is not None:
            raise TypeError("pass either probe or probes, not both.")
        return curate_dataset(examples, probes)[0]

    if probe is not None and isinstance(probe, Iterable) and not isinstance(
        probe, (str, bytes, TextOnlyProbe)
    ) and not callable(getattr(probe, "knows_answer", None)):
        return curate_dataset(examples, probe)[0]  # type: ignore[arg-type]

    return [example for example in examples if is_visually_grounded(example, probe)]
