"""VidGround: visually grounded data curation for VLM post-training."""

__version__ = "0.1.1"

from .filter import (
    AnswerMentionProbe,
    ConservativeProbe,
    CurationError,
    CurationSummary,
    Example,
    TextOnlyProbe,
    curate_dataset,
    filter_dataset,
    is_text_only_answerable,
    is_visually_grounded,
    normalize_answer,
)

__all__ = [
    "AnswerMentionProbe",
    "ConservativeProbe",
    "CurationError",
    "CurationSummary",
    "Example",
    "TextOnlyProbe",
    "__version__",
    "curate_dataset",
    "filter_dataset",
    "is_text_only_answerable",
    "is_visually_grounded",
    "normalize_answer",
]
