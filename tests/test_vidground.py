from vidground.eval import accuracy
from vidground.filter import ConservativeProbe, Example, filter_dataset, is_visually_grounded


def test_conservative_probe_keeps_examples():
    example = Example("1", "What happens?", ["A", "B"], "A")
    assert is_visually_grounded(example, ConservativeProbe())
    assert filter_dataset([example]) == [example]


def test_accuracy_accepts_generators():
    assert accuracy((x for x in ["A", "b"]), (x for x in ["a", "B"])) == 1.0


def test_accuracy_rejects_mismatched_lengths():
    try:
        accuracy(["A"], ["A", "B"])
    except ValueError as exc:
        assert "same length" in str(exc)
    else:
        raise AssertionError("expected ValueError")
