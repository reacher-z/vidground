"""VidGround: visually grounded data curation for VLM post-training."""

__version__ = "0.1.0"

from .filter import AnswerMentionProbe, Example, ConservativeProbe, filter_dataset, is_visually_grounded

__all__ = ["AnswerMentionProbe", "Example", "ConservativeProbe", "filter_dataset", "is_visually_grounded", "__version__"]
