"""Tests for the public VidGround package and JSONL CLI."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from vidground import __version__
from vidground.eval import accuracy, exact_match
from vidground.filter import (
    AnswerMentionProbe,
    ConservativeProbe,
    CurationError,
    Example,
    TextOnlyProbe,
    curate_dataset,
    filter_dataset,
    is_text_only_answerable,
    is_visually_grounded,
)


def make_example(identifier: str, answer: str = "B") -> Example:
    return Example(
        id=identifier,
        question="Which option is correct?",
        options=("A", "B"),
        answer=answer,
    )


class FilterTests(unittest.TestCase):
    def test_release_version(self) -> None:
        self.assertEqual(__version__, "0.1.1")

    def test_legacy_probes_remain_compatible(self) -> None:
        example = make_example("one")
        self.assertTrue(is_visually_grounded(example, ConservativeProbe()))
        self.assertFalse(is_visually_grounded(example, AnswerMentionProbe()))
        self.assertEqual(filter_dataset([example]), [example])

    def test_example_round_trip_retains_unknown_fields(self) -> None:
        example = Example.from_mapping(
            {
                "id": " one ",
                "question": " What happens? ",
                "options": [" A ", "B"],
                "answer": " A ",
                "video": "clip.mp4",
            }
        )
        self.assertEqual(example.id, "one")
        self.assertEqual(example.options, ("A", "B"))
        self.assertEqual(example.to_mapping()["video"], "clip.mp4")
        self.assertEqual(example.to_mapping()["answer"], "A")

    def test_invalid_example_fields_are_rejected(self) -> None:
        with self.assertRaisesRegex(CurationError, "missing required field: answer"):
            Example.from_mapping({"id": "one", "question": "q"})
        with self.assertRaisesRegex(CurationError, "options.*array"):
            Example.from_mapping(
                {"id": "one", "question": "q", "options": "A", "answer": "A"}
            )
        with self.assertRaisesRegex(CurationError, "option 1"):
            Example("one", "q", ("A", ""), "A")

    def test_correct_text_only_answer_is_removed(self) -> None:
        example = make_example("one")
        self.assertTrue(is_text_only_answerable(example, TextOnlyProbe("one", (" b ",))))
        self.assertFalse(is_visually_grounded(example, TextOnlyProbe("one", (" b ",))))

    def test_answer_matching_normalizes_case_whitespace_and_unicode(self) -> None:
        example = make_example("one", "Cafe\u0301")
        probe = TextOnlyProbe("one", ("  CAFÉ  ",))
        self.assertTrue(is_text_only_answerable(example, probe))

    def test_all_incorrect_text_only_answers_are_retained(self) -> None:
        example = make_example("one")
        self.assertTrue(is_visually_grounded(example, TextOnlyProbe("one", ("A", "C"))))

    def test_probe_id_must_match_example_id(self) -> None:
        with self.assertRaisesRegex(CurationError, "does not match"):
            is_text_only_answerable(make_example("one"), TextOnlyProbe("two", ("A",)))

    def test_probe_coverage_must_match_inputs(self) -> None:
        with self.assertRaisesRegex(CurationError, "missing text-only probes"):
            curate_dataset([make_example("one")], [])
        with self.assertRaisesRegex(CurationError, "no input example"):
            curate_dataset(
                [make_example("one")],
                [TextOnlyProbe("one", ("A",)), TextOnlyProbe("two", ("A",))],
            )

    def test_duplicate_ids_and_empty_predictions_are_rejected(self) -> None:
        with self.assertRaisesRegex(CurationError, "duplicate probe id"):
            curate_dataset(
                [make_example("one")],
                [TextOnlyProbe("one", ("A",)), TextOnlyProbe("one", ("B",))],
            )
        with self.assertRaisesRegex(CurationError, "at least one prediction"):
            TextOnlyProbe("one", ())

    def test_curate_dataset_returns_summary(self) -> None:
        retained, summary = curate_dataset(
            [make_example("one"), make_example("two")],
            [TextOnlyProbe("one", ("A", "B")), TextOnlyProbe("two", ("A",))],
        )
        self.assertEqual([item.id for item in retained], ["two"])
        self.assertEqual(
            summary.as_dict(),
            {
                "schema_version": 1,
                "total_examples": 2,
                "retained_visually_grounded": 1,
                "removed_text_only_answerable": 1,
                "total_probe_predictions": 3,
            },
        )
        self.assertEqual(filter_dataset([make_example("one"), make_example("two")], [
            TextOnlyProbe("one", ("B",)),
            TextOnlyProbe("two", ("A",)),
        ]), [make_example("two")])


class EvaluationTests(unittest.TestCase):
    def test_accuracy_accepts_generators(self) -> None:
        self.assertEqual(accuracy((x for x in ["A", "b"]), (x for x in ["a", "B"])), 1.0)

    def test_accuracy_rejects_mismatched_lengths(self) -> None:
        with self.assertRaisesRegex(ValueError, "same length"):
            accuracy(["A"], ["A", "B"])

    def test_exact_match_normalizes_unicode_and_whitespace(self) -> None:
        self.assertTrue(exact_match("  Café  ", "Cafe\u0301"))
        self.assertFalse(exact_match("A", "B"))


class CliTests(unittest.TestCase):
    @staticmethod
    def _run_cli(*arguments: str) -> subprocess.CompletedProcess[str]:
        repository = Path(__file__).resolve().parents[1]
        environment = {**os.environ, "PYTHONPATH": str(repository / "src")}
        return subprocess.run(
            [
                sys.executable,
                str(repository / "scripts" / "filter_visually_grounded.py"),
                *arguments,
            ],
            capture_output=True,
            text=True,
            env=environment,
            check=False,
        )

    def test_cli_writes_filtered_rows_and_audit(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary = Path(temporary_directory)
            source = temporary / "input.jsonl"
            probes = temporary / "probes.jsonl"
            output = temporary / "filtered.jsonl"
            audit = temporary / "audit.json"
            source.write_text(
                "\n".join(
                    [
                        json.dumps(
                            {
                                "id": "one",
                                "question": "q1",
                                "options": ["A", "B"],
                                "answer": "B",
                                "video": "one.mp4",
                            }
                        ),
                        json.dumps(
                            {
                                "id": "two",
                                "question": "q2",
                                "options": ["A", "B"],
                                "answer": "B",
                                "video": "two.mp4",
                            }
                        ),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )
            probes.write_text(
                "\n".join(
                    [
                        json.dumps({"id": "one", "predictions": ["B"]}),
                        json.dumps({"id": "two", "predictions": ["A"]}),
                    ]
                )
                + "\n",
                encoding="utf-8",
            )

            result = self._run_cli(
                "--input",
                str(source),
                "--text-only-probes",
                str(probes),
                "--output",
                str(output),
                "--audit-output",
                str(audit),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("retained 1/2", result.stdout)
            rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
            self.assertEqual([row["id"] for row in rows], ["two"])
            self.assertEqual(rows[0]["video"], "two.mp4")
            self.assertEqual(json.loads(audit.read_text(encoding="utf-8"))["removed_text_only_answerable"], 1)

    def test_cli_rejects_incomplete_probe_log_without_touching_output(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary = Path(temporary_directory)
            source = temporary / "input.jsonl"
            probes = temporary / "probes.jsonl"
            output = temporary / "filtered.jsonl"
            audit = temporary / "audit.json"
            source.write_text(
                '{"id":"one","question":"q","options":["A"],"answer":"A"}\n',
                encoding="utf-8",
            )
            probes.write_text("", encoding="utf-8")
            output.write_text("previous\n", encoding="utf-8")

            result = self._run_cli(
                "--input",
                str(source),
                "--text-only-probes",
                str(probes),
                "--output",
                str(output),
                "--audit-output",
                str(audit),
                "--overwrite",
            )

            self.assertEqual(result.returncode, 2)
            self.assertIn("missing text-only probes", result.stderr)
            self.assertEqual(output.read_text(encoding="utf-8"), "previous\n")
            self.assertFalse(audit.exists())

    def test_cli_returns_nonzero_for_invalid_json(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary = Path(temporary_directory)
            source = temporary / "input.jsonl"
            output = temporary / "filtered.jsonl"
            source.write_text("{not-json}\n", encoding="utf-8")

            result = self._run_cli(
                "--input",
                str(source),
                "--output",
                str(output),
            )

            self.assertEqual(result.returncode, 2)
            self.assertIn("invalid JSON", result.stderr)
            self.assertFalse(output.exists())

    def test_legacy_cli_mode_remains_available(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            temporary = Path(temporary_directory)
            source = temporary / "input.jsonl"
            output = temporary / "filtered.jsonl"
            source.write_text(
                '{"id":"one","question":"q","options":["A"],"answer":"A"}\n',
                encoding="utf-8",
            )

            result = self._run_cli(
                "--input",
                str(source),
                "--output",
                str(output),
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("kept 1/1", result.stdout)
            self.assertEqual(len(output.read_text(encoding="utf-8").splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
