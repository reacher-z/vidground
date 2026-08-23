"""Model-agnostic filtering primitives for visually grounded QA data."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional, Protocol, Sequence

@dataclass(frozen=True)
class Example:
    """Validated view of a dataset row; unknown fields stay in metadata."""
    id: str
    question: str
    options: tuple[str, ...]
    answer: str
    metadata: Mapping[str, Any] = ()

    @classmethod
    def from_mapping(cls, row: Mapping[str, Any]) -> "Example":
        try:
            identifier, question, answer = (str(row[key]).strip() for key in ("id", "question", "answer"))
        except KeyError as exc:
            raise ValueError(f"missing required field: {exc.args[0]}") from exc
        options = row.get("options", ())
        if isinstance(options, str) or not isinstance(options, Sequence):
            raise ValueError("options must be an array of strings")
        if not identifier or not question or not answer:
            raise ValueError("id, question, and answer must be non-empty")
        return cls(identifier, question, tuple(str(item) for item in options), answer, dict(row))

    def to_mapping(self) -> Mapping[str, Any]:
        return dict(self.metadata) if self.metadata else {"id": self.id, "question": self.question, "options": list(self.options), "answer": self.answer}

class TextOnlyProbe(Protocol):
    def knows_answer(self, question: str, options: Sequence[str], answer: str) -> bool: ...

class ConservativeProbe:
    """Dependency-free baseline. It never claims text alone is sufficient."""
    def knows_answer(self, question: str, options: Sequence[str], answer: str) -> bool:
        return False

class AnswerMentionProbe:
    """Cheap deterministic smoke-test probe, not a paper-quality model probe."""
    def knows_answer(self, question: str, options: Sequence[str], answer: str) -> bool:
        return answer.casefold() in f"{question} {' '.join(options)}".casefold()

def is_visually_grounded(example: Example, probe: Optional[TextOnlyProbe] = None) -> bool:
    return not (probe or ConservativeProbe()).knows_answer(example.question, example.options, example.answer)

def filter_dataset(examples: Iterable[Example], probe: Optional[TextOnlyProbe] = None) -> list[Example]:
    return [example for example in examples if is_visually_grounded(example, probe)]
